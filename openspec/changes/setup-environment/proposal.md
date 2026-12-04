# Proposal

## Why

Phase 3 of `docs/initiatives/2026-11-20-public-release-path.md` installs Clara with Homebrew. Homebrew puts the code in its own read-only, versioned folder and can't build a 1.7 GB venv or download models during `brew install`. Today the code and its venv share `~/.local/share/clara` (`clara` and the menu run `$APP_DIR/venv/bin/python`), and only `install.sh` knows how to build the venv, write the starter config, download the models and link the menu. Those steps need to run after the code is in place, from Clara itself.

## What Changes

- **The code finds itself; the environment stays in one place.** `clara` and the menu run the code in the folder their own files are in, wherever that is, and always use the venv in `~/.local/share/clara/venv`. With `install.sh` the two are the same folder, as today.
- **`clara setup` prepares the environment first**, then asks about summaries as before:
  1. creates the venv with Python 3.12 if it's missing, and installs `requirements.lock` into it when it differs from the one the venv was built from (hash-checked, then `pip check`);
  2. writes the starter `config.toml` if there is none (the old bash `config` is still left alone);
  3. downloads the models if the Whisper model isn't in the Hugging Face cache (a failure doesn't stop setup);
  4. links the menu plugin when SwiftBar is installed.

  Each step only runs when something is missing, so a second `clara setup` goes straight to the questions.
- **`clara setup --environment`** prepares the environment and asks nothing, and works without a terminal.
- **`install.sh` uses it.** The full install runs Homebrew, copies the app files, builds the audio helper, then `clara setup --environment`, then offers the summary choice as now. `--update` copies and builds, then `clara setup --environment`.
- **Messages point at `clara setup`** where they said "run ./install.sh" about the environment (a missing venv or transcriber).

### What leaves the Mac

Nothing new. Package and model downloads move from `install.sh` to `clara setup`, from the same places.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `installation`: the venv, starter config, models and menu plugin are prepared by `clara setup`, which `install.sh` runs; new requirements for `clara setup` preparing the environment and for the code finding itself; `--update` runs the environment step.

## Impact

- **Code:** `clara` (`APP_DIR` from its own path, the venv in `~/.local/share/clara`, `cmd_setup` with the environment steps and `--environment`, messages), `clara-menu.sh` (same paths), `install.sh` (delegates to `clara setup --environment`), `scripts/test-env.sh` (the venv no longer needs a link in the app folder).
- **Config keys:** none. `CLARA_DATA_DIR` (environment variable, for tests) moves the venv like `CLARA_APP_DIR` moves the code.
- **Docs:** README (Install: what `clara setup` does), ARCHITECTURE §2 (installed layout: code folder vs `~/.local/share/clara`), §4.4 (`clara setup`), HOW-IT-WORKS (no change), CLAUDE.md ("The repo is not what runs", the test recipe).

## Decisions for the owner

None: the choices were made with the packaging decisions (pip, `install.sh` kept for developers).
