# Proposal

## Why

Phase 3 of `docs/initiatives/2026-11-20-public-release-path.md` installs Clara with Homebrew, the way its audience (developers with Homebrew) installs tools. `setup-environment` made that possible: the code can live in Homebrew's folder and `clara setup` builds everything else. What's missing is the formula itself.

## What Changes

- **`Formula/clara.rb`** in this repo, so the repo is also the tap. Users run:
  ```
  brew tap lockemind/clara https://github.com/lockemind/clara
  brew install clara
  clara setup
  ```
- **What `brew install clara` does:** installs the app's files into Homebrew's folder for Clara, builds the audio helper there with `swiftc`, records the version as `clara 0.1.0 (Homebrew, installed <date>)`, and links `clara` into Homebrew's `bin`. It depends on `ffmpeg` and `python@3.12`, and needs Apple Silicon and macOS 14 or later.
- **BlackHole** is a cask, which a formula can't depend on; the formula's notes after install say to run `brew install --cask blackhole-2ch`, then `clara setup`.
- **`brew upgrade clara`** replaces the code; the next `clara setup` (or any command needing it) finds the venv in `~/.local/share/clara` and reinstalls packages only if the lock changed.
- **`brew test clara`** checks that `clara --version` runs.
- **Releases:** the formula points at the tagged release's archive and its checksum. Until the first release is tagged and pushed (with the owner's permission), the URL names `v0.1.0` and the checksum is a placeholder; the local test uses an archive of the current commit.

### What leaves the Mac

Nothing new. `brew install` downloads the release archive from GitHub; `clara setup` downloads packages and models as before.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `installation`: new requirement for installing with Homebrew.

## Impact

- **Code:** `Formula/clara.rb` (new). No change to Clara's own files.
- **Config keys:** none.
- **Docs:** ARCHITECTURE §2 (Homebrew install: where the code goes, the release steps for the formula), CLAUDE.md (layout: `Formula/`), the release plan. README's Install section is rewritten for strangers in a later phase-3 item; until a release exists, it keeps `install.sh`.

## Decisions for the owner

None: the tap layout and the local test were decided with the packaging decisions.
