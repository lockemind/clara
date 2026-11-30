# Spec Delta

## ADDED Requirements

### Requirement: Status as JSON

`clara status --json` SHALL print exactly one JSON object followed by a newline on standard output, and nothing else there, and exit 0. Its fields SHALL be `schema`, `state`, `session`, `warnings`, `pending`, `failed`, `transcribing` and `config`. Without `--json`, `clara status` SHALL print the same text as before.

Verified by: unit

#### Scenario: Idle
- **WHEN** nothing is recording, nothing is pending and the user runs `clara status --json`
- **THEN** it prints one object with `"state": "idle"`, `"session": null`, `"warnings": []`, `"pending": 0`, `"failed": 0`, and exits 0

#### Scenario: Text output unchanged
- **WHEN** the user runs `clara status` without `--json` while idle
- **THEN** it prints "Not recording." as before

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

`warnings` SHALL list, while recording, one object per track that holds only digital silence, each with a stable `code` and the `message` the text output shows: `no_call_audio` for `others.wav`, `mic_silent` for `me.wav`. It SHALL be an empty list in every other case.

Verified by: unit

#### Scenario: Output not routed
- **WHEN** a recording is running and `others.wav` holds only zeros
- **THEN** `warnings` contains `{"code": "no_call_audio", "message": "no call audio captured so far — is the output set to 'Calls Output'?"}` (with the configured `CALL_OUTPUT`)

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

`config` SHALL hold `calls_dir` (the configured `CALLS_DIR` as an absolute path) and `summary` (the configured `SUMMARY`), so a menu needs no other way to read the config.

Verified by: unit

#### Scenario: Custom calls folder
- **WHEN** `config.toml` sets `CALLS_DIR = "~/Work/Calls"` and `SUMMARY = "local"`
- **THEN** `config` is `{"calls_dir": "<home>/Work/Calls", "summary": "local"}`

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
