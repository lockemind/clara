# Spec Delta

## ADDED Requirements

### Requirement: Summary keys and defaults

The system SHALL accept these summary keys with these defaults: `SUMMARY` (`off`), `SUMMARY_CLOUD_PROVIDER` (`claude-cli`), `SUMMARY_CLOUD_MODEL` (`claude-opus-5-5`), `SUMMARY_CLOUD_BASE_URL` (empty), `SUMMARY_CLAUDE_CONFIG_DIR` (empty), `SUMMARY_LOCAL_PROVIDER` (`mlx`), `SUMMARY_LOCAL_MODEL` (`mlx-community/Qwen3-30B-A3B-Instruct-2507-4bit`), `SUMMARY_LOCAL_BASE_URL` (empty).

Verified by: unit, `ConfigFileTest.test_defaults_without_a_file`

#### Scenario: No summary keys set
- **WHEN** `config.toml` sets none of the summary keys
- **THEN** `SUMMARY` is `off`, the cloud slot is `claude-cli` with `claude-opus-5-5`, and the local slot is `mlx`

### Requirement: Provider settings are checked

A provider value outside its slot's list, an `openai-compatible` slot with an empty base URL, or a base URL that is not an `http` or `https` URL SHALL be an invalid config.

Verified by: unit

#### Scenario: Missing base URL
- **WHEN** the config sets `SUMMARY_CLOUD_PROVIDER = "openai-compatible"` and no `SUMMARY_CLOUD_BASE_URL`
- **THEN** `clara status` prints `clara: <file>: SUMMARY_CLOUD_BASE_URL is required when SUMMARY_CLOUD_PROVIDER is openai-compatible` and exits 1

#### Scenario: MLX in the cloud slot
- **WHEN** the config sets `SUMMARY_CLOUD_PROVIDER = "mlx"`
- **THEN** `clara status` prints `clara: <file>: SUMMARY_CLOUD_PROVIDER must be one of claude-cli, anthropic, openai-compatible, not 'mlx'` and exits 1

### Requirement: Renamed summary keys are named

The old keys `SUMMARY_MODEL` and `LOCAL_SUMMARY_MODEL` SHALL be an invalid config whose message names the new key.

Verified by: unit

#### Scenario: Old cloud model key
- **WHEN** the config sets `SUMMARY_MODEL = "claude-opus-5-5"`
- **THEN** `clara status` prints `clara: <file>: SUMMARY_MODEL was renamed to SUMMARY_CLOUD_MODEL` and exits 1

### Requirement: API keys are not read from the config

A config key whose name ends in `_API_KEY` or `_TOKEN` SHALL be an invalid config whose message says where keys go, so a key is never kept in `config.toml`.

Verified by: unit

#### Scenario: Key pasted into the config
- **WHEN** the config sets `ANTHROPIC_API_KEY = "…"`
- **THEN** `clara status` prints `clara: <file>: API keys are not read from the config; run clara setup to store it in the Keychain, or set CLARA_ANTHROPIC_API_KEY` and exits 1, without printing the key

## MODIFIED Requirements

### Requirement: Transcription keys and defaults

The system SHALL accept these transcription keys with these defaults: `MODEL` (`mlx-community/whisper-large-v3-mlx`), `LANGS` (`en,pt`), `PROMPT` (empty), `KEEP_AUDIO` (`false`), `DIARIZE` (`true`), `DIARIZATION_MODEL` (`pyannote/speaker-diarization-community-1`). The summary keys are listed in "Summary keys and defaults".

Verified by: unit, `ConfigFileTest.test_defaults_without_a_file`

#### Scenario: Faster model
- **WHEN** the config sets `MODEL = "mlx-community/whisper-large-v3-turbo"`
- **THEN** transcription uses that model

#### Scenario: Another speaker model
- **WHEN** the config sets `DIARIZATION_MODEL` to another pyannote pipeline
- **THEN** diarization loads that pipeline, and `clara doctor` checks that it is downloaded
