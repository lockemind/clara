# Design

## Context

Today `clara start` runs `clara-audio start "$CAPTURE_DEVICE"` (build "Clara Call Output", switch to it), then `record.py SESSION MIC CAPTURE` (PortAudio, two input streams); `clara stop` sends SIGTERM and runs `clara-audio stop <prev_output>`. `clara devices` and `doctor` ask `record.py --list/--check`, so a listed name is one the recorder opens. The spike (`spikes/process-tap/tap-record.swift`) proved the tap recorder; this change moves it into `clara-audio` and wires it in. See proposal.md for the why.

## Goals / Non-Goals

**Goals:**
- With `CAPTURE = "tap"`, a call records with no BlackHole, no output switch and no "Clara Call Output".
- Same session layout and stop protocol, so `transcribe.py`, `clara status`, the menu app and crash recovery need no change beyond messages.
- BlackHole stays complete and selectable for at least one release.

**Non-Goals:**
- Tapping only the call app's processes (brittle: browsers and call apps spread audio over helper processes; see the spike).
- Following a mic that disappears mid-call (AirPods disconnect). `record.py` doesn't either; a follow-up if it matters.
- Removing BlackHole support or `record.py`.

## Decisions

1. **The recorder lives in `clara-audio`** (`record`, `inputs`, `check-input`, `tap-available`), not a second binary: one Swift file already holds the Core Audio property helpers, one build step, one thing `doctor` checks. Alternative, a separate `clara-tap` binary: duplicates the helpers and the install/formula steps.
2. **One private aggregate, the mic as clock, the tap with drift correction** (as measured in the spike): both tracks share a clock, so they come out the same length sample for sample, and `me.wav`/`others.wav` are written at the mic's rate (24 kHz for AirPods in call mode, which Whisper's 16 kHz doesn't miss). Alternative, two independent devices: two clocks drifting apart, which is what the aggregate avoids.
3. **A global tap excluding the helper's own process.** Clara plays nothing itself: notification sounds come from macOS's notification process, which also plays call apps' notifications, so excluding it is not Clara's call; recorded in Risks.
4. **Readable after a kill.** The writer patches the WAV header's two size fields after each write, like Python's `wave` does for `record.py`, so a crashed recording is still transcribed (recording spec). Writes happen on a serial queue off the audio thread; the IO proc only copies.
5. **Device names as the recorder sees them.** `inputs` lists Core Audio input devices by `kAudioObjectPropertyName` with the default marked; `check-input` and `record` accept `default` or an exact name, and refuse an ambiguous one. With `CAPTURE = "tap"`, `clara devices` and `doctor` call these, so the lesson "the recorder lists and checks its own names" holds for both paths.
6. **Fallback is decided by the helper**: `clara-audio tap-available` exits 0 on macOS 14.2+ (`#available`), and `clara` uses BlackHole otherwise with "note: process taps need macOS 14.2; recording through BlackHole". Using `#available` also keeps the file compiling on 14.0/14.1, the formula's minimum.
7. **`CAPTURE` is a new key with values `tap`/`blackhole`**, checked by `clara_config.py` like `SUMMARY`. `CAPTURE_DEVICE` and `SWITCH_OUTPUT` keep their meaning, only for `blackhole`. The starter config doesn't write `CAPTURE`, so the default applies and a rollback to an older Clara doesn't trip on an unknown key.
8. **Permission.** There is no public API to ask whether system-audio recording is allowed: a denied tap delivers zeros. The existing 30 s silence check already notices zeros; with the tap its message names the permission instead of the call app's speaker. `Clara.app` declares `NSAudioCaptureUsageDescription`, and its stable signature should keep the grant across upgrades as it does the microphone's (owner check).

## Risks / Trade-offs

- [System sounds and music land in `others.wav`] → They did with BlackHole too (it records the system output). The hallucination filter and diarization already cope with non-speech.
- [First recording waits on the permission prompt] → `clara start`'s 1.5 s check only tests that the recorder is alive, which it is while macOS asks. The first seconds of that first call may be silent; README says to allow it before the first call (start and stop a test from the menu).
- [The mic disappears mid-call] → the aggregate loses its clock and the recording stops capturing; as with `record.py` today. Follow-up.
- [Denied permission is silent] → the silence check and `clara status` warning name it.

## Migration Plan

Updating installs the new helper; the next `clara start` records through the tap. Existing transcripts in `~/Calls` are untouched. Pending sessions in `~/Calls/.raw` have the same layout and are transcribed as before; a recording running during the update keeps its old recorder until it stops (CLAUDE.md: don't update during a recording). Rollback: `CAPTURE = "blackhole"` in the config, or reinstall the previous version (then remove that line, which it doesn't know). Sessions recorded through the tap stay ordinary sessions either way.

## Findings & wrong turns

(filled in during apply)
