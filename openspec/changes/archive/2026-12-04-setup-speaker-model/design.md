# Design

## Context

See proposal.md. `prepare_environment` in `clara` runs `transcribe.py --warmup`, which loads Whisper, the VAD and (with `DIARIZE` on) the speaker model, when the Whisper model's Hugging Face cache folder is missing. `clara doctor` already checks both models' cache folders.

## Goals / Non-Goals

**Goals:** a later `clara setup` fetches the speaker model once the user can download it; the hint says exactly what to run.

**Non-Goals:** logging in to Hugging Face for the user; a separate command for models.

## Decisions

- The warmup runs when either model is missing, using doctor's checks: the Whisper model's cache folder; with `DIARIZE` on, the speaker model as a local folder or a cache folder with `snapshots` (a folder without `snapshots` is a download that never finished). The `→` line names what's missing.
- The warmup still loads Whisper when only the speaker model is missing: it is already downloaded, so that costs seconds, and one warmup path stays simpler than two.
- The hint names `hf` by its path in the venv (`sys.executable`'s folder), because users don't have it on their `PATH`.

## Risks / Trade-offs

- [Until the terms are accepted, every `clara setup` retries and prints the hint] → a few seconds and a useful reminder; `DIARIZE = false` stops it.

## Findings & wrong turns

- With a temp config naming a speaker model that doesn't exist and `HF_HUB_OFFLINE=1` (no network request): `clara setup --environment` printed "→ Downloading the speaker model", the new hint with `~/.local/share/clara/venv/bin/hf auth login` and `clara setup`, and "(Transcription works without it…)", and exited 0. With the real model: no warmup.
- *Wrong turn in testing:* one run used a temp app folder as `CLARA_APP_DIR`, so `clara setup` relinked the owner's SwiftBar menu to it. The link was restored to the saved target within a minute and compared; the menu ran the same code meanwhile. CLAUDE.md already says to point `CLARA_APP_DIR` at the installed folder when testing `clara setup`; the run didn't follow it.
- Installed with `./install.sh --update` (`a7c13ab`); `clara doctor` "All good.".
