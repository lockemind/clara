# Design

## Context

See proposal.md, "Why". Today `install.sh` always runs the whole install: Homebrew packages, copying the app files, building `clara-audio`, the SwiftBar link, the venv and `pip install`, the starter config, the model download and the summary question. Developers skip it and copy files by hand (CLAUDE.md, "The repo is not what runs"). `clara` reads no file of its own besides the config; `clara_status.py` runs from the app folder, and the menu calls it every 5 s.

## Goals / Non-Goals

**Goals:**
- One line that says which release and which commit is installed, readable with a broken config and from the status JSON.
- One fast command that brings the installed copy in line with the repo, so the version line stays true.

**Non-Goals:**
- Comparing the installed copy with the repo (`doctor` doesn't know where the repo is).
- A release process, tags or a changelog (phase 3).
- Updating Homebrew packages or models from `--update`.

## Decisions

### 1. `VERSION` in the repo, `installed-version` in the app folder

The repo's `VERSION` holds only the release number (`0.1.0`), the file phase 3's formula will read. `install.sh` writes the full line to `~/.local/share/clara/installed-version`: `clara 0.1.0 (a1b2c3d, installed 2026-12-04)`. Different names because the two hold different things, and because a test app folder made of symlinks to the repo (`scripts/test-env.sh`) must not show the repo's bare number as an install.

- The commit is `git -C <repo> rev-parse --short HEAD`; ` + uncommitted changes` is added when `git status --porcelain` prints anything; `not from a git checkout` when git fails (a downloaded archive, or later the formula's build folder).
- *Alternative: compute the version at run time from git.* The installed copy isn't a checkout, and the repo may have moved on since the install. Rejected: the point is what was installed.

### 2. `clara --version` is answered before the config is read

`--version` and `version` join the usage in the commands that don't call `load_config`, so they work with a broken or missing config. They print the file, or `clara: version unknown (installed before versions) — run ./install.sh` and exit 1.

### 3. Status JSON reads the file beside `clara_status.py`

`clara_status.py` reads `installed-version` from its own folder by `os.path.abspath(__file__)`, not `resolve()`, so in a test app folder of symlinks it looks in that folder, not the repo. A missing file gives `"version": null`. It is one small read per call; the menu's 5 s poll doesn't notice. The text output doesn't change.

### 4. `install.sh --update` shares the app-files step with the full install

The copying, the helper build and the version line move into one function that both paths call, so the two can't drift. `--update`:
1. checks for macOS on Apple Silicon and `swiftc`, as now;
2. needs `~/.local/share/clara/venv` and `clara` there, else prints `Clara is not installed yet: run ./install.sh first` and exits 1 before copying anything;
3. runs the app-files step;
4. runs `pip install -r requirements.txt` only when it differs from the copy saved in the app folder at the last install (`cmp`), then saves it.

The full install always runs pip and saves the copy too, so the next `--update` has something to compare.

- *Alternative: a separate `scripts/deploy.sh`.* Two scripts copying the same file list would drift. Rejected.

### 5. Doctor's line is informational

`· clara 0.1.0 (…)` or `· version unknown … — run ./install.sh`, between the transcriber and model checks. It never sets `bad`: an old install still works.

## Risks / Trade-offs

- [A hand copy (`cp record.py …`) after an install leaves the version line stale] → CLAUDE.md replaces the copy command with `./install.sh --update`; the line says when it was installed, which bounds the doubt.
- [`git status --porcelain` counts untracked files as changes] → acceptable: an untracked file in the repo is worth knowing about when reading a bug report.
- [`--update` skips a new Homebrew dependency] → a change that adds one says so in its proposal, and the full `./install.sh` remains the way to get it.

## Migration Plan

- Existing install: `clara --version` says unknown and `status --json` has `"version": null` until the next `./install.sh` or `./install.sh --update`. Nothing else changes.
- Transcripts in `~/Calls` and pending sessions in `~/Calls/.raw`: untouched; nothing about recording, processing or output changes.
- Rollback: copy the previous `clara`, `clara_status.py` and `install.sh` back; the leftover `installed-version` and `requirements.txt` copy in the app folder are ignored by the old code.

## Findings & wrong turns

- **Commit before `--update`.** With edits not yet committed, the recorded line honestly says `+ uncommitted changes`; the change's code was committed first (`80332cc`) so the real install names a clean commit. The archive commit that follows only touches docs and specs, so the installed version still names the code that runs.
- **`--update` on the real install:** 4 s the first time, including `pip install` (no saved `requirements.txt` yet), and "Python packages unchanged" the second time. Every app file and `requirements.txt` matched the repo by `cmp`; `clara --version`, `status --json` and `doctor` all named `80332cc`, the HEAD at the time.
- **Without an install** (`HOME` pointed at an empty temp folder): the message and exit 1, nothing created. An unknown option prints the usage and exits 2.
- *Wrong turn:* the first status test for the version wrote `installed-version` into the temp app folder but ran `clara_status.py` from the repo (as the other JSON tests do), so it read the repo's folder and got `null`. The test now runs the app folder's link, which is the case design §3 is about.
- The usage is printed from fixed script lines (`sed -n '2,17p'`); adding the `--version` line meant widening that range.
- `openspec/config.yaml`'s tasks rule and apply guidance told future changes to copy files by hand; they now say `./install.sh --update`.
