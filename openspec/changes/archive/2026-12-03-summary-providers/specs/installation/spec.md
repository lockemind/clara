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

## MODIFIED Requirements

### Requirement: Starter config is written once

`install.sh` SHALL write a commented `config.toml` that lists every key with its default, `SUMMARY` commented out and every other key set, only when the config folder has neither `config.toml` nor an old `config`. An existing `config.toml` SHALL never be overwritten. When only an old `config` exists, `install.sh` SHALL leave it unchanged, write no `config.toml`, and say that the settings must be moved to `config.toml` by hand.

Verified by: unit, `TemplateTest`; manual

#### Scenario: Existing config
- **WHEN** the user has customised `~/.config/clara/config.toml` and re-runs `install.sh`
- **THEN** the config is unchanged

#### Scenario: Fresh install
- **WHEN** `install.sh` runs with no config folder
- **THEN** `config.toml` is written, lists every key including `DIARIZATION_MODEL` and `SUMMARY_LOCAL_MODEL`, has no active `SUMMARY` line, and Clara reading it gets exactly the defaults with no summary chosen

#### Scenario: Upgrade from the bash config
- **WHEN** `install.sh` runs and the config folder holds only `config`
- **THEN** `config` is unchanged, no `config.toml` is written, and the installer prints that the settings must be written to `config.toml` (README, "Config") before Clara runs

