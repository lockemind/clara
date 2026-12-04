# Tasks

## 1. Two folders

- [ ] 1.1 In `clara`, set `APP_DIR` from `CLARA_APP_DIR` or the resolved folder of `clara` itself, and `DATA_DIR`/`PY` from `CLARA_DATA_DIR` or `~/.local/share/clara` (design §1); split `need_app` and update doctor's transcriber message (§4). Verify with `bash -n clara`, and with the installed copy (`~/.local/bin/clara --version`, `clara doctor` "All good.") after task 3.2's update.
- [x] 1.2 Same paths in `clara-menu.sh`; verify with `bash -n clara-menu.sh` and by running the plugin script once with a temp config (`XDG_CONFIG_HOME=<temp> bash clara-menu.sh` prints the menu's first line).

## 2. clara setup prepares the environment

- [x] 2.1 Add `prepare_environment` and `--environment` to `cmd_setup` per design §2; verify with `bash -n clara`, then with the installed code but a temp `CLARA_DATA_DIR` and temp `XDG_CONFIG_HOME` (so the real venv, config and menu link aren't touched): `clara setup --environment` creates the venv, installs the lock, `pip check` clean, writes the starter config, skips the models (already cached) and relinks the menu to the same installed script; a second run prints nothing to do and exits 0; `clara setup` without a terminal prepares nothing new, then prints the terminal message and exits 1.
- [x] 2.2 `CLARA_PYTHON=/nonexistent clara setup --environment` with a temp `CLARA_DATA_DIR` that has no venv → "Python 3.12 not found: brew install python@3.12", exit 1, nothing created.
- [x] 2.3 With a temp `CLARA_DATA_DIR` holding no venv, `clara devices` → "Clara isn't set up: run clara setup", exit 1.

## 3. install.sh delegates

- [x] 3.1 In `install.sh`, copy `requirements.lock` with the app files, drop `install_packages`, the config, warmup and SwiftBar steps, and run `clara setup --environment` per design §3; verify with `bash -n install.sh` and by reading the full install's order: Homebrew, app files, helper, version, environment, summary offer, PATH hint.
- [ ] 3.2 Not during a recording, run `./install.sh --update` on the real install: it reinstalls the lock once into the venv and records it there, `pip freeze` unchanged; a second `--update` does nothing in the environment step; `clara --version` names the current commit; `clara doctor` says "All good.".

## 4. Docs and integration

- [ ] 4.1 Docs: README (Install: `clara setup` prepares the environment), ARCHITECTURE §2 (installed layout: code folder vs `~/.local/share/clara`) and §4.4 (`clara setup`, `--environment`), CLAUDE.md ("The repo is not what runs", the test recipe); `scripts/test-env.sh` drops the `venv` link and sets `CLARA_DATA_DIR` only if asked. Verify with `grep -n "venv" CLAUDE.md README.md` reading right.
- [ ] 4.2 Run the unit tests with `~/.local/share/clara/venv/bin/python -m unittest discover tests`, `bash -n` on `clara`, `clara-menu.sh`, `install.sh`, `scripts/test-env.sh`, and `openspec validate --all --strict`; all pass.
- [ ] 4.3 End to end on a temp env from `scripts/test-env.sh` with `SWITCH_OUTPUT = false`: `clara start --no-summary setup`, 3 s, `clara stop` → a transcript appears in the temp `CALLS_DIR`.
