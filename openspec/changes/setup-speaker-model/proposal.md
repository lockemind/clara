# Proposal

## Why

The speaker model (`DIARIZATION_MODEL`) is gated: it downloads only after the user accepts its terms on Hugging Face and logs in. Most people do that after installing. `clara setup` runs the warmup, which downloads both models, only when the Whisper model is missing, so a second `clara setup` after logging in skips it, and the README has to give a long `python …/transcribe.py --warmup` command whose path differs between `install.sh` and Homebrew. The README rewrite for strangers (phase 3 of `docs/initiatives/2026-11-20-public-release-path.md`) needs one simple step: "log in, then run `clara setup` again".

## What Changes

- `clara setup` runs the warmup when the Whisper model is missing, **or** when `DIARIZE` is on and the speaker model is missing (the same checks `clara doctor` makes).
- Until the user has accepted the terms, each `clara setup` tries once more and prints the warmup's existing hint (accept the terms, `hf auth login`, run it again), then carries on; it never fails setup.

### What leaves the Mac

Nothing new: the same model downloads from Hugging Face, now also on a later `clara setup`.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `installation`: "Models are downloaded at install" also covers the speaker model.

## Impact

- **Code:** `clara` (`prepare_environment`'s model check).
- **Config keys:** none.
- **Docs:** README ("Telling speakers apart": step 3 becomes `clara setup`; written with the README rewrite), ARCHITECTURE §4.4 (`clara setup`'s model step).

## Decisions for the owner

None.
