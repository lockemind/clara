# recording

## Purpose

Record a call as two separate tracks, the user's mic (`me.wav`) and the call audio (`others.wav`), without dropping samples, and hand the finished session to the transcriber.

## Requirements

### Requirement: Two tracks from one recorder process

The system SHALL record `MIC_DEVICE` (`default` = the system input) to `me.wav` and `CAPTURE_DEVICE` to `others.wav` with PortAudio, in one process with both streams started together. Each track SHALL be mono 16-bit PCM at its device's own rate.

Verified by: manual (CLAUDE.md recipe: 1 kHz tone, compare track lengths)

#### Scenario: No dropped call audio
- **WHEN** a 10 s 1 kHz tone is played into the call output while recording
- **THEN** `others.wav` holds the tone with no gaps, and `me.wav` and `others.wav` have about the same duration

#### Scenario: Unknown device
- **WHEN** `CAPTURE_DEVICE` names an input that doesn't exist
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

`clara start` SHALL check that the recorder is still running 1.5 s after launch. If it isn't, it SHALL print the recorder's log, restore the system output, delete the session folder, and exit 1. Otherwise it SHALL print "● Recording <session> (summary: <mode>)" and notify.

Verified by: manual

#### Scenario: Recorder crashes on start
- **WHEN** the recorder exits within 1.5 s
- **THEN** no session folder is left behind and the command fails with a hint to check `clara devices`

### Requirement: One recording at a time

`clara start` SHALL refuse with "already recording: <session>" while a recording is running.

Verified by: manual

#### Scenario: Second start
- **WHEN** the user runs `clara start` during a recording
- **THEN** the command exits 1 and the running recording continues

### Requirement: Stopping

`clara stop` SHALL send SIGTERM to the recorder, wait up to about 10 s and then SIGKILL it, restore the system output, write `ended` and `done`, notify, and start background transcription. The recorder SHALL write all queued audio and close the WAVs on SIGTERM. `clara stop` SHALL exit 1 with "not recording" when nothing is recording.

Verified by: manual

#### Scenario: Normal stop
- **WHEN** the user runs `clara stop` during a recording
- **THEN** both WAVs are complete, the session has `done`, and transcription starts in the background

### Requirement: A crashed recording is still transcribed

When the session being recorded has no live recorder (crash, reboot), `clara status` SHALL say it ended unexpectedly. The next `clara start` or `clara stop` SHALL restore the output, mark it `done`, and start transcription of what was captured. WAV headers SHALL stay readable after a kill.

Verified by: none

#### Scenario: Mac rebooted mid-call
- **WHEN** the Mac restarts during a recording and the user later runs `clara start "Next call"`
- **THEN** the earlier session is transcribed from what was captured, and the new recording starts

### Requirement: Silence is reported during the call

`SILENCE_CHECK_SECONDS` (default 30, `0` disables) after the start, while the same recording is still running, the system SHALL notify once for each track that holds only zero bytes: for `others.wav`, asking whether the output is set to `CALL_OUTPUT`; for `me.wav`, pointing at the input device and microphone permission.

Verified by: manual

#### Scenario: Output not routed
- **WHEN** the call audio doesn't reach BlackHole for the first 30 s
- **THEN** a notification asks whether the output is set to "Calls Output"

### Requirement: Status

`clara status` SHALL show the current recording and its elapsed time (`● Recording <session> (MmSSs)`), "Not recording." when idle, warnings for tracks still silent, and the number of sessions waiting for transcription and the number that failed.

Verified by: manual

#### Scenario: Failed session waiting
- **WHEN** nothing is recording and one session has a `failed` marker
- **THEN** status prints "Not recording." and says one recording failed, with `clara process` to retry
