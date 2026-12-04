# Bug Report

## Symptom

Setup stage (`clara doctor`, `clara devices`), every time:

- `clara doctor` passes a `MIC_DEVICE` or `CAPTURE_DEVICE` that the recorder can't open. A name that is only part of a device's name ("MacBook Pro" for "MacBook Pro Microphone", "BlackHole" for "BlackHole 2ch") gets ✓, and the next `clara start` fails with `input device not found`.
- `clara devices` exits with status 251 and, after the list, prints ffmpeg's errors (`Error opening input: Input/output error`, `Error opening input files: …`). Each name is prefixed with `[AVFoundation indev @ 0x…] [n]`.

## Reproduction

Ran, with `scripts/test-env.sh` (temp config, no recording, no audio switched):

1. `scripts/test-env.sh <dir> && source <dir>/env`, then set `MIC_DEVICE = "MacBook Pro"` in `<dir>/xdg/clara/config.toml`.
2. `"$CLARA_APP_DIR/clara" doctor` prints `✓ mic 'MacBook Pro'`.
3. `record.find_input("MacBook Pro")` (what `clara start` runs) exits with `input device not found: 'MacBook Pro'`.
4. `clara devices; echo $?` prints the list, the ffmpeg errors, and `251`.

On the devices connected today, ffmpeg's names and the recorder's (PortAudio) names are the same, so the first suspicion, that `clara devices` lists different names, did not reproduce.

## Expected vs Actual

**Expected:** `audio-setup`, "Doctor checks the setup": a ✓ for the capture and mic devices means they can be recorded from. `audio-setup`, "Listing devices": `clara devices` lists the exact names to use for `MIC_DEVICE` and `CAPTURE_DEVICE`. The specs are silent on its exit status.

**Actual:** doctor's ✓ only means some device's name contains the configured text. `clara devices` lists the names inside ffmpeg's log prefixes, followed by errors, and exits 251.

## Severity

Neither audio lost nor transcript wrong: a recording with the bad name fails to start, visibly, with a hint to run `clara devices`. The cost is a doctor check that says "All good." for a setup that can't record, found only when a call starts.
