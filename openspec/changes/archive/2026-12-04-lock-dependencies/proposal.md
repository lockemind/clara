# Proposal

## Why

`requirements.txt` pins 6 top-level packages, but the venv holds 122. torch, torchaudio, numpy and the rest come in at whatever version the resolver picks on the day, so two installs a week apart can differ and a new torch release can break transcription with no change in the repo. Phase 3 of `docs/initiatives/2026-11-20-public-release-path.md` needs a full lock first: a Homebrew install has to reproduce exactly the set that was tested.

## What Changes

- **`requirements.lock`**, generated from `requirements.txt`, pins every package to an exact version, with the hashes of its published files. It starts from the versions in the owner's working venv today (122 packages, `pip check` clean), the set real calls run on, not the newest ones.
- **Installs use the lock.** `install.sh` and `./install.sh --update` install `requirements.lock` with `--require-hashes`, so pip refuses a package whose file differs from the one locked. `--update` reinstalls when the lock changed, instead of when `requirements.txt` changed.
- **`requirements.txt` stays the file people edit**: top-level packages and why each is there. `scripts/lock.sh` regenerates the lock from it with `uv`, keeping locked versions unless a top-level pin changed.
- **`uv` becomes a developer tool** (Homebrew), needed only to regenerate the lock, not to install Clara.

### What leaves the Mac

Nothing new: installs already download packages from PyPI. Generating the lock reads package metadata and hashes from PyPI; it sends no Clara data.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `installation`: "Isolated Python environment" installs the hash-checked lock; "Updating the installed copy" compares the lock.

## Impact

- **Code:** `requirements.lock` (new, generated), `scripts/lock.sh` (new), `install.sh` (`install_packages` and `--update`'s comparison).
- **Config keys:** none.
- **Dependencies:** `uv` for developers who change dependencies. Users installing Clara need nothing new.
- **Docs:** README (the dependency line in Install), ARCHITECTURE §2 (runtime dependencies: the lock; installed layout: `requirements.lock` copy), CLAUDE.md (adding a dependency becomes: edit `requirements.txt`, run `scripts/lock.sh`, then `./install.sh --update`).
- **Release plan:** ticks the "full lock file" follow-up before phase 3.

## Decisions for the owner

1. Lock today's installed versions (what your calls run on) rather than the newest compatible ones? (default: yes)
2. Check hashes, so pip refuses a changed package file? (default: yes)
3. Install `uv` with Homebrew as a developer tool, to generate the lock? (default: yes)
