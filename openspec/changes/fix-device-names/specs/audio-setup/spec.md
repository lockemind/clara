# Spec Delta

## MODIFIED Requirements

### Requirement: Listing devices

`clara devices` SHALL list the audio input devices the recorder can open, one exact name per line, with the system default marked, under a heading saying they go in `MIC_DEVICE` or `CAPTURE_DEVICE`. It SHALL exit 0 and print no other tool's log or errors.

Verified by: unit, `DeviceListTest`

#### Scenario: Picking a mic
- **WHEN** the user runs `clara devices`
- **THEN** the audio devices are listed by name, and the command exits 0

#### Scenario: A listed name works
- **WHEN** the config sets `MIC_DEVICE` to a name exactly as `clara devices` printed it
- **THEN** `clara doctor` prints a ✓ line for the mic, and `clara start` records from that device

### Requirement: Doctor checks the setup

`clara doctor` SHALL check, and print ✓ or ✗ for: ffmpeg, the capture and mic devices, the installed audio helper (when `SWITCH_OUTPUT` is `true`), the installed transcriber, the Whisper model, the speaker model named by `DIARIZATION_MODEL` (when `DIARIZE` is `true`), and the summary providers. A device gets ✓ only when the recorder can open it by that exact name. It SHALL print "All good." or exit 1.

Verified by: manual

#### Scenario: BlackHole missing
- **WHEN** `CAPTURE_DEVICE` is not an available device
- **THEN** doctor prints a ✗ line for it and exits 1

#### Scenario: Part of a device's name
- **WHEN** the config sets `MIC_DEVICE = "MacBook Pro"` and the device is called "MacBook Pro Microphone"
- **THEN** doctor prints `✗ mic 'MacBook Pro' not found — see: clara devices` and exits 1

#### Scenario: Helper not built
- **WHEN** the audio helper is missing from the app folder
- **THEN** doctor prints a ✗ line saying to run `./install.sh` and exits 1

#### Scenario: Configured speaker model not downloaded
- **WHEN** the config sets `DIARIZATION_MODEL` to a model that is not in the Hugging Face cache and is not a local folder
- **THEN** doctor prints a ✗ line naming that model and exits 1

#### Scenario: Speaker model downloaded
- **WHEN** the model named by `DIARIZATION_MODEL` is in the Hugging Face cache
- **THEN** doctor prints `✓ speaker model <DIARIZATION_MODEL>`
