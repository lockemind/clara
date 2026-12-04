# Spec Delta

## MODIFIED Requirements

### Requirement: Start is verified

`clara start` SHALL check that the recorder is still running 1.5 s after launch. If it isn't, it SHALL print the recorder's log, restore the system output, delete "Clara Call Output" if it built one, delete the session folder, and exit 1. Otherwise it SHALL print "● Recording <session> (summary: <mode>)" and notify.

Verified by: manual

#### Scenario: Recorder crashes on start
- **WHEN** the recorder exits within 1.5 s
- **THEN** no session folder is left behind, the output is the one in use before, no "Clara Call Output" is left, and the command fails with a hint to check `clara devices`

### Requirement: Stopping

`clara stop` SHALL send SIGTERM to the recorder, wait up to about 10 s and then SIGKILL it, restore the system output, delete "Clara Call Output", write `ended` and `done`, notify, and start background transcription. The recorder SHALL write all queued audio and close the WAVs on SIGTERM. `clara stop` SHALL exit 1 with "not recording" when nothing is recording.

Verified by: manual

#### Scenario: Normal stop
- **WHEN** the user runs `clara stop` during a recording
- **THEN** both WAVs are complete, the session has `done`, the output is the one in use before the call, and transcription starts in the background

### Requirement: Silence is reported during the call

`SILENCE_CHECK_SECONDS` (default 30, `0` disables) after the start, while the same recording is still running, the system SHALL notify once for each track that holds only zero bytes: for `others.wav`, asking whether the call app plays to the system output; for `me.wav`, pointing at the input device and microphone permission.

Verified by: manual

#### Scenario: Output not routed
- **WHEN** the call audio doesn't reach BlackHole for the first 30 s
- **THEN** a notification says no call audio was captured yet and asks whether the call app's speaker is set to the system default

### Requirement: Warnings in the status JSON

`warnings` SHALL list, while recording, one object per track that holds only digital silence, each with a stable `code` and the `message` the text output shows: `no_call_audio` for `others.wav`, `mic_silent` for `me.wav`. It SHALL be an empty list in every other case.

Verified by: unit

#### Scenario: Output not routed
- **WHEN** a recording is running and `others.wav` holds only zeros
- **THEN** `warnings` contains `{"code": "no_call_audio", "message": "no call audio captured so far — is the call app's speaker set to the system default?"}`

#### Scenario: Idle with no warnings
- **WHEN** nothing is recording
- **THEN** `warnings` is `[]`
