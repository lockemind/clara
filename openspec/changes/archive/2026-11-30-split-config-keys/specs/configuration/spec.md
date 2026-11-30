# Spec Delta

## MODIFIED Requirements

### Requirement: Transcription keys and defaults

The system SHALL accept these transcription keys with these defaults: `MODEL` (`mlx-community/whisper-large-v3-mlx`), `LANGS` (`en,pt`), `PROMPT` (empty), `KEEP_AUDIO` (`false`), `DIARIZE` (`true`), `DIARIZATION_MODEL` (`pyannote/speaker-diarization-community-1`).

Verified by: unit, `ConfigFileTest.test_defaults_without_a_file`

#### Scenario: Faster model
- **WHEN** the config sets `MODEL = "mlx-community/whisper-large-v3-turbo"`
- **THEN** transcription uses that model

#### Scenario: Another speaker model
- **WHEN** the config sets `DIARIZATION_MODEL` to another pyannote pipeline
- **THEN** diarization loads that pipeline, and `clara doctor` checks that it is downloaded

## ADDED Requirements

### Requirement: Summary keys and defaults

The system SHALL accept these summary keys with these defaults: `SUMMARY` (`cloud`), `SUMMARY_MODEL` (`claude-opus-5-5`), `SUMMARY_CLAUDE_CONFIG_DIR` (empty), `LOCAL_SUMMARY_MODEL` (`mlx-community/Qwen3-30B-A3B-Instruct-2507-4bit`).

Verified by: unit, `ConfigFileTest.test_defaults_without_a_file`

#### Scenario: No summary keys set
- **WHEN** `config.toml` sets none of the summary keys
- **THEN** `SUMMARY` is `cloud`, cloud summaries use `claude-opus-5-5` through the `claude` CLI's default account, and private summaries use the Qwen3 MLX model
