# Design

## Context

Today `clara start` remembers the current output by name with `SwitchAudioSource -c -t output`, writes it to `prev_output`, and switches to `CALL_OUTPUT` ("Calls Output") by name. `clara stop` switches back by name. "Calls Output" is a Multi-Output Device the user built in Audio MIDI Setup: headset first, then BlackHole 2ch, BlackHole as the clock (primary device), drift correction on the headset. That clock setup was measured correct in `docs/initiatives/2026-10-27-garbled-call-track.md`; this change keeps it exactly and only changes who builds the device and when.

Facts that shape the approach:
- Core Audio can create the same kind of device from code: `AudioHardwareCreateAggregateDevice` with the "stacked" flag makes a Multi-Output Device (an aggregate whose subdevices all play the same audio), with a main (clock) subdevice and per-subdevice drift compensation. `AudioHardwareDestroyAggregateDevice` removes it. The default output is a property of the system object that can be read and set.
- A **private** aggregate is visible only to the process that created it, so the call app could never play to it. The device must be public, and therefore outlives the process that created it until it is destroyed. Whether it also survives a reboot is not documented clearly; recovery must handle both.
- Output names are not unique: this Mac has two outputs called "DELL U2518D". Every device has a unique ID (UID), which is what must be remembered.
- The Command Line Tools are installed on every Mac with Homebrew (`swiftc` at `/usr/bin/swiftc` here). The release plan already settles that native code is built from source by the tap, not shipped signed.
- `record.py` opens `CAPTURE_DEVICE` by name through PortAudio, unchanged.

## Goals / Non-Goals

**Goals:**
- No Audio MIDI Setup step: installing BlackHole and setting the call app's speaker to the system default is the whole audio setup.
- Any output works, chosen afresh at each start, with the measured clock and drift settings.
- No leftover device after a normal stop, a failed start, or a crash followed by `clara start`/`clara stop`.
- One fewer Homebrew dependency (`switchaudio-osx`).

**Non-Goals:**
- Replacing BlackHole (Core Audio process taps are phase 5 of the release plan).
- Following a headset change during a call. If the headset is unplugged mid-call, the recording continues and the user hears nothing until the call ends, as today.
- Changing the alert-sound output or the input device.
- A GUI or a menu item for the routing.

## Decisions

### 1. A small Swift helper, `clara-audio`, holds all Core Audio code

One source file, `clara-audio.swift`, built by `install.sh` with `swiftc -O` into `~/.local/share/clara/clara-audio`. Its commands, each printing one line and exiting non-zero with a message on failure:

| Command | Does | Prints |
|---|---|---|
| `start <capture name>` | Inspects the current output (decision 3), handles a leftover device (decision 4), builds "Clara Call Output", switches to it | `switched <uid of the previous output>`, or `unchanged <why>` |
| `stop <uid>` | Switches the output to `<uid>` (or, for a session from before this change, the one output with that exact name), then destroys "Clara Call Output" | `restored <name>` or `restored nothing: <why>` |
| `describe <capture name>` | Reads only: what `start` would do now | e.g. `would build from "Realtek USB2.0 Audio"` |

Bash keeps the session logic it has today (`prev_output`, notifications, the order of start and stop steps); every decision about devices lives in the helper, which makes no decision bash could get wrong by quoting a name.

- *Alternative: Python `ctypes` to Core Audio and Core Foundation.* Standard library and no build step, but building `CFDictionary`/`CFArray` values by hand through `ctypes` is fragile: a wrong type is a crash or silent misbehaviour, not an error message. Rejected.
- *Alternative: PyObjC.* A large new dependency that still leaves the Core Audio C API awkward. Rejected.
- *Alternative: ship a prebuilt binary.* Needs signing to be trusted, which the release plan rules out. Rejected.
- *Alternative: one permanent device created at install, re-pointed at each start.* Saves a create/destroy per call but leaves a device the user sees all the time, and re-pointing it is as much code. Rejected: the temporary device is what makes "nothing in Audio MIDI Setup" true.

### 2. The device

- Name "Clara Call Output", fixed UID `com.clara.call-output`, public, stacked.
- Subdevices: the current output first, then the capture device.
- Main (clock) subdevice: the capture device. Drift compensation on the current output, off on the capture device. This is the hand-made setup, field for field.
- The capture device is found by exact name (`CAPTURE_DEVICE`, the same name `record.py` opens). No match, or more than one, is an error naming it.

### 3. What `start` does with the current output

| Current output | Action |
|---|---|
| An ordinary device | Build from it and switch; `prev_output` gets its UID |
| "Clara Call Output" (UID `com.clara.call-output`) | Decision 4 |
| The capture device itself, or another aggregate whose subdevices include it (a hand-made "Calls Output") | Nothing: audio already reaches the capture device. `unchanged`, and bash writes no `prev_output` |

Leaving a hand-made device alone keeps the owner's current setup working during the move, and respects a user who routes on purpose, without the removed `CALL_OUTPUT` key.

### 4. Leftovers are found by UID, and recovered from the device itself

Before building, `start` looks up `com.clara.call-output`. If it exists and is the current output, its non-capture subdevice is the output in use: that is what is remembered and rebuilt. If it exists but isn't the current output, it is destroyed. Either way, exactly one "Clara Call Output" exists afterwards. This replaces the old guess from the input device, which only worked for headsets that are both input and output.

`stop` always destroys the device after restoring, so the existing crash paths (`clara stop`, or `clara start` finishing an orphaned session through `restore_output`) clean up without new code paths in bash.

### 5. `prev_output` holds a UID

Restoring by name would pick the wrong one of two "DELL U2518D" outputs. `stop` takes a UID; if no device has it, it falls back to one output with exactly that name, so a session interrupted before the upgrade, whose `prev_output` holds a name, still restores. If neither is found (the headset was unplugged), it destroys the device and lets macOS choose the output, and says so.

### 6. `CALL_OUTPUT` is removed; `SWITCH_OUTPUT` stays

`clara_config.py` gets a `REMOVED` table beside `RENAMED`, so the key stops every command with "CALL_OUTPUT was removed: Clara now builds the call output itself; delete this line". `SWITCH_OUTPUT = false` keeps meaning "leave the output alone": the escape hatch for users who route audio themselves.

- *Alternative: deprecate `CALL_OUTPUT`, ignored with a warning.* Not breaking, but it keeps a key that does nothing and lets the old setup linger unnoticed. Rejected.
- *Alternative: keep `CALL_OUTPUT` as a fallback the system switches to when building fails.* Two routing paths to keep working, and the fallback only works with the one headset the hand-made device holds. Rejected; selecting a hand-made device by hand still works through decision 3.

### 7. Messages, doctor and the status warning

- The silence notification and the `no_call_audio` warning ask whether the call app's speaker is set to the system default, the one setting the user still controls. The JSON `code` is unchanged; the message changes, and the golden tests in `tests/test_clara_status.py` with it.
- `doctor` replaces the "output device" and `SwitchAudioSource` checks with: the helper exists and runs (✗ "run ./install.sh" otherwise), and a `·` line from `clara-audio describe`. It never builds, deletes or switches a device, so running it during a call is harmless.

### 8. Install

`install.sh` checks for `swiftc` before installing anything ("Install the Command Line Tools first: xcode-select --install", exit 1), drops `switchaudio-osx` from `brew install`, and builds the helper into the app folder. The binary is not committed. For development, the CLAUDE.md copy command gains the `swiftc` line.

## Risks / Trade-offs

- [A public aggregate device survives a crash and shows up in Sound settings as "Clara Call Output"] → found and removed by UID at the next start or stop (decision 4); a doctor `·` line would be a cheap addition if it turns out to linger after reboots. Checked in tasks.
- [Bluetooth headsets drop to a low-quality profile while their mic is in use, and may report a different sample rate] → drift compensation on the output handles rate differences, as in the hand-made device; checked manually with AirPods-class and wired headsets.
- [Creating a device makes Core Audio briefly re-route; the call app may glitch for a moment at start] → same as switching today; the switch happens before the recorder starts.
- [The call app is set to a specific speaker, not the system default] → it never plays to Clara's device, so `others.wav` is silent; the silence warning now names exactly this setting.
- [`swiftc` versions differ across macOS releases] → the helper uses only Core Audio C APIs and Foundation, no recent Swift features; the release plan's CI on macOS runners builds it.
- [Speakers instead of headphones] → unchanged: loud bleed is not deduplicated (ARCHITECTURE §7).

## Migration Plan

Steps for the owner's Mac, outside a call:
1. Delete the `CALL_OUTPUT` line from `~/.config/clara/config.toml` (until then every command stops with the removed-key message).
2. Copy the files and build the helper (`./install.sh`, or the CLAUDE.md copy command with its `swiftc` line).
3. Optionally delete the hand-made "Calls Output" in Audio MIDI Setup, and `brew uninstall switchaudio-osx`. Keeping "Calls Output" is harmless: Clara only uses it if it is the current output at start (decision 3).

Effect on data:
- **Transcripts in `~/Calls`:** untouched; nothing about transcription or output files changes.
- **Pending sessions in `~/Calls/.raw`:** untouched. A session whose recording was interrupted before the upgrade has a `prev_output` holding a name; `stop` restores it by name (decision 5).
- **Rollback:** copy the previous files back, `brew install switchaudio-osx`, add `CALL_OUTPUT = "Calls Output"` back only if it was customised (it is the old default), and recreate "Calls Output" in Audio MIDI Setup if it was deleted. Delete any leftover "Clara Call Output" there too, since the old code doesn't know it. A session recorded by the new code and interrupted before the rollback has a UID in `prev_output`, which the old code can't switch to by name: the output stays where it is and is set by hand. Transcripts and pending sessions need nothing.

## Open Questions

- ~~Does a public aggregate created by a process survive a reboot?~~ Yes, by the saved Core Audio settings (Findings, task 1.4). Decision 4 already recovers it at the next start or stop; a `doctor` line for a leftover when nothing is recording remains a possible addition.

## Findings & wrong turns

- **Device lookups (task 1.1).** `clara-audio list` on the owner's Mac shows both "DELL U2518D" outputs with different UIDs, confirming that names can't identify the output to restore (decision 5). It also shows two hand-made Multi-Output Devices ("Calls Output" and "Calls Output Realtek"), both containing `BlackHole2ch_UID`, so decision 3 leaves either alone. A subdevice UID can name a headset that isn't connected now ("Calls Output" lists a Bluetooth headset that is absent from the output list), so lookups go by the device list, never by trusting an aggregate's subdevices to exist.
- Core Audio returns names, UIDs and the subdevice list as +1 CoreFoundation references; the helper reads them through `Unmanaged` and takes ownership, and restricts the fixed-size readers to `BitwiseCopyable` types so a CF value can't be read through them by mistake.
- **Building the device (task 1.2).** `clara-audio start "BlackHole 2ch"` with the output on the Realtek printed `switched <Realtek UID>`; the system output became "Clara Call Output" with BlackHole as clock and drift correction on the Realtek only, and a 1 kHz tone played to the system output reached BlackHole (max −2 dB). With "Calls Output Realtek" selected it printed `unchanged …` and built nothing; with a capture device that doesn't exist it exited 1 with the reason and left the output as it was.
- *Wrong turn:* drift correction first read as off everywhere. `kAudioAggregateDevicePropertyActiveSubDeviceList` returns the real devices, which have no drift property; the setting lives on the aggregate's owned objects of class `kAudioSubDeviceClassID`.
- The owner's hand-made "Calls Output Realtek" has the clock the other way round (Realtek as clock, drift correction on BlackHole), unlike the measured setup in `2026-10-27-garbled-call-track`. Clara's own device follows the measured setup; the hand-made one is left as is.
- **Stop and describe (task 1.3).** `stop <UID>` and `stop "Realtek USB2.0 Audio"` (an old-style name) both restored the Realtek and removed the device; `describe` left the device list unchanged. A name two outputs share ("DELL U2518D") and a headset that isn't connected both give `restored nothing: <why>; the output is now "<what macOS chose>"`, exit 0, and no leftover device.
- *Wrong turn:* the first `restored nothing` path failed reading the new output (OSStatus `who?`): right after a device is deleted, the default output still names it for a moment. Both `stop` and `start`'s leftover path now wait for the default to settle (up to 2 s).
- **Leftovers (task 1.4).** `start` twice left one device, still built from the Realtek. `start`, the output switched by hand to the laptop speakers, then `start` again: the old device was deleted and the new one built from the speakers (`switched BuiltInSpeakerDevice`). Whether it survives a reboot was answered without rebooting: coreaudiod saves every public aggregate it keeps across restarts in `/Library/Preferences/Audio/com.apple.audio.SystemSettings.plist` (both hand-made "Calls Output" devices are there), and "Clara Call Output" appeared in that file within 3 s of `start` and left it on `stop`. So after a crash or reboot mid-call it is still there, still playing to the headset and BlackHole, until the next `clara start` or `clara stop` removes it (decision 4). Inferred from the saved settings, not from an actual reboot. Its UID also stays in the file's "preferred devices" history of recent outputs after `stop`, as any former output's does; macOS skips entries for devices that no longer exist.
- **End to end, temp config (tasks 3.x, 5.4, 5.5).** A 10 s 1 kHz tone recorded through Clara Call Output came out 10.00 s long with no gap over one sample, and `me.wav`/`others.wav` lengths within 0.05 s, both on the Realtek and on the laptop speakers. A failed start (`MIC_DEVICE = "No Such Mic"`) and a `kill -9` of the recorder followed by `clara stop` both left the output on the Realtek and no device. With "Calls Output Realtek" selected, `clara start` printed `Output left as it is: …` and wrote no `prev_output`. `doctor` prints `✓ audio helper` and the `·` line, and `✗ … run ./install.sh` with exit 1 when the helper is missing.
- **Menu path (task 5.5, without the title dialog).** `clara-menu.sh`'s own `start_detached` (the launchd job) with a temp config, then `clara-menu.sh stop`: the output became "Clara Call Output" and went back to the Realtek, the 10 s tone came out 10.00 s with no cuts, and `me.wav` held real mic signal (93 % non-zero samples), so the helper and the mic permission both work under launchd. The first run's `me.wav` was 0.69 s shorter than `others.wav`; four repeats (two through the menu, two from the terminal) differed by 0.04–0.16 s, so it was a one-off at the mic's first open, in `record.py`, which this change doesn't touch.
- **Bluetooth in call mode (task 5.5, instead of a real call).** AirPods Pro as the output, and as `MIC_DEVICE` in a temp config, which puts them in the hands-free profile a call app uses (mic at 24 kHz). "Clara Call Output" was built from the AirPods with BlackHole as clock and drift correction on the AirPods; the 10 s 1 kHz tone came out 10.00 s at 1000 Hz with no gap over one sample, and `me.wav` (24 kHz) and `others.wav` (44.1 kHz) were within 0.12 s. The owner heard the tone in the AirPods. `stop` restored the AirPods. A real call app was not used.
- The `list` command meant as temporary in task 1.1 stays as a debug command: CLAUDE.md uses it to find a device's UID by hand.
