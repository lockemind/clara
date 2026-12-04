# Tasks

## 1. Reproduce

- [x] 1.1 Scripted check on a temp env (`scripts/test-env.sh`, `MIC_DEVICE = "MacBook Pro"`, no recording): expect `clara doctor` to print `✗ mic 'MacBook Pro' not found — see: clara devices` and exit 1, and `clara devices` to exit 0 with no `Error opening input` line. Run it on today's code and confirm it FAILS (doctor prints ✓; devices exits 251).

## 2. Fix

- [x] 2.1 Add `record.py --list` (input names PortAudio sees, one per line, the default marked with ` (default)`) and `record.py --check NAME…` (exit 0 when each is `default` or an exact input name; else print `not found: <name>` per missing one, exit 1), both from the device list `find_input` uses; verify with a new `tests/test_record.py` `DeviceListTest` on a stubbed device list: exact match, partial name rejected, an output-only device rejected, `default` accepted, list order and default mark.
- [x] 2.2 In `clara`, make `cmd_devices` print a heading ("Audio inputs, by the exact name to use for MIC_DEVICE or CAPTURE_DEVICE:") and `record.py --list` indented, exiting 0; make `cmd_doctor`'s capture and mic checks call `record.py --check` with the same ✓/✗ lines and hints; verify with `bash -n clara` and the 1.1 check passing.
- [x] 2.3 Docs: README (the `clara devices` line in Use), ARCHITECTURE §2 runtime dependencies (ffmpeg decodes; `sounddevice` lists and opens devices) and §4.4 (`clara devices`, `clara doctor`), CLAUDE.md's lesson ("fine for decoding", no longer "and for listing devices"); verify with `grep -n "avfoundation" README.md ARCHITECTURE.md CLAUDE.md clara` finding only the recording lesson.

## 3. Integration

- [x] 3.1 Run the unit tests with `~/.local/share/clara/venv/bin/python -m unittest discover tests`, `bash -n clara`, and `openspec validate --all --strict`; all pass.
- [x] 3.2 Copy `clara` and `record.py` to `~/.local/share/clara/` (not during a recording), then end to end on a temp env from `scripts/test-env.sh` with `SWITCH_OUTPUT = false` (no output switching, no sound played):
  - `clara devices` → heading, one name per line, the default marked, exit 0;
  - `MIC_DEVICE` set to a listed name → `clara doctor` prints ✓ for it; `clara start --no-summary devices`, 3 s, `clara stop` → `me.wav` exists with non-zero samples;
  - `MIC_DEVICE = "MacBook Pro"` → doctor prints the ✗ line and exits 1;
  - the installed `clara doctor` on the real config still prints "All good.".
