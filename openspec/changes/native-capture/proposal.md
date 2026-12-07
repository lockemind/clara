# Proposal

## Why

Clara captures the call through BlackHole: a third-party driver installed with a password prompt, a system output switched to "Clara Call Output" during every call (the volume keys stop working), and call audio lost for the rest of the call if the output changes. The phase 5 spike ([docs/initiatives/2026-12-05-process-tap-spike.md](../../../docs/initiatives/2026-12-05-process-tap-spike.md)) showed that a Core Audio process tap (macOS 14.2+) records everything the Mac plays with no lost samples, no cuts, both tracks the same length, and that it keeps recording across an output change.

## What Changes

- New config key `CAPTURE`: `"tap"` (default) records the call through a process tap; `"blackhole"` keeps today's route (BlackHole, "Clara Call Output", `record.py`). On macOS older than 14.2, `"tap"` falls back to BlackHole with a one-line note. **BREAKING** for existing installs: calls are captured through the tap after updating, unless the config sets `CAPTURE = "blackhole"`.
- The audio helper gains `clara-audio record SESSION MIC`: one private aggregate with the mic as clock and a global tap of every process except Clara's own, with drift correction on the tap, writing `me.wav` and `others.wav` (mono 16-bit, the mic's rate, headers kept readable). It stops on SIGTERM like `record.py`. With the tap, nothing switches the system output and no "Clara Call Output" is built; `CAPTURE_DEVICE` and `SWITCH_OUTPUT` apply only to `"blackhole"`.
- The helper also lists and checks inputs (`clara-audio inputs`, `clara-audio check-input NAME…`), so with the tap `clara devices` and `clara doctor` use the recorder that opens the mic.
- `clara doctor` with the tap: checks macOS 14.2+, the helper and the mic; no capture-device line; a `·` line says the call is recorded from every app's sound.
- The silence warning for `others.wav` names the right cause: with the tap, the system-audio-recording permission.
- `Clara.app`'s `Info.plist` gets `NSAudioCaptureUsageDescription`, so macOS can ask for the system-audio permission.
- `install.sh` installs BlackHole only on macOS older than 14.2; README presents it as optional.

Nothing new leaves the Mac. The tap records audio locally into the same session files as today.

## Capabilities

### New Capabilities
- `call-capture`: how the call's audio is captured — the tap recorder, the `CAPTURE` choice and its fallback, and the permission it needs.

### Modified Capabilities
- `recording`: the two-track recorder requirement now depends on `CAPTURE`; start/stop restore the output only when they switched it; the call-audio silence warning names the tap's permission.
- `audio-setup`: device listing and doctor follow `CAPTURE`; output switching and its doctor line apply only to BlackHole.
- `configuration`: the new `CAPTURE` key.
- `installation`: BlackHole installed only before macOS 14.2.
- `menu-bar-app`: the app declares the system-audio usage description.

## Impact

- Code: `clara-audio.swift` (`record`, `inputs`, `check-input`), `clara` (start, stop, devices, doctor), `clara_config.py` (`CAPTURE`, default `"tap"`), `clara_status.py` (warning text), `menubar/Info.plist`, `install.sh`; `record.py` unchanged (BlackHole path only).
- Tests: `tests/test_clara_config.py`, `tests/test_clara_status.py`; tone tests by hand with `scripts/tone-check.py`.
- Docs: README (install, "how the call is recorded", config table), ARCHITECTURE §4.1 (capture) and §6 (keys), HOW-IT-WORKS §1, CLAUDE.md (layout and testing recipe), `Formula/clara.rb` caveats.
- New config key: `CAPTURE`, default `"tap"`.

## Decisions for the owner

Answered 2026-12-05 (all defaults): the tap is the default on 14.2+; BlackHole stays as `CAPTURE = "blackhole"` for at least one release; a Swift recorder writes both tracks with the mic as clock; Clara's own sounds are left out of the tap; BlackHole is optional on 14.2+.
