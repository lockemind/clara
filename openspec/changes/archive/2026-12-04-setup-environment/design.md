# Design

## Context

See proposal.md, "Why". `clara` sets `APP_DIR="${CLARA_APP_DIR:-$HOME/.local/share/clara}"` and `PY="$APP_DIR/venv/bin/python"`; `clara-menu.sh` does the same with `app`. `install.sh` holds every environment step (venv and lock, starter config, warmup, SwiftBar link), and `--update` repeats the package step. `clara setup` today is `exec "$PY" clara_setup.py`, the summary questions, so it needs the venv before it can run.

## Goals / Non-Goals

**Goals:**
- The code can live anywhere (Homebrew's `libexec`), with the venv and its lock record in `~/.local/share/clara`.
- One command prepares or repairs the environment, idempotently, without questions when asked.
- `install.sh` keeps working for developers, through the same steps.

**Non-Goals:**
- The Homebrew formula (the next change).
- Moving the config, voices or transcripts.

## Decisions

### 1. Two folders: code and data

- `APP_DIR` (code): `CLARA_APP_DIR`, else the folder of `clara`'s own file after following links (`realpath "$0"`, in macOS since 13; Clara needs 14). For `~/.local/bin/clara` → `~/.local/share/clara/clara`, that is `~/.local/share/clara`, as today.
- `DATA_DIR` (environment): `CLARA_DATA_DIR`, else `~/.local/share/clara`. The venv is `$DATA_DIR/venv`, and `PY` is its Python.
- The code folder holds `requirements.lock` (copied by `install.sh`, shipped by the formula) and `installed-version`; the data folder holds the venv. With `install.sh` they are the same folder.
- The menu resolves its own file the same way, so a plugin link to Homebrew's `clara-menu.sh` runs Homebrew's code.

### 2. Environment steps live in bash, in `clara`

They must run before the venv exists, so they can't be in `clara_setup.py`. `cmd_setup` runs `prepare_environment`, then, unless `--environment`, `exec "$PY" clara_setup.py` as now.

1. **Venv:** create it with Python 3.12 if missing: `CLARA_PYTHON`, else Homebrew's `python@3.12`, else `python3.12` on the `PATH`; none → "Python 3.12 not found: brew install python@3.12", exit 1.
2. **Packages:** when `$APP_DIR/requirements.lock` differs from `$DATA_DIR/venv/requirements.lock` (`cmp`), `pip install --require-hashes --no-deps -r` it, `pip check`, then copy it into the venv. Keeping the record inside the venv ties it to that venv: delete the venv and the record goes too.
3. **Config:** the starter `config.toml` per the existing rules (old bash `config` left alone and the remaining steps skipped, as `install.sh` did).
4. **Models:** warmup when the Whisper model's Hugging Face cache folder is missing (doctor's check); a failure prints the existing "Transcription works without it…" line.
5. **Menu:** when SwiftBar is installed, link `$APP_DIR/clara-menu.sh` as `clara.5s.sh` (`ln -sf`), as `install.sh` did.

Each step prints a `→` line only when it does something.

- *Alternative: keep the steps in `install.sh` and have the formula call it.* `install.sh` also runs Homebrew and copies files, which a formula must not. Rejected.

### 3. `install.sh` delegates

Full install: Homebrew → app files (now including `requirements.lock`) and helper and version → `"$APP_DIR/clara" setup --environment` → the summary offer as now → the PATH hint. `--update`: app files and helper and version → `clara setup --environment`. The old saved lock in the app folder (`$APP_DIR/requirements.lock` from `lock-dependencies`) is now the code's own copy, so the venv's record starts missing and the first `--update` reinstalls the lock once (no version changes).

### 4. Messages

`need_app` splits: no code (`clara_config.py` missing) → "Clara is not installed in <dir>"; no venv → "Clara isn't set up: run clara setup". Doctor's transcriber line says `clara setup` for a missing venv.

## Risks / Trade-offs

- [`realpath` resolves a test folder of symlinks to the repo] → tests set `CLARA_APP_DIR`, as `scripts/test-env.sh` already does.
- [A Homebrew install and an `install.sh` install on one Mac share the venv and the menu link] → the last `clara setup` wins the menu link; the venv is the same lock either way. Documented; tested by the next change.
- [`clara setup` to change the summary now checks the environment first] → each check is a file test or `cmp`; nothing runs when nothing is missing.

## Migration Plan

- Existing install: after `./install.sh --update`, the code and data folders are both `~/.local/share/clara`; the first run reinstalls the lock once into the same venv (no version changes) and records it in the venv.
- Transcripts in the calls folder and pending sessions: untouched.
- Rollback: the previous `clara`, `clara-menu.sh` and `install.sh` work with the same folder; the lock record inside the venv is ignored by them.

## Findings & wrong turns

- **Testing setup without touching the owner's environment:** the repo's `clara` with `CLARA_APP_DIR` at the installed folder (so the menu link it checks is the real one, already pointing there), a temp `CLARA_DATA_DIR` and a temp `XDG_CONFIG_HOME`. A fresh setup took 42 s: venv, lock (`pip check` clean, `pip freeze` identical to the working venv), starter config; models skipped (cached), menu link unchanged. A second run printed nothing and exited 0; `clara setup` without a terminal prepared nothing new, then printed the terminal message and exited 1.
- **Failures:** `CLARA_PYTHON=/nonexistent` → "Python 3.12 not found: brew install python@3.12", exit 1, no data folder created. No venv → `clara devices` says "Clara isn't set up: run clara setup", exit 1.
- **Real install:** the first `./install.sh --update` reinstalled the lock once into the existing venv (no recorded lock yet), `pip freeze` unchanged, and recorded it in `venv/requirements.lock`; the second ran no environment step. `clara --version` named the commit, doctor "All good.", menu link unchanged.
- The usage is printed from fixed script lines; the two-line `clara setup` entry meant widening the range again (`2,18p`).
- **Not exercised:** relinking the menu to a different code folder (the link already pointed at the installed script in every run). The Homebrew change exercises it, since its `clara setup` links Homebrew's `clara-menu.sh`.
- **Link resolution:** a link to the repo's `clara` in a temp folder, run without `CLARA_APP_DIR`, made `doctor` check the repo folder's code and the venv in `~/.local/share/clara`. Its helper and version lines still end in "run ./install.sh", which is wrong for a Homebrew install: the formula change words them for both.
