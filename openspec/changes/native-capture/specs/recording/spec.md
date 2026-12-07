## MODIFIED Requirements

### Requirement: Two tracks from one recorder process

The system SHALL record `MIC_DEVICE` (`default` = the system input) to `me.wav` and the call audio to `others.wav` in one recorder process with both tracks started together: through the process tap with `CAPTURE = "tap"` (call-capture), or with PortAudio from `CAPTURE_DEVICE` with `CAPTURE = "blackhole"`, each track mono 16-bit at its device's own rate.

Verified by: manual (CLAUDE.md recipe: 1 kHz tone, compare track lengths)

#### Scenario: No dropped call audio
- **WHEN** a 10 s 1 kHz tone is played while recording, with either capture
- **THEN** `others.wav` holds the tone with no gaps, and `me.wav` and `others.wav` have about the same duration

#### Scenario: Unknown device
- **WHEN** `CAPTURE = "blackhole"` and `CAPTURE_DEVICE` names an input that doesn't exist
- **THEN** the recorder exits with "input device not found"

### Requirement: Silence is reported during the call

`SILENCE_CHECK_SECONDS` (default 30, `0` disables) after the start, while the same recording is still running, the system SHALL notify once for each track that holds only zero bytes: for `others.wav`, with the tap, asking whether Clara may record system audio, and with BlackHole, whether the call app plays to the system output; for `me.wav`, pointing at the input device and microphone permission.

Verified by: manual

#### Scenario: Output not routed
- **WHEN** `CAPTURE = "blackhole"` and the call audio doesn't reach BlackHole for the first 30 s
- **THEN** a notification says no call audio was captured yet and asks whether the call app's speaker is set to the system default

#### Scenario: System audio not allowed
- **WHEN** `CAPTURE = "tap"` and `others.wav` holds only zeros for the first 30 s
- **THEN** a notification says no call audio was captured yet and asks whether Clara is allowed to record system audio (System Settings → Privacy & Security)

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
