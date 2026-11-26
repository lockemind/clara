# Spec Delta

## MODIFIED Requirements

### Requirement: Installed copy is what runs

`install.sh` SHALL install `ffmpeg`, `python@3.12`, `switchaudio-osx` and BlackHole 2ch, copy `clara`, `clara-menu.sh`, `record.py`, `transcribe.py` and `clara_config.py` to `~/.local/share/clara/`, and link `~/.local/bin/clara` to the copy. Changes in the repo SHALL NOT affect `clara` until they are copied again.

Verified by: manual

#### Scenario: Edited the repo
- **WHEN** `transcribe.py` is edited in the repo but not copied
- **THEN** the next call is still processed by the old copy

#### Scenario: Config module installed
- **WHEN** `install.sh` finishes
- **THEN** `~/.local/share/clara/clara_config.py` exists beside `clara` and `transcribe.py`

### Requirement: Starter config is written once

`install.sh` SHALL write a commented `config.toml` that sets every key to its default only when the config folder has neither `config.toml` nor an old `config`. An existing `config.toml` SHALL never be overwritten. When only an old `config` exists, `install.sh` SHALL leave it unchanged, write no `config.toml`, and say that the settings must be moved to `config.toml` by hand.

Verified by: unit, `TemplateTest`; manual

#### Scenario: Existing config
- **WHEN** the user has customised `~/.config/clara/config.toml` and re-runs `install.sh`
- **THEN** the config is unchanged

#### Scenario: Fresh install
- **WHEN** `install.sh` runs with no config folder
- **THEN** `config.toml` is written, lists every key including `DIARIZATION_MODEL` and `LOCAL_SUMMARY_MODEL`, and Clara reading it gets exactly the defaults

#### Scenario: Upgrade from the bash config
- **WHEN** `install.sh` runs and the config folder holds only `config`
- **THEN** `config` is unchanged, no `config.toml` is written, and the installer prints that the settings must be written to `config.toml` (README, "Config") before Clara runs
