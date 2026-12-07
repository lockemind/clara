# Tasks

## 1. The tap recorder in the audio helper

- [x] 1.1 Add `inputs` (input devices by name, default marked) and `check-input NAME…` (exit 1 naming each name that isn't exactly one input; `default` always opens) to `clara-audio.swift`; verify `clara-audio inputs` lists the same names as `record.py --list`, and `check-input "MacBook Pro"` exits 1 while `check-input "MacBook Pro Microphone"` exits 0
- [x] 1.2 Add `tap-available` (exit 0 on macOS 14.2+, via `#available`) and `record SESSION MIC` from the spike: one private aggregate on the mic's clock, a global tap excluding the helper's own process with drift correction, `me.wav`/`others.wav` mono 16-bit with the header sizes patched after each write, stop on SIGTERM/SIGINT, "input device not found: <name>" for an unknown mic; verify it builds with `swiftc -O` and `scripts/check.sh` still passes
- [ ] 1.3 Tone test of `clara-audio record` alone (after asking whether the owner is on a call): 10 s tone → `scripts/tone-check.py` gives 10.00 s, no cut, equal lengths; SIGKILL after ~10 s → both WAVs open with the right duration
- [x] 1.4 Update ARCHITECTURE §4.1 (capture: the tap recorder, its aggregate and clock, the fallback) and CLAUDE.md's layout line for `clara-audio`; verify the docs name `record`, `inputs`, `check-input`, `tap-available`

## 2. Config and the CLI

- [x] 2.1 Add `CAPTURE` (`tap`/`blackhole`, default `tap`) to `clara_config.py` with the "must be" message, not in the starter config; add tests in `tests/test_clara_config.py` for the default and the `"loopback"` error; verify the unit tests pass
- [x] 2.2 In `clara`: a `capture_mode` that turns `tap` into `blackhole` with the note when `clara-audio tap-available` fails; `cmd_start` runs `clara-audio record` and skips the output switch for the tap; `cmd_devices` and `doctor` use `inputs`/`check-input` for the tap and drop the capture-device line, adding the `·` tap line and a ✓/✗ for the helper; verify `bash -n clara` and a `clara doctor` run with a temp `XDG_CONFIG_HOME` for each `CAPTURE`
- [x] 2.3 Silence messages: `watch_silence` in `clara` and `no_call_audio` in `clara_status.py` follow `CAPTURE`; add the tap case to `tests/test_clara_status.py`; verify the unit tests pass
- [x] 2.4 Update README (how the call is recorded, BlackHole as the fallback, the config table with `CAPTURE`), ARCHITECTURE §6 keys and §4.4.2 warning text, HOW-IT-WORKS §1; verify nothing in them still says BlackHole is required on 14.2+

## 3. Install, formula and the app

- [x] 3.1 `install.sh` installs BlackHole only when `sw_vers -productVersion` is older than 14.2; verify with `bash -n install.sh` and by reading the branch with the version stubbed
- [x] 3.2 `Formula/clara.rb` caveats: `clara setup`, BlackHole only before 14.2; verify `brew style` via `scripts/check.sh`
- [x] 3.3 `menubar/Info.plist` gets `NSAudioCaptureUsageDescription`; verify `menubar/build.sh` into a temp folder and `plutil -p` shows the key

## 4. Integration

- [x] 4.1 Run the unit tests with `~/.local/share/clara/venv`, `bash -n` on `clara` and `install.sh`, `openspec validate --all --strict`, and `scripts/check.sh`
- [ ] 4.2 End-to-end with `scripts/test-env.sh` (temp `XDG_CONFIG_HOME`, temp `CALLS_DIR`, `SUMMARY = "off"`), after asking whether the owner is on a call: `clara start --no-summary test`, a 10 s tone, `clara stop` → the output never changed, no "Clara Call Output", `tone-check.py` passes, the session is transcribed; repeat with `CAPTURE = "blackhole"` → the old route works
- [x] 4.3 Stand-in for older macOS: force `tap-available` to fail (a stub helper in the test folder) → `clara start` prints the note and records through BlackHole
- [ ] 4.4 Update the installed copy with `./install.sh --update` (not during a recording) and check `clara doctor` shows the tap line

Owner checks
- A real call (Teams, or Meet in a browser) recorded through the tap from the menu app: the transcript has the other side.
- The first recording from Clara.app asks for system-audio permission once; after Allow, `others.wav` holds the call.
- After the next release's `brew upgrade` + `clara setup`, no system-audio prompt appears again.

## Workflow follow-up

- Archive with `openspec-archive-change`; add the row to `docs/initiatives/README.md` and note phase 5 in the release plan.
