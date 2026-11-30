# Spec Delta

## ADDED Requirements

### Requirement: The installer offers the summary choice

After installing, when stdin is a terminal and `config.toml` does not set `SUMMARY`, `install.sh` SHALL run `clara setup`. A refused or cancelled setup SHALL NOT fail the install. The starter `config.toml` SHALL list `SUMMARY` commented out, so a fresh install has made no summary choice.

Verified by: manual

#### Scenario: Fresh install in a terminal
- **WHEN** `install.sh` runs in a terminal with no config folder
- **THEN** it writes `config.toml` without an active `SUMMARY` line, then starts `clara setup`

#### Scenario: Re-install after choosing
- **WHEN** `config.toml` already sets `SUMMARY` and `install.sh` runs again
- **THEN** `clara setup` is not started

#### Scenario: Setup refused
- **WHEN** the user answers Enter to the cloud consent question during install
- **THEN** the install finishes with exit 0, and `SUMMARY` stays unset
