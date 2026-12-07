# recording

## Purpose

Record a call as two separate tracks, the user's mic (`me.wav`) and the call audio (`others.wav`), without dropping samples, and hand the finished session to the transcriber.

## Requirements

### Requirement: Two tracks from one recorder process

The system SHALL record `MIC_DEVICE` (`default` = the system input) to `me.wav` and the call audio to `others.wav` in one recorder process with both tracks started together: through the process tap with `CAPTURE = "tap"` (call-capture), or with PortAudio from `CAPTURE_DEVICE` with `CAPTURE = "blackhole"`, each track mono 16-bit at its device's own rate.

Verified by: manual (CLAUDE.md recipe: 1 kHz tone, compare track lengths)

#### Scenario: No dropped call audio
- **WHEN** a 10 s 1 kHz tone is played while recording, with either capture
- **THEN** `others.wav` holds the tone with no gaps, and `me.wav` and `others.wav` have about the same duration

#### Scenario: Unknown device
- **WHEN** `CAPTURE = "blackhole"` and `CAPTURE_DEVICE` names an input that doesn't exist
- **THEN** the recorder exits with "input device not found"

### Requirement: Session folder

`clara start [title] [--cloud|--private|--no-summary]` SHALL create `<CALLS_DIR>/.raw/YYYY-MM-DD_HHMM_<slug>/` and write `title` (as typed, default `call`), `summary` (the mode) and `started` (epoch seconds). The slug SHALL be the lowercased title with every run of characters outside `a-z0-9` replaced by `-`, or `call` if empty. A taken name SHALL get `-2`, `-3`, … appended.

Verified by: manual

#### Scenario: Title with spaces
- **WHEN** the user runs `clara start "Client Sync"` at 15:40 on 2026-10-12
- **THEN** the session folder is `2026-10-12_1540_client-sync`

#### Scenario: Accented title
- **WHEN** the title is "Reunião"
- **THEN** the slug is `reuni-o` and the `title` file keeps "Reunião"

#### Scenario: Unknown option
- **WHEN** the user runs `clara start --foo`
- **THEN** the command exits 1 with "unknown option: --foo" and nothing is recorded

### Requirement: Start is verified

`clara start` SHALL check that the recorder is still running 1.5 s after launch. If it isn't, it SHALL print the recorder's log, restore the system output, delete "Clara Call Output" if it built one, delete the session folder, and exit 1. Otherwise it SHALL print "● Recording <session> (summary: <mode>)" and notify.

Verified by: manual

#### Scenario: Recorder crashes on start
- **WHEN** the recorder exits within 1.5 s
- **THEN** no session folder is left behind, the output is the one in use before, no "Clara Call Output" is left, and the command fails with a hint to check `clara devices`

### Requirement: One recording at a time

`clara start` SHALL refuse with "already recording: <session>" while a recording is running.

Verified by: manual

#### Scenario: Second start
- **WHEN** the user runs `clara start` during a recording
- **THEN** the command exits 1 and the running recording continues

### Requirement: Stopping

`clara stop` SHALL send SIGTERM to the recorder, wait up to about 10 s and then SIGKILL it, restore the system output, delete "Clara Call Output", write `ended` and `done`, notify, and start background transcription. The recorder SHALL write all queued audio and close the WAVs on SIGTERM. `clara stop` SHALL exit 1 with "not recording" when nothing is recording.

Verified by: manual

#### Scenario: Normal stop
- **WHEN** the user runs `clara stop` during a recording
- **THEN** both WAVs are complete, the session has `done`, the output is the one in use before the call, and transcription starts in the background

### Requirement: A crashed recording is still transcribed

When the session being recorded has no live recorder (crash, reboot), `clara status` SHALL say it ended unexpectedly. The next `clara start` or `clara stop` SHALL restore the output, mark it `done`, and start transcription of what was captured. WAV headers SHALL stay readable after a kill.

Verified by: none

#### Scenario: Mac rebooted mid-call
- **WHEN** the Mac restarts during a recording and the user later runs `clara start "Next call"`
- **THEN** the earlier session is transcribed from what was captured, and the new recording starts

### Requirement: Silence is reported during the call

`SILENCE_CHECK_SECONDS` (default 30, `0` disables) after the start, while the same recording is still running, the system SHALL notify once for each track that holds only zero bytes: for `others.wav`, with the tap, asking whether Clara may record system audio, and with BlackHole, whether the call app plays to the system output; for `me.wav`, pointing at the input device and microphone permission.

Verified by: manual

#### Scenario: Output not routed
- **WHEN** `CAPTURE = "blackhole"` and the call audio doesn't reach BlackHole for the first 30 s
- **THEN** a notification says no call audio was captured yet and asks whether the call app's speaker is set to the system default

#### Scenario: System audio not allowed
- **WHEN** `CAPTURE = "tap"` and `others.wav` holds only zeros for the first 30 s
- **THEN** a notification says no call audio was captured yet and asks whether Clara is allowed to record system audio (System Settings → Privacy & Security)

### Requirement: Status

`clara status` SHALL show the current recording and its elapsed time (`● Recording <session> (MmSSs)`), "Not recording." when idle, warnings for tracks still silent, and the number of sessions waiting for transcription and the number that failed.

Verified by: manual

#### Scenario: Failed session waiting
- **WHEN** nothing is recording and one session has a `failed` marker
- **THEN** status prints "Not recording." and says one recording failed, with `clara process` to retry

### Requirement: Status as JSON

`clara status --json` SHALL print exactly one JSON object followed by a newline on standard output, and nothing else there, and exit 0. Its fields SHALL be `schema`, `state`, `session`, `warnings`, `pending`, `failed`, `transcribing`, `config` and `version` (the line `clara --version` prints, or `null` when no version was recorded). Without `--json`, `clara status` SHALL print the same text as before.

Verified by: unit

#### Scenario: Idle
- **WHEN** nothing is recording, nothing is pending and the user runs `clara status --json`
- **THEN** it prints one object with `"state": "idle"`, `"session": null`, `"warnings": []`, `"pending": 0`, `"failed": 0`, and exits 0

#### Scenario: Text output unchanged
- **WHEN** the user runs `clara status` without `--json` while idle
- **THEN** it prints "Not recording." as before

#### Scenario: Version
- **WHEN** the install recorded `clara 0.1.0 (a1b2c3d, installed 2026-12-04)`
- **THEN** `version` is `"clara 0.1.0 (a1b2c3d, installed 2026-12-04)"`; with no recorded version it is `null`

### Requirement: Recording state and session in the status JSON

`state` SHALL be `idle`, `recording`, or `interrupted` (the current session's recorder is not running). For `recording` and `interrupted`, `session` SHALL hold `name` (the session folder name), `title`, `summary` (the session's mode), and `started` (ISO 8601 with UTC offset); `elapsed_seconds` SHALL be whole seconds while recording and `null` when interrupted. For `idle`, `session` SHALL be `null`.

Verified by: unit

#### Scenario: Recording for 12 minutes 34 seconds
- **WHEN** the session `2026-11-26_1430_weekly-sync` titled "Weekly sync", started with `--private`, has been recording for 754 s
- **THEN** `state` is `recording` and `session` is `{"name": "2026-11-26_1430_weekly-sync", "title": "Weekly sync", "summary": "local", "started": "2026-11-26T14:30:00+00:00", "elapsed_seconds": 754}` (offset as on the Mac)

#### Scenario: Recorder crashed
- **WHEN** the current session's recorder is no longer running
- **THEN** `state` is `interrupted`, `session` names that session, and `elapsed_seconds` is `null`

### Requirement: Warnings in the status JSON

`warnings` SHALL list, while recording, one object per track that holds only digital silence, each with a stable `code` and the `message` the text output shows: `no_call_audio` for `others.wav` (its message following `CAPTURE` as the notification does), `mic_silent` for `me.wav`. It SHALL be an empty list in every other case.

Verified by: unit

#### Scenario: Output not routed
- **WHEN** `CAPTURE = "blackhole"`, a recording is running and `others.wav` holds only zeros
- **THEN** `warnings` contains `{"code": "no_call_audio", "message": "no call audio captured so far — is the call app's speaker set to the system default?"}`

#### Scenario: Tap gets nothing
- **WHEN** `CAPTURE = "tap"`, a recording is running and `others.wav` holds only zeros
- **THEN** `warnings` contains `{"code": "no_call_audio", "message": "no call audio captured so far — is Clara allowed to record system audio? (System Settings → Privacy & Security)"}`

#### Scenario: Idle with no warnings
- **WHEN** nothing is recording
- **THEN** `warnings` is `[]`

### Requirement: Transcription queue in the status JSON

`pending` SHALL be the number of sessions with a `done` marker and `failed` the number with a `failed` marker, counted as the text output counts them. `transcribing` SHALL be `true` while a transcription run holds the processing lock, and `false` otherwise.

Verified by: unit

#### Scenario: A run is transcribing one of two sessions
- **WHEN** two sessions have `done` and a transcription run holds the lock
- **THEN** `pending` is 2 and `transcribing` is `true`

#### Scenario: Failed session, nothing running
- **WHEN** one session has `done` and `failed` and no run holds the lock
- **THEN** `pending` is 1, `failed` is 1 and `transcribing` is `false`

### Requirement: Settings in the status JSON

`config` SHALL hold `calls_dir` (the configured `CALLS_DIR` as an absolute path), `summary` (the configured `SUMMARY`) and `cloud_label` (the cloud slot's name as menus show it: "Claude", "Claude API" or the base URL's host), so a menu needs no other way to read the config.

Verified by: unit

#### Scenario: Custom calls folder
- **WHEN** `config.toml` sets `CALLS_DIR = "~/Work/Calls"` and `SUMMARY = "local"`
- **THEN** `config` is `{"calls_dir": "<home>/Work/Calls", "summary": "local", "cloud_label": "Claude"}`

#### Scenario: Cloud label for an endpoint
- **WHEN** `SUMMARY_CLOUD_PROVIDER = "openai-compatible"` with `SUMMARY_CLOUD_BASE_URL = "https://llm.example.com/v1"`
- **THEN** `config.cloud_label` is `"llm.example.com"`

### Requirement: Reading status changes nothing

`clara status`, with or without `--json`, SHALL NOT create, modify or delete any file, and SHALL NOT start or stop any process.

Verified by: unit

#### Scenario: No lock file yet
- **WHEN** `<CALLS_DIR>/.raw/.lock` does not exist and the user runs `clara status --json`
- **THEN** `transcribing` is `false` and `.lock` still does not exist

### Requirement: JSON errors

With `--json`, when the command cannot run (an invalid config or an unknown option), standard output SHALL be one JSON object `{"schema": 1, "error": "<message>"}`, with the same message the text output prints, and the exit status SHALL be 1.

Verified by: unit

#### Scenario: Invalid config
- **WHEN** `config.toml` sets `KEEP_AUDIO = 1` and the user runs `clara status --json`
- **THEN** standard output is one object whose `error` names the file and says to use `true` or `false`, and the exit status is 1

### Requirement: The JSON contract is versioned

Every JSON object Clara prints SHALL carry `"schema": 1`. Within a schema version, fields MAY be added, but no field SHALL be renamed, removed or change its type or meaning, and no `state`, `outcome` or warning `code` value SHALL be renamed or removed. Breaking any of these SHALL raise the version.

Verified by: unit

#### Scenario: Schema field present
- **WHEN** any `--json` output is printed
- **THEN** it has `"schema": 1`
