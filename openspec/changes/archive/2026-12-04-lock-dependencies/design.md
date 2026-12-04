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

- *Wrong turn:* the first `uv pip compile` failed as unsatisfiable: with `--python-platform aarch64-apple-darwin` alone, uv targets an older macOS than the oldest `mlx` wheel (macOS 14). `scripts/lock.sh` sets `MACOSX_DEPLOYMENT_TARGET=14.0`; the failed run left only the unhashed seed, which the checks caught (no entry had a hash).
- **The lock:** 122 packages, each at the version `pip freeze` showed in the working venv, every one with hashes (2,944 in all, covering each package's published files). A second `scripts/lock.sh` run after editing a comment in `requirements.txt` left the lock byte-for-byte unchanged.
- **Fresh venv from the lock** (scratchpad, Homebrew Python 3.12): 43 s with `--require-hashes --no-deps`, mostly from pip's cache; `pip check` clean; `pip freeze` identical to the working venv's; 311 unit tests pass with it.
- **Real install:** the first `--update` installed the lock (no saved lock yet), `pip check` clean, `pip freeze` unchanged; the second said "Python packages unchanged". The old saved `requirements.txt` is removed from the app folder.
- **End to end:** the 3 s test recording ran 8 minutes because the Mac went into idle sleep a few seconds after `clara start` (power log: sleep 11:47:02, wake 11:55:27, `clara stop` 11:55:28); the transcript was then written in under a second. Not caused by this change. It shows the recorder holds no sleep assertion of its own (transcription runs under `caffeinate`); call apps normally keep the Mac awake during a call. Follow-up: consider `caffeinate -i` around the recorder.
