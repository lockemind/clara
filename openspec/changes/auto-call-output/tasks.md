# Tasks

## 1. The audio helper

- [x] 1.1 Write `clara-audio.swift` with the device lookups: list output devices (UID, name, transport type, subdevice UIDs for aggregates), read and set the default output, find a device by UID and by exact name (error on none or several); verify by building it with `swiftc -O` and checking that a temporary `list` debug command prints both "DELL U2518D" outputs with different UIDs.
- [x] 1.2 Add `start <capture name>` per design §2–§4 (public stacked aggregate "Clara Call Output", UID `com.clara.call-output`, current output first with drift compensation, capture device as main subdevice; leave an output that already reaches the capture device alone; recover or destroy a leftover by UID); verify by running it with output on the headset: Audio MIDI Setup shows "Clara Call Output" with BlackHole as clock and drift correction on the headset only, the system output is that device, and it printed `switched <headset uid>`.
- [ ] 1.3 Add `stop <uid-or-name>` (restore by UID, else by one exact name, else let macOS choose and say so; then destroy the device) and `describe <capture name>` (reads only); verify with `stop` after 1.2 (output back on the headset, device gone), `stop` with an old-style name, and `describe` leaving the device list unchanged (compare `list` before and after).
- [ ] 1.4 Check leftover handling: run `start`, kill nothing, run `start` again (one device, still built from the headset); run `start`, then switch the output by hand to the speakers and run `start` again (old device destroyed, new one built from the speakers); record whether "Clara Call Output" survives a reboot, and write the answer to the open question in design.md Findings.

## 2. Config and status

- [ ] 2.1 Remove `CALL_OUTPUT` from `KEYS` in `clara_config.py` and add a `REMOVED` table whose message is "CALL_OUTPUT was removed: Clara now builds the call output itself; delete this line"; verify with `ConfigFileTest` defaults updated and a `ConfigErrorTest` asserting the exact message.
- [ ] 2.2 Change the `no_call_audio` message in `clara_status.py` to "no call audio captured so far — is the call app's speaker set to the system default?" and drop its `CALL_OUTPUT` parameter; verify with the golden tests in `tests/test_clara_status.py` updated to the new text (the test that set a custom `CALL_OUTPUT` becomes the removed-key case).

## 3. CLI

- [ ] 3.1 In `clara`, replace the `SwitchAudioSource` block of `cmd_start` with `clara-audio start "$CAPTURE_DEVICE"`: on `switched <uid>` write the UID to `prev_output`; on `unchanged <why>` print why; on failure warn on stderr with the helper's message and notify, and record anyway; verify with `bash -n clara` and an e2e start/stop with a temp config (see 5.4).
- [ ] 3.2 Make `restore_output` call `clara-audio stop "$(cat prev_output)"` and run it on every path that restores today (stop, failed start, orphan recovery in `cmd_start`); verify by forcing a failed start (temp config with `MIC_DEVICE = "No Such Mic"`): output is unchanged afterwards and no "Clara Call Output" is left.
- [ ] 3.3 Change the silence notification in `watch_silence` to ask whether the call app's speaker is set to the system default; verify with `bash -n clara` and by reading the line.
- [ ] 3.4 In `cmd_doctor`, replace the `CALL_OUTPUT`/`SwitchAudioSource` checks with a ✓/✗ line for the helper and the `·` line from `clara-audio describe`; verify with doctor on a temp config: the `·` line names the current output, and with the helper renamed away it prints ✗ with "run ./install.sh" and exits 1.

## 4. Install and docs

- [ ] 4.1 In `install.sh`, check for `swiftc` first (message and exit 1 per the installation spec), drop `switchaudio-osx`, and build `clara-audio` into the app folder; verify with `bash -n install.sh` and by reading the order of steps.
- [ ] 4.2 Update README (§2 One-time audio setup reduced to BlackHole plus "set the call app's speaker to the system default", Install, Use, Config without `CALL_OUTPUT`), ARCHITECTURE (§2 components and runtime dependencies, §4.1 audio routing, §4.3 `prev_output` as a UID, §4.4 start/stop/doctor, §4.5 silence check, §6 key table), HOW-IT-WORKS (recording) and CLAUDE.md (copy command with the `swiftc` line, the audio-setup lesson, the test recipe without `SwitchAudioSource`); verify with `grep -rn "CALL_OUTPUT\|Calls Output\|SwitchAudioSource\|switchaudio" README.md ARCHITECTURE.md HOW-IT-WORKS.md CLAUDE.md clara clara-menu.sh install.sh clara_config.py clara_status.py` finding only intended mentions (the removed-key message, migration notes).

## 5. Integration

- [ ] 5.1 Run the unit tests with `~/.local/share/clara/venv/bin/python -m unittest discover tests`; all pass.
- [ ] 5.2 Run `bash -n` on `clara`, `clara-menu.sh` and `install.sh`; no output.
- [ ] 5.3 Run `openspec validate --all --strict`; valid.
- [ ] 5.4 Outside a call, delete the `CALL_OUTPUT` line from `~/.config/clara/config.toml` (ask the owner first: the apply guidance says not to touch `~/.config/clara`), copy `clara clara-menu.sh clara_config.py clara_status.py` to `~/.local/share/clara/` and build `clara-audio` there; then end-to-end with a temp `XDG_CONFIG_HOME` whose `clara/config.toml` sets a temp `CALLS_DIR` and `SUMMARY = "off"`:
  - with the output on the headset, `clara start --no-summary test` → prints "● Recording", the output is "Clara Call Output";
  - play a 10 s 1 kHz tone with `afplay` → heard on the headset;
  - `clara stop` → output back on the headset, no "Clara Call Output" in Audio MIDI Setup, a transcript appears in the temp `CALLS_DIR`;
  - `others.wav` (with `KEEP_AUDIO = true` in the temp config) is about as long as `me.wav` and the tone is 10 s with no cuts;
  - repeat with the output on a second device (Realtek USB or the laptop speakers) → heard there and recorded;
  - `clara doctor` → ✓ helper line and the `·` line naming the current output;
  - switch the system output back to the headset if anything left it elsewhere.
- [ ] 5.5 Manual checks:
  - Menu → Start → No summary… → title "menu test" → the output becomes "Clara Call Output"; Stop recording → back to the headset, device gone.
  - With the hand-made "Calls Output" selected as output, `clara start --no-summary test` → prints that the output already reaches "BlackHole 2ch"; `clara stop` → output still "Calls Output".
  - Start a recording, then `kill -9` the recorder (`cat <session>/record.pid`) → `clara status` says it ended unexpectedly; `clara stop` → output back on the headset, device gone.
  - On a Bluetooth headset during a real call app test call → you hear the other side, and `others.wav` has their audio without cuts.

## Workflow follow-up

- Verify the change with `openspec-verify-change`, then archive it with `openspec-archive-change`.
- Add a row for this change to `docs/initiatives/README.md` linking to its design.md, and note in `docs/initiatives/2026-11-20-public-release-path.md` that the manual Multi-Output step is gone.
