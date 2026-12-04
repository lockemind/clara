# Design

## Context

See proposal.md, "Why". Since `setup-environment`, `clara` and `clara-menu.sh` run the code beside their own file (following links) and the venv in `~/.local/share/clara`, and `clara setup` builds the venv, starter config, models and menu link. The repo is `lockemind/clara`; the formula lives in it (owner's decision), so users tap it with its URL.

## Goals / Non-Goals

**Goals:**
- `brew install clara` + `clara setup` gives a working Clara on Apple Silicon with Homebrew.
- Testable on this Mac without pushing anything and without disturbing the owner's install.

**Non-Goals:**
- Publishing: tagging, pushing, filling the release checksum (needs the owner's permission).
- The README rewrite for strangers (a later phase-3 item).
- A cask, or homebrew-core.

## Decisions

### 1. The formula

- `url` the release archive `https://github.com/lockemind/clara/archive/refs/tags/v#{version}.tar.gz` with its `sha256`; `head` the git repo's `main`.
- `depends_on "ffmpeg"`, `depends_on "python@3.12"`, `depends_on arch: :arm64`, `depends_on macos: :sonoma`.
- `install`: `libexec.install` the app files and `requirements.lock`; `swiftc -O clara-audio.swift -o libexec/clara-audio`; write `libexec/installed-version`; `bin/clara` is `write_env_script libexec/"clara", CLARA_APP_DIR: opt_libexec` (see Findings: a plain link resolved to the versioned Cellar folder).
- `caveats`: BlackHole with `brew install --cask blackhole-2ch` (log out and in after), then `clara setup`; the menu bar needs SwiftBar.
- `test`: `clara --version` prints the formula's version.

The version line says `Homebrew` where `install.sh` names a commit: an archive has no git history, and the formula's version is the release.

- *Alternative: build the venv in `post_install`.* Homebrew sandboxes it, may not allow network access, and the venv would be rebuilt on every upgrade. Rejected for `clara setup` (`setup-environment`).

### 2. Testing locally

A local tap, never pushed: `brew tap-new --no-git lockemind/clara`, the formula copied in with `url` pointing at `file://` an archive of the current commit (`git archive`) and its real checksum, `HOMEBREW_NO_AUTO_UPDATE=1 brew install --build-from-source lockemind/clara/clara`. The owner's `clara` stays first on the `PATH` (`~/.local/bin` precedes Homebrew's `bin`), so the test calls `/opt/homebrew/bin/clara` explicitly.

`clara setup` from Homebrew's copy runs with a temp `CLARA_DATA_DIR` and `XDG_CONFIG_HOME`. Its menu step relinks the SwiftBar plugin to Homebrew's `clara-menu.sh`, which also checks the relink path `setup-environment` didn't exercise; the link is put back to the installed script afterwards and compared with the saved target. Then `brew uninstall clara` and `brew untap lockemind/clara`.

### 3. Release steps

Documented in ARCHITECTURE, run only with the owner's permission: tag `vX.Y.Z` (with `VERSION` matching), push the tag, compute the archive's `sha256`, commit the formula's `url` and `sha256`, push. Homebrew reads the formula from the default branch, so the formula update can follow the tag.

## Risks / Trade-offs

- [The placeholder checksum makes `brew install` fail until the first release] → the release steps fill it; nothing points users at the tap before then.
- [`swiftc` needs the Command Line Tools] → Homebrew itself requires them.
- [Menu link moved during the test] → saved, restored and compared in the same task.

## Migration Plan

- The owner's `install.sh` install is unchanged and stays first on the `PATH`.
- Transcripts in the calls folder and pending sessions: untouched.
- Rollback: delete `Formula/`; nothing else depends on it.

## Findings & wrong turns

- **Local install:** from a local tap with a `file://` archive of HEAD, `brew install --build-from-source` built the audio helper and finished; the notes named BlackHole and `clara setup`; `/opt/homebrew/bin/clara --version` printed `clara 0.1.0 (Homebrew, installed 2026-12-04)`; `brew style` found no offenses, `brew test` passed, `brew audit --strict` reported nothing. The owner's `clara` stayed first on the `PATH` (Homebrew itself warned that its copy was shadowed).
- *Wrong turn:* the first formula linked `bin/clara` to `libexec/clara`. `clara` follows links, so its code folder became `Cellar/clara/0.1.0/libexec`, and `clara setup` linked the menu plugin there: `brew upgrade` deletes that folder, so the menu would break on every upgrade. `bin/clara` is now `write_env_script` setting `CLARA_APP_DIR` to `opt_libexec`; the relink then pointed at `/opt/homebrew/opt/clara/libexec/clara-menu.sh`.
- **Setup from Homebrew's copy** (temp `CLARA_DATA_DIR` and `XDG_CONFIG_HOME`): venv, lock, starter config, and the menu relinked to Homebrew's script, the relink path `setup-environment` hadn't exercised; `doctor` checked the helper and transcriber in Homebrew's folder and said "All good.". The owner's menu link was saved, restored and compared afterwards.
- **Side effects on the owner's Homebrew, and how to avoid them next time:**
  - Installing the formula upgraded its already-installed dependencies: `python@3.12` 3.12.15 → 3.12.16, `ffmpeg` to 9.1, and `openssl`. The owner's venv now runs 3.12.16 (a patch release); unit tests, `pip check`, `doctor` and a transcription of synthetic speech imported into a temp config all passed afterwards. `HOMEBREW_NO_INSTALL_UPGRADE=1` prevents this.
  - `HOMEBREW_NO_INSTALL_FROM_API=1` (set for the test) cloned the 1.5 GB `homebrew/core` tap, which the owner didn't have; it was untapped afterwards and `brew` still resolves formulae through the API. Don't set it.
  - `brew uninstall clara` autoremoved `python@3.14`, a dependency nothing installed still needs and that the owner hadn't requested; `brew install python@3.14` restores it if wanted.
  - ARCHITECTURE §2 records the safer recipe.
- After the test: `which clara` is `~/.local/bin/clara`, its version unchanged, doctor "All good.", the menu link the owner's.
