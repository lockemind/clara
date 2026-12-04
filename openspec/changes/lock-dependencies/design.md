# Design

## Context

See proposal.md, "Why". `install.sh`'s `install_packages` runs `pip install -r requirements.txt` and saves a copy for `--update` to compare. The venv was built with Homebrew's Python 3.12 on Apple Silicon; there is no other platform to lock for.

## Goals / Non-Goals

**Goals:**
- Every install gets the exact package set that was tested, checked by hash.
- Regenerating the lock is one command, and keeps versions that didn't need to move.

**Non-Goals:**
- Building the venv with `uv` at install time, and `clara setup` building it (the next phase-3 change).
- Upgrading any package.

## Decisions

### 1. Seed the lock from the working venv

`scripts/lock.sh` runs `uv pip compile requirements.txt --python-version 3.12 --python-platform aarch64-apple-darwin --generate-hashes -o requirements.lock`. `uv` keeps the versions already in an existing output file when they still satisfy `requirements.txt`, so the first run seeds `requirements.lock` with the working venv's `pip freeze`, then compiles over it: the result is today's versions plus hashes, and the resolver only fills in what the freeze can't express.

- *Alternative: `pip freeze` alone.* Exact versions but no hashes, and nothing regenerates it from `requirements.txt`. Rejected.
- *Alternative: compile fresh.* Newest compatible versions, never run on a real call. Rejected (owner decision 1).

### 2. Install with `--require-hashes` and `--no-deps`

`pip install --require-hashes --no-deps -r requirements.lock`: every package is in the lock, so pip resolves nothing and fetches exactly those files. `pip check` afterwards confirms the set is consistent.

### 3. `--update` compares the lock

`install_packages` saves `requirements.lock` to the app folder, and `--update` compares it with `cmp`. The saved `requirements.txt` from `add-version` is no longer read or written.

### 4. `uv` only for developers

Installs keep using the venv's pip, so users need nothing new. `scripts/lock.sh` stops with `Install uv first: brew install uv` when it is missing.

## Risks / Trade-offs

- [A package publishes only an sdist, or a wheel the lock didn't hash] → the install fails loudly and the lock is regenerated. Checked by building a fresh venv from the lock (tasks).
- [`--no-deps` hides a missing dependency] → `pip check` in the install and in the tasks catches it.
- [Locking for one platform] → Clara supports only Apple Silicon (installation spec).

## Migration Plan

- Existing venv: the next `./install.sh --update` finds no saved lock, so it installs `requirements.lock`; the versions already match, so pip changes nothing.
- Transcripts in the calls folder and pending sessions in its `.raw` folder: untouched; nothing about recording, processing or output changes.
- Rollback: the previous `install.sh` installs `requirements.txt` again; the venv keeps working either way.

## Findings & wrong turns

_Filled in during apply._
