# Tasks

## 1. The lock

- [x] 1.1 Install `uv` with Homebrew (`brew install uv`); verify `uv --version`.
- [x] 1.2 Write `scripts/lock.sh` per design §1 and §4, and run it to create `requirements.lock`; verify every package in the working venv's `pip freeze` appears in the lock at the same version, and every entry has at least one `--hash`.
- [x] 1.3 Build a fresh venv in the scratchpad with Homebrew's Python 3.12 and `pip install --require-hashes --no-deps -r requirements.lock`; verify `pip check` is clean, `pip freeze` matches the working venv's, and the unit tests pass with it.

## 2. Install

- [x] 2.1 In `install.sh`, make `install_packages` install the lock per design §2 (then `pip check`) and save it, and make `--update` compare it (§3); verify with `bash -n install.sh`.
- [x] 2.2 Docs: README's dependency line, ARCHITECTURE §2 (runtime dependencies, installed layout), CLAUDE.md (adding a dependency: edit `requirements.txt`, run `scripts/lock.sh`, `./install.sh --update`); the release plan's lock follow-up marked done. Verify with `grep -n "requirements" CLAUDE.md ARCHITECTURE.md README.md install.sh` reading right.

## 3. Integration

- [x] 3.1 Run the unit tests with `~/.local/share/clara/venv/bin/python -m unittest discover tests`, `bash -n install.sh`, `openspec validate --all --strict`; all pass.
- [ ] 3.2 Not during a recording, run `./install.sh --update` on the real install: it installs the lock once (no saved lock yet), `pip check` is clean, `pip freeze` is unchanged from before, and a second `--update` says the packages are unchanged; `clara doctor` says "All good.".
- [ ] 3.3 End to end on a temp env from `scripts/test-env.sh` with `SWITCH_OUTPUT = false`: `clara start --no-summary lock`, 3 s, `clara stop` → a transcript appears in the temp `CALLS_DIR`.
