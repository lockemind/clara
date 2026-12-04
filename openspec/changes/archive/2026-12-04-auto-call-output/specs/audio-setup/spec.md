# Spec Delta

## MODIFIED Requirements

### Requirement: Output is switched while recording

When `SWITCH_OUTPUT` is `true`, `clara start` SHALL create an audio output device named "Clara Call Output" that plays to both the current system output and `CAPTURE_DEVICE`, with `CAPTURE_DEVICE` as its clock and drift correction on the other output. It SHALL remember the current output in the session's `prev_output` by its unique device ID and switch the system output to the new device. Stopping SHALL switch back to `prev_output` and delete "Clara Call Output". No setup in Audio MIDI Setup SHALL be needed.

Verified by: manual

#### Scenario: Headset in use
- **WHEN** the output is a headset and a recording starts and stops
- **THEN** during the recording the output is "Clara Call Output", the user hears the call on the headset and `others.wav` records it; afterwards the output is the headset and "Clara Call Output" no longer exists

#### Scenario: A different headset
- **WHEN** one call is recorded on a Bluetooth headset and the next on a USB headset
- **THEN** each call is heard on the headset in use at its start, and both are recorded, with no change to the config

#### Scenario: Two outputs with the same name
- **WHEN** two output devices share the name "DELL U2518D" and the second is the output at start
- **THEN** stopping switches back to that second device

#### Scenario: Switching turned off
- **WHEN** the config sets `SWITCH_OUTPUT = false` and a recording starts
- **THEN** no device is created, the system output is not changed, and no `prev_output` is written

### Requirement: Doctor checks the setup

`clara doctor` SHALL check, and print ✓ or ✗ for: ffmpeg, the capture and mic devices, the installed audio helper (when `SWITCH_OUTPUT` is `true`), the installed transcriber, the Whisper model, the speaker model named by `DIARIZATION_MODEL` (when `DIARIZE` is `true`), and the summary providers. When `SWITCH_OUTPUT` is `true` it SHALL also print, with `·`, which output the next call would be heard on. It SHALL NOT create, delete or switch any audio device. It SHALL print "All good." or exit 1.

Verified by: manual

#### Scenario: BlackHole missing
- **WHEN** `CAPTURE_DEVICE` is not an available device
- **THEN** doctor prints a ✗ line for it and exits 1

#### Scenario: Which output the next call uses
- **WHEN** the system output is "Realtek USB2.0 Audio"
- **THEN** doctor prints `· the next call is heard on "Realtek USB2.0 Audio" and recorded through "BlackHole 2ch"`

#### Scenario: Helper not built
- **WHEN** the audio helper is missing from the app folder
- **THEN** doctor prints a ✗ line saying to run `./install.sh` and exits 1

#### Scenario: Configured speaker model not downloaded
- **WHEN** the config sets `DIARIZATION_MODEL` to a model that is not in the Hugging Face cache and is not a local folder
- **THEN** doctor prints a ✗ line naming that model and exits 1

#### Scenario: Speaker model downloaded
- **WHEN** the model named by `DIARIZATION_MODEL` is in the Hugging Face cache
- **THEN** doctor prints `✓ speaker model <DIARIZATION_MODEL>`

## ADDED Requirements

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

## REMOVED Requirements

### Requirement: Recovering an output left on the call device
**Reason**: It guessed the output to restore from the input device, because the hand-made "Calls Output" didn't say which headset it fed. Clara's own device does, so recovery reads it from there.
**Migration**: Replaced by "Recovering a leftover Clara Call Output". Nothing to do.

### Requirement: A failed switch is visible
**Reason**: There is no named device left to fail to switch to; what can fail now is building "Clara Call Output".
**Migration**: Replaced by "A failed call output is visible", which keeps the warning, the notification and the recording going.
