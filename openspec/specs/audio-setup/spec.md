# audio-setup

## Purpose

Route the call audio so it can be captured, switch to that route automatically while recording, and help the user check the setup.

## Requirements

### Requirement: Output is switched while recording

When `SWITCH_OUTPUT=1` and `SwitchAudioSource` is installed, `clara start` SHALL remember the current system output in the session's `prev_output` and switch the output to `CALL_OUTPUT` (default "Calls Output"). Stopping SHALL switch back to `prev_output`.

Verified by: manual

#### Scenario: Headset in use
- **WHEN** the output is a headset and a recording starts and stops
- **THEN** the output is "Calls Output" during the recording and the headset afterwards

### Requirement: Recovering an output left on the call device

If the system output is already `CALL_OUTPUT` at start (an earlier stop couldn't restore it), the system SHALL remember the current input device as the output to restore, if that device is also an output. Otherwise it SHALL remember nothing.

Verified by: none

#### Scenario: Stuck on Calls Output
- **WHEN** the output is still "Calls Output" from a previous call and the input is a headset that is also an output
- **THEN** stopping the new recording switches the output to the headset

### Requirement: A failed switch is visible

If switching to `CALL_OUTPUT` fails, `clara start` SHALL warn on stderr and notify that the other side may not be recorded, and still record.

Verified by: none

#### Scenario: Calls Output deleted
- **WHEN** the Multi-Output Device doesn't exist
- **THEN** a notification says the switch failed, and recording continues

### Requirement: Listing devices

`clara devices` SHALL list the audio input devices with the exact names to use for `MIC_DEVICE` and `CAPTURE_DEVICE`.

Verified by: manual

#### Scenario: Picking a mic
- **WHEN** the user runs `clara devices`
- **THEN** the audio devices are listed by name

### Requirement: Doctor checks the setup

`clara doctor` SHALL check, and print ✓ or ✗ for: ffmpeg, the capture and mic devices, the `CALL_OUTPUT` device and `SwitchAudioSource` (when `SWITCH_OUTPUT=1`), the installed transcriber, the Whisper model, the speaker model (when `DIARIZE=1`), and the summary prerequisites for the configured `SUMMARY`. It SHALL print "All good." or exit 1.

Verified by: manual

#### Scenario: BlackHole missing
- **WHEN** `CAPTURE_DEVICE` is not an available device
- **THEN** doctor prints a ✗ line for it and exits 1

### Requirement: Doctor checks the summary account

`clara doctor` SHALL report which Claude account cloud summaries will use (from `SUMMARY_CLAUDE_CONFIG_DIR`), fail when `SUMMARY=cloud` and that account isn't logged in or `claude` isn't installed, and only mention it otherwise. It SHALL fail on a missing local summary model only when `SUMMARY=local`.

Verified by: manual

#### Scenario: Cloud summaries, logged out
- **WHEN** `SUMMARY=cloud` and `claude auth status` reports logged out for the configured account
- **THEN** doctor prints a ✗ line suggesting `SUMMARY_CLAUDE_CONFIG_DIR` or `claude auth login`, and exits 1
