# Investigation

## Hypotheses

Lessons already paid for:

- *ffmpeg's avfoundation input drops BlackHole audio*: ruled out as a cause, since this is about listing and checking names, not recording. It is why the recorder uses PortAudio and not ffmpeg, which is what lets the two disagree.
- The other lessons (zero runs, hallucinations, the call-output clock, Core Audio drift, AppleScript quoting) are about recording and transcripts, not device names.

### H1: `clara devices` lists different names from the ones the recorder opens
- **Test:** compare `clara devices` (ffmpeg avfoundation) with `sounddevice.query_devices()` inputs (PortAudio, what `record.py` opens), with the devices connected today.
- **Result:** the same four names in the same order: Insta360 Link, BlackHole 2ch, MacBook Pro Microphone, Microsoft Teams Audio.
- **Verdict:** ruled out for these devices; untested for Bluetooth and aggregate devices. The two lists come from different frameworks (AVFoundation's capture devices, Core Audio through PortAudio), so nothing guarantees they stay the same.

### H2: doctor accepts a name the recorder rejects
- **Test:** temp config with `MIC_DEVICE = "MacBook Pro"`; run `clara doctor`, then `record.find_input("MacBook Pro")`.
- **Result:** doctor printed `✓ mic 'MacBook Pro'`; `find_input` exited with `input device not found: 'MacBook Pro'`.
- **Verdict:** confirmed. `cmd_doctor` runs `grep -qF "] $MIC_DEVICE"` on the ffmpeg listing, which matches any line containing `] MacBook Pro`; `find_input` compares names exactly.

### H3: `clara devices` fails because ffmpeg can't open its input
- **Test:** `clara devices; echo $?`.
- **Result:** the list, then `Error opening input: Input/output error`, `Error opening input files: …`, exit 251.
- **Verdict:** confirmed. `ffmpeg -list_devices true -i ""` lists the devices and then tries to open the empty input, which always fails. `cmd_devices` passes ffmpeg's status on.

### H4 (apply): a listed, checked mic records silence
- **Test:** end-to-end check (task 3.2) with `MIC_DEVICE = "MacBook Pro Microphone"`, then `"Insta360 Link"`, `SWITCH_OUTPUT = false`, 3 s each.
- **Result:** the built-in mic's `me.wav` was all zeros; the Insta360's had 86 % non-zero samples. `ioreg` reports `AppleClamshellState = Yes`: with the lid closed, macOS keeps the built-in mic listed but delivers silence.
- **Verdict:** confirmed, and outside this fix. `clara devices` lists it and `doctor` passes it, because the device exists and opens; the in-call silence check (`SILENCE_CHECK_SECONDS`) is what reports it. Follow-up: doctor could warn when `MIC_DEVICE` is the built-in mic and the lid is closed.



`clara` (`cmd_devices`, and `cmd_doctor`'s device checks) asks a different framework than the recorder. `cmd_devices` shows ffmpeg's AVFoundation log, ffmpeg's open error and exit status included. `cmd_doctor` matches a substring of that log. `record.py` (`find_input`) opens devices through PortAudio and needs an exact name. So doctor's ✓ doesn't mean the recorder can open the device, and nothing ties the listed names to the opened ones.

## Fix

`record.py` gains two options built on `find_input`'s own device list, so the names listed, checked and opened come from one place:

- `record.py --list`: the input devices PortAudio sees, one exact name per line, the system default marked. `clara devices` prints it with a heading saying the names go in `MIC_DEVICE` or `CAPTURE_DEVICE`, and exits 0.
- `record.py --check NAME…`: exit 0 when every name is an exact input name (or `default`), else print each missing one and exit 1. `cmd_doctor` uses it for the capture and mic checks, with the same ✓/✗ lines and hints as today.

Rejected:
- *Anchor the grep* (`"] $NAME$"`): fixes the partial match, but doctor would still check ffmpeg's list while the recorder opens PortAudio's (H1).
- *List through `clara-audio`*: Core Audio names, but still not the library that opens the device; the recorder is the authority.

Doctor keeps its ffmpeg check: transcription still decodes with ffmpeg.

- **Leaves the Mac:** nothing new.
- **Docs:** README (the `clara devices` line in Use); ARCHITECTURE §2 runtime dependencies (ffmpeg no longer lists devices; `sounddevice` does), §4.4 commands (`clara devices`, `clara doctor`); CLAUDE.md's lesson that ffmpeg is "fine for decoding and for listing devices" becomes "for decoding".

## Spec Impact

(c) MODIFIED `openspec/specs/audio-setup/spec.md`:
- "Listing devices": names come from the recorder's own device list, one per line, exit 0; scenario that every listed name can be used as `MIC_DEVICE`.
- "Doctor checks the setup": a device gets ✓ only when the recorder can open it by that exact name; scenario for a partial name.

## Affected Data

None. A bad name made `clara start` fail before anything was recorded, so no session or transcript was affected.
