## MODIFIED Requirements

### Requirement: Output is switched while recording

When the call is captured through BlackHole (call-capture) and `SWITCH_OUTPUT` is `true`, `clara start` SHALL build an output device named "Clara Call Output" that plays to both the current system output and `CAPTURE_DEVICE` (the capture device as clock, drift correction on the other), remember the current output in `prev_output` by its device ID, and switch to it. Stopping SHALL switch back to `prev_output` and delete "Clara Call Output".

Verified by: manual

#### Scenario: Headset in use
- **WHEN** `CAPTURE = "blackhole"`, the output is a headset and a recording starts and stops
- **THEN** during the recording the output is "Clara Call Output", the user hears the call on the headset and `others.wav` records it; afterwards the output is the headset and "Clara Call Output" no longer exists

#### Scenario: A different headset
- **WHEN** `CAPTURE = "blackhole"`, one call is recorded on a Bluetooth headset and the next on a USB headset
- **THEN** each call is heard on the headset in use at its start, and both are recorded, with no change to the config

#### Scenario: Two outputs with the same name
- **WHEN** `CAPTURE = "blackhole"`, two output devices share the name "DELL U2518D" and the second is the output at start
- **THEN** stopping switches back to that second device

#### Scenario: Switching turned off
- **WHEN** `CAPTURE = "blackhole"`, the config sets `SWITCH_OUTPUT = false` and a recording starts
- **THEN** no device is created, the system output is not changed, and no `prev_output` is written

#### Scenario: Tap capture
- **WHEN** the call is captured through the tap
- **THEN** no device is created and the system output is not changed, whatever `SWITCH_OUTPUT` says

### Requirement: Listing devices

`clara devices` SHALL list the audio input devices the recorder in use can open, one exact name per line, with the system default marked, under a heading saying which keys they go in (`MIC_DEVICE`, and `CAPTURE_DEVICE` with BlackHole). It SHALL exit 0 and print no other tool's log or errors.

Verified by: unit, `DeviceListTest`

#### Scenario: Picking a mic
- **WHEN** the user runs `clara devices`
- **THEN** the audio devices are listed by name, and the command exits 0

#### Scenario: A listed name works
- **WHEN** the config sets `MIC_DEVICE` to a name exactly as `clara devices` printed it
- **THEN** `clara doctor` prints a ✓ line for the mic, and `clara start` records from that device

### Requirement: Doctor checks the setup

`clara doctor` SHALL print ✓ or ✗ for: ffmpeg, the mic, the call capture (with the tap: macOS 14.2+ and the audio helper; with BlackHole: the capture device, and the helper when `SWITCH_OUTPUT` is `true`), the installed transcriber, the Whisper model, the speaker model named by `DIARIZATION_MODEL` (when `DIARIZE` is `true`), and the summary providers. A device gets ✓ only when the recorder in use opens it by that exact name. It SHALL print "All good." or exit 1.

Verified by: manual

#### Scenario: BlackHole missing
- **WHEN** `CAPTURE = "blackhole"` and `CAPTURE_DEVICE` is not an available device
- **THEN** doctor prints a ✗ line for it and exits 1

#### Scenario: Tap needs no BlackHole
- **WHEN** the call is captured through the tap and BlackHole is not installed
- **THEN** doctor prints no capture-device line and can still print "All good."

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

### Requirement: Doctor names the next call's output

`clara doctor` SHALL print, with `·`, how the next call is captured: with the tap, that it records every app's sound with no output change; with BlackHole and `SWITCH_OUTPUT` on, which output the call would be heard on. It SHALL NOT create, delete or switch any audio device or tap, so running it during a call is harmless.

Verified by: manual

#### Scenario: Which output the next call uses
- **WHEN** `CAPTURE = "blackhole"` and the system output is "Realtek USB2.0 Audio"
- **THEN** doctor prints `· the next call is heard on "Realtek USB2.0 Audio" and recorded through "BlackHole 2ch"`

#### Scenario: Tap
- **WHEN** the call is captured through the tap
- **THEN** doctor prints `· call audio: every app's sound, through a process tap (the output isn't changed)`
