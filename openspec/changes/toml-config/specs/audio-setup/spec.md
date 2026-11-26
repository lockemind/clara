# Spec Delta

## MODIFIED Requirements

### Requirement: Output is switched while recording

When `SWITCH_OUTPUT` is `true` and `SwitchAudioSource` is installed, `clara start` SHALL remember the current system output in the session's `prev_output` and switch the output to `CALL_OUTPUT` (default "Calls Output"). Stopping SHALL switch back to `prev_output`.

Verified by: manual

#### Scenario: Headset in use
- **WHEN** the output is a headset and a recording starts and stops
- **THEN** the output is "Calls Output" during the recording and the headset afterwards

#### Scenario: Switching turned off
- **WHEN** the config sets `SWITCH_OUTPUT = false` and a recording starts
- **THEN** the system output is not changed and no `prev_output` is written

### Requirement: Doctor checks the setup

`clara doctor` SHALL check, and print ✓ or ✗ for: ffmpeg, the capture and mic devices, the `CALL_OUTPUT` device and `SwitchAudioSource` (when `SWITCH_OUTPUT` is `true`), the installed transcriber, the Whisper model, the speaker model named by `DIARIZATION_MODEL` (when `DIARIZE` is `true`), and the summary prerequisites for the configured `SUMMARY`. It SHALL print "All good." or exit 1.

Verified by: manual

#### Scenario: BlackHole missing
- **WHEN** `CAPTURE_DEVICE` is not an available device
- **THEN** doctor prints a ✗ line for it and exits 1

#### Scenario: Configured speaker model not downloaded
- **WHEN** the config sets `DIARIZATION_MODEL` to a model that is not in the Hugging Face cache and is not a local folder
- **THEN** doctor prints a ✗ line naming that model and exits 1

#### Scenario: Speaker model downloaded
- **WHEN** the model named by `DIARIZATION_MODEL` is in the Hugging Face cache
- **THEN** doctor prints `✓ speaker model <DIARIZATION_MODEL>`
