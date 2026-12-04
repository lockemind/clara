# Tasks

## 1. Version and install

- [x] 1.1 Add `VERSION` (`0.1.0`). In `install.sh`, move the copying, the helper build and a new version-line step into one function used by the full install; the version line goes to `$APP_DIR/installed-version` per design §1; the full install saves `requirements.txt` to the app folder after `pip install`. Verify with `bash -n install.sh` and by reading that the full install still runs every step it ran before, in the same order.
- [x] 1.2 Add `--update` per design §4; verify with `HOME=<temp> ./install.sh --update` (no install there) → `Clara is not installed yet: run ./install.sh first`, exit 1, nothing created under `<temp>`.

## 2. Reporting the version

- [x] 2.1 In `clara`, answer `--version` and `version` before the config is read (design §2), and add them to the usage; verify with `bash -n clara`, and in a temp app folder: no `installed-version` → the unknown message and exit 1; a written one → printed, exit 0; with an invalid `config.toml` → still printed.
- [x] 2.2 In `cmd_doctor`, add the `·` version line per design §5; verify on a temp env that it prints the line and still says "All good." without the file.
- [x] 2.3 In `clara_status.py`, add `version` per design §3; verify with `tests/test_clara_status.py`: `null` without the file, the line with it, the field list in `StatusJsonTest.test_one_object_for_every_state`, text output unchanged.

## 3. Docs

- [x] 3.1 README (Install: `./install.sh --update` to update; Use: `clara --version`), ARCHITECTURE §2 (installed layout: `installed-version`, `requirements.txt`), §4.4 (`clara --version`, `doctor`'s line), §4.4.2 (the `version` field), CLAUDE.md (the copy command becomes `./install.sh --update`; mention the version in "The repo is not what runs"); the release plan's phase 3 item "A version in the CLI" marked done. Verify with `grep -n "cp clara clara-menu.sh" CLAUDE.md README.md` finding nothing.

## 4. Integration

- [x] 4.1 Run the unit tests with `~/.local/share/clara/venv/bin/python -m unittest discover tests`, `bash -n` on `clara` and `install.sh`, and `openspec validate --all --strict`; all pass.
- [ ] 4.2 Not during a recording (`clara status` says "Not recording."), run `./install.sh --update` on the real install: it skips Homebrew, models and setup, every app file matches the repo (`cmp`), pip runs the first time (no saved `requirements.txt` yet) and not on a second `--update`; `clara --version` prints `clara 0.1.0 (<HEAD>, installed <today>)` matching `git rev-parse --short HEAD`; `clara status --json` has the same `version`; `clara doctor` prints the `·` line and "All good.".
- [ ] 4.3 End to end on a temp env from `scripts/test-env.sh` with `SWITCH_OUTPUT = false` (no sound, no output switching): `clara start --no-summary version`, 3 s, `clara stop` → a transcript appears in the temp `CALLS_DIR`, so the install change broke nothing in recording.
