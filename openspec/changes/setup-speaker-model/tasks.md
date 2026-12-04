# Tasks

## 1. Setup

- [x] 1.1 In `clara`'s `prepare_environment`, run the warmup when the Whisper model's cache folder is missing, or when `DIARIZE` is `true` and `DIARIZATION_MODEL` is neither a local folder nor in the cache with `snapshots` (doctor's check); verify with `bash -n clara`.
- [x] 1.2 With the repo's `clara`, `CLARA_APP_DIR` at the installed folder, the real venv, and a temp `XDG_CONFIG_HOME` whose config sets `DIARIZATION_MODEL = "clara-test/not-a-model"`: `clara setup --environment` runs the warmup, prints the speaker-model hint and "(Transcription works without it…)", and exits 0. With the real model name: no warmup line.

## 2. Docs and integration

- [x] 2.1 ARCHITECTURE §4.4's `clara setup` row names both models; verify by reading.
- [ ] 2.2 Unit tests, `bash -n clara`, `openspec validate --all --strict`; then `./install.sh --update` (not during a recording) and `clara doctor` "All good.".
