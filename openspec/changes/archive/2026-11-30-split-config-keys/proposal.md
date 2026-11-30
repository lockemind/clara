# Proposal

## Why

Archiving `toml-config` left the configuration spec's "Transcription keys and defaults" at 511 characters, over the 500 that `openspec validate --strict` allows, so the check CLAUDE.md requires before every commit fails on `main`. The length points at a real bundling: one requirement lists both the transcription keys and the summary keys. `summary-providers` would split them, but that is several changes away, and OpenSpec's guidance is to split a long requirement rather than trim its wording.

## What Changes

- "Transcription keys and defaults" keeps only the transcription keys: `MODEL`, `LANGS`, `PROMPT`, `KEEP_AUDIO`, `DIARIZE`, `DIARIZATION_MODEL`.
- A new requirement, "Summary keys and defaults", lists today's summary keys with today's defaults: `SUMMARY` (`cloud`), `SUMMARY_MODEL` (`claude-opus-5-5`), `SUMMARY_CLAUDE_CONFIG_DIR` (empty), `LOCAL_SUMMARY_MODEL` (`mlx-community/Qwen3-30B-A3B-Instruct-2507-4bit`).
- No key, default or behaviour changes. No code changes.

Nothing new leaves the Mac.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `configuration`: "Transcription keys and defaults" is split in two, with no change in meaning.

## Impact

- **Code:** none. `clara_config.py` already defines these keys and defaults; `ConfigFileTest.test_defaults_without_a_file` covers both requirements.
- **Config keys:** none new; no default changes.
- **Other changes:** `summary-providers` adds "Summary keys and defaults" today. After this change it must modify that requirement instead, with the same final text.
- **Docs:** none. README, ARCHITECTURE §6 and HOW-IT-WORKS describe the keys, not the requirement's boundaries.
