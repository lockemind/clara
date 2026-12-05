# Spec Delta

## MODIFIED Requirements

### Requirement: Settings in the status JSON

`config` SHALL hold `calls_dir` (the configured `CALLS_DIR` as an absolute path), `summary` (the configured `SUMMARY`) and `cloud_label` (the cloud slot's name as menus show it: "Claude", "Claude API" or the base URL's host), so a menu needs no other way to read the config.

Verified by: unit

#### Scenario: Custom calls folder
- **WHEN** `config.toml` sets `CALLS_DIR = "~/Work/Calls"` and `SUMMARY = "local"`
- **THEN** `config` is `{"calls_dir": "<home>/Work/Calls", "summary": "local", "cloud_label": "Claude"}`

#### Scenario: Cloud label for an endpoint
- **WHEN** `SUMMARY_CLOUD_PROVIDER = "openai-compatible"` with `SUMMARY_CLOUD_BASE_URL = "https://llm.example.com/v1"`
- **THEN** `config.cloud_label` is `"llm.example.com"`
