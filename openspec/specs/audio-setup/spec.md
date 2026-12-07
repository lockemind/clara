# audio-setup

## Purpose

Route the call audio so it can be captured, switch to that route automatically while recording, and help the user check the setup.

## Requirements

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

### Requirement: Doctor checks the summary providers

`clara doctor` SHALL check each slot's provider: for `claude-cli`, that `claude` is installed and logged in for the configured account; for `anthropic`, that a key is present; for `openai-compatible`, that a base URL is set and, on this Mac only, that it answers; for `mlx`, that the model is downloaded. It SHALL fail only for the slot `SUMMARY` uses, and mention the other.

Verified by: manual

#### Scenario: Anthropic API without a key
- **WHEN** `SUMMARY = "cloud"`, `SUMMARY_CLOUD_PROVIDER = "anthropic"`, and no key is in the environment or the Keychain
- **THEN** doctor prints a ✗ line naming `CLARA_ANTHROPIC_API_KEY` and `clara setup`, and exits 1

#### Scenario: Local server down while cloud is used
- **WHEN** `SUMMARY = "cloud"` and the local slot's `http://localhost:11434/v1` does not answer
- **THEN** doctor prints a `·` line about it and does not fail for it

#### Scenario: Summaries not chosen
- **WHEN** `config.toml` does not set `SUMMARY`
- **THEN** doctor prints `· summaries are off until you choose: run clara setup` and does not fail for it

### Requirement: Doctor sends nothing off the Mac

`clara doctor` SHALL NOT contact the Anthropic API or a non-loopback endpoint, and SHALL NOT send any transcript anywhere. A key's presence SHALL be checked without reading or printing the key.

Verified by: unit

#### Scenario: Remote OpenAI-compatible endpoint
- **WHEN** the cloud slot is `openai-compatible` at `https://llm.example.com/v1`
- **THEN** doctor checks only that the base URL and key are set, and makes no request to `llm.example.com`

### Requirement: An output that already reaches the capture device is left alone

When the system output at start is `CAPTURE_DEVICE` itself, or a multi-output device that already contains it (other than "Clara Call Output"), `clara start` SHALL build nothing, switch nothing and write no `prev_output`, and say so.

Verified by: manual

#### Scenario: Hand-made multi-output device
- **WHEN** the output is a user's own "Calls Output" made of a headset and BlackHole, and a recording starts
- **THEN** `clara start` prints that the output already reaches "BlackHole 2ch", the output stays "Calls Output", and the call is recorded

#### Scenario: Output set to BlackHole
- **WHEN** the output is "BlackHole 2ch" itself
- **THEN** nothing is switched, and the call is recorded but not heard, as before the recording

### Requirement: Recovering a leftover Clara Call Output

If the system output is "Clara Call Output" at start (a crash or reboot ended an earlier call before it was restored), the system SHALL treat the device's non-capture output as the output in use: remember it in `prev_output`, delete the leftover device, and build a new one from it. A leftover "Clara Call Output" that is not the current output SHALL be deleted before the new one is built.

Verified by: manual

#### Scenario: Stuck on Clara Call Output
- **WHEN** the output is still "Clara Call Output", built from a headset by a call that crashed, and a new recording starts and stops
- **THEN** the call is heard on the headset and recorded, and stopping switches the output to the headset and leaves no "Clara Call Output"

#### Scenario: Recovered by clara stop
- **WHEN** the recorder died during a call and the user runs `clara stop`
- **THEN** the output is switched back to the remembered one and "Clara Call Output" is deleted

### Requirement: A failed call output is visible

If building "Clara Call Output" or switching to it fails, `clara start` SHALL warn on stderr with the reason and notify that the other side may not be recorded, leave the system output as it was, and still record.

Verified by: manual

#### Scenario: Helper not installed
- **WHEN** the audio helper is missing from the app folder and a recording starts
- **THEN** stderr says the audio helper is not installed and to run `./install.sh`, a notification says the other side may not be recorded, the output is unchanged, and the call is still recorded

#### Scenario: Capture device missing
- **WHEN** `CAPTURE_DEVICE` is not installed and a recording starts
- **THEN** stderr says "Clara Call Output" couldn't be built because "BlackHole 2ch" was not found, the output is unchanged, and, as before this change, the recording fails to start because the recorder can't open the capture device

### Requirement: Doctor names the installed version

`clara doctor` SHALL print, with `·`, the installed version as `clara --version` prints it, or that it is unknown. The line SHALL NOT make doctor fail.

Verified by: manual

#### Scenario: Version recorded
- **WHEN** the install recorded `clara 0.1.0 (a1b2c3d, installed 2026-12-04)` and the user runs `clara doctor`
- **THEN** it prints `· clara 0.1.0 (a1b2c3d, installed 2026-12-04)`

#### Scenario: Installed before versions
- **WHEN** no version was recorded
- **THEN** doctor prints `· version unknown (installed before versions) — run ./install.sh`, and the line alone does not make it exit 1
