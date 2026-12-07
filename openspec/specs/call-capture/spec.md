# call-capture Specification

## Purpose
How Clara captures the other side of a call: a Core Audio process tap of what the Mac plays (the default), or BlackHole as a selectable fallback.

## Requirements

### Requirement: The call is captured through a process tap

With `CAPTURE = "tap"` (the default) on macOS 14.2 or later, `clara start` SHALL record the mic to `me.wav` and everything the Mac plays to `others.wav` (Clara plays no sound of its own), in one process on the mic's clock, both mono 16-bit at the mic's rate. It SHALL NOT change the system output or create any visible audio device.

Verified by: manual (CLAUDE.md recipe: 1 kHz tone, `scripts/tone-check.py`)

#### Scenario: Tone through the tap
- **WHEN** a 10 s 1 kHz tone plays on the headset while recording
- **THEN** `others.wav` holds the tone for 10.00 s with no cut, and `me.wav` and `others.wav` have the same number of samples

#### Scenario: Output untouched
- **WHEN** a recording starts and stops with the output on "Realtek USB2.0 Audio"
- **THEN** the output stays "Realtek USB2.0 Audio" throughout, no `prev_output` is written and no "Clara Call Output" is created

#### Scenario: Output changed mid-call
- **WHEN** the user switches the output from the headset to the MacBook speakers during a recording
- **THEN** `others.wav` keeps recording what plays on the speakers

### Requirement: BlackHole stays selectable

With `CAPTURE = "blackhole"`, `clara start` SHALL record exactly as before this change: `CAPTURE_DEVICE`, `SWITCH_OUTPUT` and "Clara Call Output" apply, and `clara devices` and `doctor` use the PortAudio recorder.

Verified by: manual

#### Scenario: BlackHole chosen
- **WHEN** the config sets `CAPTURE = "blackhole"` and a recording starts
- **THEN** the output is switched to "Clara Call Output" and `others.wav` is recorded from `CAPTURE_DEVICE`

### Requirement: Older macOS falls back to BlackHole

With `CAPTURE = "tap"` on macOS older than 14.2, `clara start` SHALL print "note: process taps need macOS 14.2; recording through BlackHole" and record as with `CAPTURE = "blackhole"`.

Verified by: manual (stand-in: the helper's `tap-available` forced to fail)

#### Scenario: macOS 14.1
- **WHEN** a recording starts on macOS 14.1 with the default config
- **THEN** the note is printed and the call is recorded through BlackHole

### Requirement: The tap recorder stops cleanly

On SIGTERM or SIGINT the tap recorder SHALL write all captured audio, close both WAVs and exit 0. Each WAV's header SHALL stay readable if the recorder is killed. An unknown or ambiguous `MIC_DEVICE` SHALL make it exit 1 with "input device not found: <name>" or "<n> input devices are called <name>".

Verified by: manual

#### Scenario: Killed mid-call
- **WHEN** the recorder is killed with SIGKILL after 20 s
- **THEN** both WAVs open with a duration of about 20 s

#### Scenario: Mic not found
- **WHEN** `MIC_DEVICE = "MacBook Pro"` and the device is called "MacBook Pro Microphone"
- **THEN** the recorder exits 1 with `input device not found: MacBook Pro`, and `clara start` fails as for any recorder that doesn't start
