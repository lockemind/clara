# Native capture through a process tap (phase 5 spike)

**Status:** done (follow-ups open)

## Problem

Clara captures the call through BlackHole: `clara start` builds "Clara Call Output" (the headset plus BlackHole), switches the system output to it, and records BlackHole. That needs a third-party driver (a cask with a password prompt), switches the user's output during every call, and breaks when the output changes mid-call. macOS 14.2 added Core Audio process taps: an app can record what other processes play, before it reaches any device. The plan (phase 5) is to find out whether a tap records the call as faithfully as BlackHole, before any change to Clara.

## Approach

`spikes/process-tap/tap-record.swift`, a standalone helper, writes the session layout `record.py` writes (`me.wav`, `others.wav`), so `scripts/tone-check.py` measures it unchanged:

- a global stereo tap of every process (`CATapDescription(stereoGlobalTapButExcludeProcesses: [])`), private, unmuted so the user still hears;
- one private aggregate with the mic as its clock and the tap as a sub-tap with drift correction, so both tracks share a clock;
- the IO proc's sample times are checked for gaps, so a dropped buffer is counted, not guessed.

Nothing in Clara changes during the spike.

## Tests

Each plays a 10 s 1 kHz tone (`afplay`) while the helper records, then `tone-check.py`:

1. The current headset, mic = the system input.
2. Bluetooth (AirPods) in call mode, mic = the AirPods.
3. The output changed mid-tone (headset → speakers), which BlackHole's route can't survive.
4. Call audio only (`none`), for the tap's own clock.

Pass: tone length within 20 ms of 10 s, no cut over 1 ms inside the tone, no sample-time gaps, both tracks the same length.

## Findings

| Test | Clock | Tone | Longest cut | Gaps | me / others |
|---|---|---|---|---|---|
| 1. Headset (USB), mic = system input (a USB webcam mic) | the mic, 48 kHz | 10.00 s, 1000 Hz | 0.00 ms | 0 | 12.04 s / 12.04 s |
| 2. AirPods in call mode, mic = AirPods | the AirPods mic, 24 kHz | 10.00 s, 1000 Hz | 0.00 ms | 0 | 11.72 s / 11.72 s |
| 3. Output AirPods → MacBook speakers mid-tone, mic = AirPods | the AirPods mic, 24 kHz | 10.00 s | 1014 ms at the switch | 0 | 11.44 s / 11.44 s |
| 3b. Same, mic = webcam | the webcam mic, 48 kHz | 10.00 s | 1027 ms at the switch | 0 | equal |
| 3c. Output USB headset → MacBook speakers (both wired), mic = webcam | the webcam mic, 48 kHz | 10.00 s | 1066 ms at the switch | 0 | equal |
| 4. Call audio only | the output, 48 kHz | 10.00 s, 1000 Hz | 0.00 ms | 0 | – / 11.90 s |

**The hole at an output change is the player's, not the tap's.** In test 3 every run had a hole of about 1 s exactly at the switch, while the tone still spanned 10.00 s, so that second wasn't captured but wasn't delayed either. It happened with any clock and between two wired devices, so it isn't Bluetooth. In a repeat (3d), the webcam mic, on the same clock as the tap, heard the speakers: during the tap's hole (4.70–5.75 s) the speakers were silent too, and the tone reached the mic at 5.95 s, about 0.2 s after the tap resumed (the speakers' own latency). So macOS dropped that second while it moved `afplay` to the new device, and the listener didn't hear it either; the tap recorded everything that was played. With BlackHole the same change loses the call audio for the rest of the call, since the output is no longer "Clara Call Output". A witness run with a separate Python recorder on the MacBook mic recorded nothing usable; the shared-clock mic track made it unnecessary.

- The first run measured 9.36 s, a wrong turn: the helper's first start waited on the system-audio permission prompt (for the terminal app that ran it), so the tone started before the recording. With the test playing only after the helper reports `recording`, it measured 10.00 s. Once granted, the helper starts in 0.14 s.
- The aggregate delivers one buffer per stream: the mic's first (1 channel), the tap's last (2 channels), at the aggregate's rate (the tap's drift correction resamples to the mic's clock), so both files come out sample for sample the same length.
- The system output wasn't touched: no "Clara Call Output", no BlackHole.
- With AirPods in call mode the aggregate runs at the mic's 24 kHz, so the call track is resampled to 24 kHz. Whisper reads 16 kHz, so nothing is lost for the transcript.
- The global tap records every process: notifications, music, and Clara's own start beep land in `others.wav`. Excluding Clara's processes is easy (`stereoGlobalTapButExcludeProcesses:`); tapping only the call app (by process) is possible but brittle, since browsers and call apps spread audio over helper processes.
- Wrong turn, found in the change that followed (`native-capture`): the first run's late start was not the permission prompt. With the tap's auto-start on, the aggregate delivers nothing, the mic included, until some app plays sound; the later runs had audio playing. Clara's recorder turns auto-start off.
- Permission: the first tap triggers macOS's system-audio-recording prompt for the responsible app (here the terminal). For Clara.app it would be the app, whose stable signature (ARCHITECTURE §4.4.1) should keep the grant across upgrades like the microphone's; the app's `Info.plist` needs `NSAudioCaptureUsageDescription`.
- Also seen: a leftover "Clara Call Output" device while not recording, probably from the stop at the end of the owner's test call from Clara.app. Harmless while unused; a native capture removes it entirely.

## Conclusion

The tap holds on every test: no lost samples, no cuts, equal track lengths, and it survives an output change, which BlackHole doesn't. Recommended: an OpenSpec change making the tap the call capture on macOS 14.2 and later (the API's first version), with BlackHole kept as a setting for at least one release.

## Changes

- `spikes/process-tap/tap-record.swift`: the spike helper (not part of Clara).

## Verification

Tests 1–4 above, 2026-12-05, measured with `scripts/tone-check.py` and the IO proc's sample-time gap count.

## Follow-ups

- Owner check: a real call (Teams, Meet in a browser) recorded through the tap, since call apps use voice-processing audio and spread it over helper processes; `afplay` is a stand-in.
- Owner check: the system-audio prompt from Clara.app, and that the grant survives an upgrade.
- The leftover "Clara Call Output" after the test call: find which stop path left it.
