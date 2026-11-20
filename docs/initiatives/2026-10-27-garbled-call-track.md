# Garbled call track

**Status:** done; follow-ups open

## Problem

A 2026-10-27 call (session A) came out with the other side distorted. `me.wav` was perfect. `others.wav` was barely understandable, and the transcript was full of hallucinations: 140 call-track segments were dropped, against 31 the day before.

## Findings

- **Samples were missing, not damaged.** `others.wav` was 220 s shorter than `me.wav` (3346.7 s vs 3564.8 s for a 3566 s call). Nearly every earlier call lost about 10% the same way. Whisper coped, but those transcripts were degraded too.
- **ffmpeg's avfoundation input was the cause.** A 1 kHz, 10 s tone played through *Calls Output* came back as 9.2–9.5 s with about 50 cuts of ~12 ms. The result was the same when playing straight into BlackHole (bypassing the Multi-Output Device), with BlackHole at 44.1 or 48 kHz, and with `-thread_queue_size 8192`.
- **BlackHole, the headset and the routing were fine.** PortAudio (`sounddevice`) captured the same tone in full: 10.00 s, 0 cuts.
- The Audio MIDI Setup was already sane: *Calls Output* uses BlackHole as its clock, with drift correction on the headset.
- **Wrong turns, for the record:**
  - Counting runs of exact zeros flagged about 4,900 "dropouts". They were the call app gating silence, not lost audio: only gaps that fall inside speech matter.
  - A "stale Multi-Output Device" theory (recording started while already on *Calls Output*) was disproved by a direct test.
- **Side bug:** if the output was already *Calls Output* at `clara start`, `clara stop` restored to *Calls Output*, leaving the Mac stuck on it with the volume keys dead.

## Changes

Commit hashes are from the private history that predates the public repository.

- `64c1d86`: `record.py` records both tracks through PortAudio, at each device's own rate (the transcriber resamples when it decodes). `clara` runs it in place of ffmpeg, writing `record.pid` and `record.log`. `sounddevice==0.5.6` is added to `requirements.txt`.
- `11db9e0`: when starting from *Calls Output*, `stop` restores to the current input device if that device is also an output (the headset). Otherwise it leaves the output alone.

## Verification

- A real `clara start`/`stop` with a throwaway config: `me` and `others` lengths match (53.0 s vs 53.2 s), the tone came back at 9.998 s of 10 s with 0 cuts, and the background transcription produced a correct transcript.
- Output restore was tested starting from the headset (restores to the headset) and from *Calls Output* with the headset mic (restores to the headset). With the built-in mic it is left on *Calls Output*.
- All 47 unit tests pass.

## Follow-ups

- [ ] Push `main`.
- [ ] Warn on `clara stop` when `others.wav` is noticeably shorter than `me.wav` (more than 2%). That check would have caught this a week earlier.
- Session A can't be recovered: the samples were never recorded.
- [ ] Possible: drop a remote "speaker" who only produces filler or hallucinations. In session A, Speaker 1 was a phantom.
