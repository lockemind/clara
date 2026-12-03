# Spec Delta

## ADDED Requirements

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

### Requirement: Summary keys and defaults

The system SHALL accept these summary keys with these defaults: `SUMMARY` (`off`), `SUMMARY_CLOUD_PROVIDER` (`claude-cli`), `SUMMARY_CLOUD_MODEL` (`claude-opus-5-5`), `SUMMARY_CLOUD_BASE_URL` (empty), `SUMMARY_CLAUDE_CONFIG_DIR` (empty), `SUMMARY_LOCAL_PROVIDER` (`mlx`), `SUMMARY_LOCAL_MODEL` (`mlx-community/Qwen3-30B-A3B-Instruct-2507-4bit`), `SUMMARY_LOCAL_BASE_URL` (empty).

Verified by: unit, `ConfigFileTest.test_defaults_without_a_file`

#### Scenario: No summary keys set
- **WHEN** `config.toml` sets none of the summary keys
- **THEN** `SUMMARY` is `off`, the cloud slot is `claude-cli` with `claude-opus-5-5`, and the local slot is `mlx`

### Requirement: A leading ~ in paths is the home folder

In `CALLS_DIR`, `VOICES_FILE`, `SUMMARY_CLAUDE_CONFIG_DIR`, and in `MODEL`, `DIARIZATION_MODEL` and `SUMMARY_LOCAL_MODEL` (which may name a local model folder), a value that is `~` or starts with `~/` SHALL have that `~` replaced by the user's home folder. Nothing else in any value SHALL be expanded: no `$VARIABLE`, and no `~` elsewhere in the value.

Verified by: unit, `ConfigFileTest.test_only_a_leading_tilde_is_expanded`

#### Scenario: Tilde
- **WHEN** the config sets `CALLS_DIR = "~/Work calls"`
- **THEN** transcripts go to `<home>/Work calls`

#### Scenario: Shell variable
- **WHEN** the config sets `SUMMARY_CLAUDE_CONFIG_DIR = "$HOME/.claude-work"`
- **THEN** the value is used as written, with a literal `$HOME` in the folder name
