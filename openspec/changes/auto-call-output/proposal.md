# Proposal

## Why

To record the other side, every user has to build a Multi-Output Device by hand in Audio MIDI Setup: tick the headset first, then BlackHole, make BlackHole the clock, turn on drift correction for the headset, and name the device exactly "Calls Output". This step is the hardest part of the setup to get right, and it is where a shared, open-source Clara would lose most new users. It also ties recording to one headset: the device holds that headset, so with another one connected the call is recorded but the user hears nothing. `clara doctor` doesn't notice.

The public-release plan (`docs/initiatives/2026-11-20-public-release-path.md`) replaces BlackHole with Core Audio process taps later, after a spike. This change removes the manual step now and keeps BlackHole, so recording itself (`record.py`, the two tracks, the clock setup measured in `2026-10-27-garbled-call-track`) stays as it is.

## What Changes

- **Clara builds the call output itself.** At `clara start`, a small helper creates a Multi-Output Device named "Clara Call Output" from the current system output (whatever the user is listening on) plus `CAPTURE_DEVICE`, with the capture device as the clock and drift correction on the output. It switches the system output to it. At `clara stop` it switches back and deletes the device. The settings are the ones already measured correct by hand; only who creates them changes.
- **Any headset works.** The device is built from the output in use at the start of each call, so the Bose, the Realtek USB device, AirPods or the laptop speakers all work without setup.
- **An output that already feeds the capture device is left alone.** If the current output is BlackHole itself, or a Multi-Output Device that already contains it (a hand-made "Calls Output"), Clara records without building or switching anything.
- **Crash recovery uses the device itself.** If "Clara Call Output" is still there at start (a crash or reboot during a call), Clara restores the output it was built from and rebuilds it, instead of guessing from the input device.
- **The switch uses device IDs, not names.** Two outputs can share a name (two monitors called the same, for example); the output to restore is remembered by its unique ID.
- **BREAKING: `CALL_OUTPUT` is removed.** A config that sets it stops with a message saying to delete the line. `SWITCH_OUTPUT = false` stays as the way to route audio yourself: Clara then builds nothing and switches nothing.
- **`SwitchAudioSource` (Homebrew `switchaudio-osx`) is no longer needed.** The helper reads and sets the system output itself. One fewer dependency to install.
- **The helper is built at install** from one Swift source file with `swiftc` from the Command Line Tools, which Homebrew already requires.
- **Messages no longer name "Calls Output".** The silence warning, the status warning and `doctor` speak of the call app playing to the system output.
- **`clara doctor`** checks that the helper is installed and that the capture device exists, and says which output the next call would be built from. It no longer checks for a hand-made device.

### What leaves the Mac

Nothing new. The change creates and deletes a local audio device; no audio, transcript or other data is sent anywhere.

## Capabilities

### New Capabilities

None. Building the call output is part of routing the call audio, which `audio-setup` owns.

### Modified Capabilities

- `audio-setup`: "Output is switched while recording" becomes building and switching to Clara's own device; "Doctor checks the setup" drops the `CALL_OUTPUT` and `SwitchAudioSource` checks and names the output the next call uses. "Recovering an output left on the call device" and "A failed switch is visible" are replaced by "Recovering a leftover Clara Call Output" and "A failed call output is visible". New: an output that already reaches the capture device is left alone.
- `recording`: "Silence is reported during the call" and "Warnings in the status JSON" no longer name `CALL_OUTPUT`; "Start is verified" and "Stopping" delete Clara's device along with restoring the output.
- `configuration`: "Recording keys and defaults" loses `CALL_OUTPUT`; new requirement that a removed key is named.
- `installation`: "Installed copy is what runs" drops `switchaudio-osx` and builds the helper.

## Impact

- **Code:** a new `clara-audio.swift` helper (list outputs, read and set the default output, create and delete the device); `clara` (`cmd_start`, `cmd_stop`, `restore_output`, the crash recovery in `cmd_start`, `watch_silence`, `cmd_doctor`); `clara_config.py` (remove `CALL_OUTPUT`, name it when found); `clara_status.py` (the warning text); `install.sh` (build the helper, drop `switchaudio-osx`); `clara-menu.sh` needs no change. Tests: `tests/test_clara_config.py`, `tests/test_clara_status.py` (golden warning text).
- **Config keys:** `CALL_OUTPUT` removed (was `Calls Output`). `SWITCH_OUTPUT` keeps its default, `true`, with the meaning "build and switch to Clara's call output". No new keys.
- **Dependencies:** `switchaudio-osx` removed. `swiftc` from the Xcode Command Line Tools becomes a build requirement; Homebrew already installs them.
- **Existing setup:** the owner's hand-made "Calls Output" keeps working if it is the current output at start (left alone, see above), but is no longer switched to. It can be deleted in Audio MIDI Setup. The owner's `config.toml` must lose its `CALL_OUTPUT` line before the new code runs.
- **Docs:** README (§2 One-time audio setup shrinks to "set the call app's speaker to the system default"; Install; Use; Config), ARCHITECTURE (§2 Components and runtime dependencies, §4.1 Audio routing, §4.3 session files (`prev_output`), §4.4 Commands (`start`, `stop`, `doctor`), §4.5 Silence check, §6 Configuration), HOW-IT-WORKS (the recording section), CLAUDE.md (the copy command, "Lessons already paid for" on the audio setup, and the test recipe's `SwitchAudioSource` line).
