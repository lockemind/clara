# Proposal

## Why

Nothing says which code is installed. The installed copy in `~/.local/share/clara/` drifts from the repo whenever a changed file isn't copied, and the copy command in CLAUDE.md lists eight files and a `swiftc` line by hand, so a forgotten one is easy and invisible. Once Clara is published (phase 3 of `docs/initiatives/2026-11-20-public-release-path.md`), a bug report also needs a version to say what the reporter runs.

## What Changes

- **A version number in the repo.** A `VERSION` file holds the release number, starting at `0.1.0`. Phase 3's Homebrew formula will read the same file.
- **`clara --version`** (and `clara version`) prints what is installed: `clara 0.1.0 (a1b2c3d, installed 2026-12-04)`. The commit is the repo's at install time; ` + uncommitted changes` is added when the repo had any, and `not from a git checkout` replaces the commit when there is none. It reads no config, like the usage, so it works with a broken one. An install from before this change says the version is unknown and to run `./install.sh`.
- **`install.sh` writes that line** into the app folder each time it installs.
- **`./install.sh --update`** copies the app files, builds the audio helper and writes the version, and reinstalls Python packages only when `requirements.txt` changed since the last install. It skips Homebrew, the models, SwiftBar and the summary question, so it takes seconds. It needs an existing install. CLAUDE.md's hand-written copy command becomes this one command.
- **`clara doctor`** prints the installed version as a `·` line.
- **`clara status --json`** gains a `version` field (the same line, or `null` when unknown), so a menu can show it. Adding a field keeps `"schema": 1`.

### What leaves the Mac

Nothing. The version is read from local files and the local git repo.

## Capabilities

### New Capabilities

None. Recording the version is part of installing, which `installation` owns.

### Modified Capabilities

- `installation`: new requirements for the recorded version and `clara --version`, and for `./install.sh --update`.
- `recording`: "Status as JSON" lists the new `version` field.
- `audio-setup`: new requirement that `doctor` names the installed version.

## Impact

- **Code:** `VERSION` (new); `install.sh` (write the version line; `--update`); `clara` (`--version`/`version` before the config is read; doctor's `·` line); `clara_status.py` (the `version` field); tests in `tests/test_clara_status.py`.
- **Config keys:** none.
- **Docs:** README (Install: updating; Use: `clara --version`), ARCHITECTURE §2 (installed layout: `VERSION`, `requirements.txt` copy), §4.4 (`clara --version`, `doctor`), §4.4.2 (the `version` field), HOW-IT-WORKS (no change: it doesn't cover installing), CLAUDE.md ("The repo is not what runs": the copy command becomes `./install.sh --update`; the test recipe's file list).
- **Release plan:** ticks phase 3's "A version in the CLI".

## Decisions for the owner

1. First version number `0.1.0`? (default: yes)
2. Add `version` to `clara status --json` for the future menu app? (default: yes)
3. `--update` reinstalls Python packages when `requirements.txt` changed? (default: yes)
