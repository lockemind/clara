# Spec Delta

## ADDED Requirements

### Requirement: Doctor checks the summary providers

`clara doctor` SHALL check each slot's provider: for `claude-cli`, that `claude` is installed and logged in for the configured account; for `anthropic`, that a key is present; for `openai-compatible`, that a base URL is set and, on this Mac only, that it answers; for `mlx`, that the model is downloaded. It SHALL fail only for the slot `SUMMARY` uses, and mention the other.

Verified by: manual

#### Scenario: Anthropic API without a key
- **WHEN** `SUMMARY = "cloud"`, `SUMMARY_CLOUD_PROVIDER = "anthropic"`, and no key is in the environment or the Keychain
- **THEN** doctor prints a ✗ line naming `CLARA_ANTHROPIC_API_KEY` and `clara setup`, and exits 1

#### Scenario: Local server down while cloud is used
- **WHEN** `SUMMARY = "cloud"` and the local slot's `http://localhost:11434/v1` does not answer
- **THEN** doctor prints a `·` line about it and does not fail for it

#### Scenario: Summaries not chosen
- **WHEN** `config.toml` does not set `SUMMARY`
- **THEN** doctor prints `· summaries are off until you choose: run clara setup` and does not fail for it

### Requirement: Doctor sends nothing off the Mac

`clara doctor` SHALL NOT contact the Anthropic API or a non-loopback endpoint, and SHALL NOT send any transcript anywhere. A key's presence SHALL be checked without reading or printing the key.

Verified by: unit

#### Scenario: Remote OpenAI-compatible endpoint
- **WHEN** the cloud slot is `openai-compatible` at `https://llm.example.com/v1`
- **THEN** doctor checks only that the base URL and key are set, and makes no request to `llm.example.com`

## REMOVED Requirements

### Requirement: Doctor checks the summary account
**Reason**: Replaced by "Doctor checks the summary providers", which covers the `claude` account as one of four providers.
**Migration**: Same check for `SUMMARY_CLOUD_PROVIDER = "claude-cli"`, the default.
