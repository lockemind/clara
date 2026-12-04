# Spec Delta

## MODIFIED Requirements

### Requirement: Installed copy is what runs

`install.sh` SHALL install `ffmpeg`, `python@3.12` and BlackHole 2ch, build the audio helper from its Swift source with the Command Line Tools' `swiftc`, copy `clara`, `clara-menu.sh`, `record.py`, `transcribe.py`, `clara_config.py`, `clara_status.py`, `clara_providers.py`, `clara_setup.py` and the built helper to `~/.local/share/clara/`, and link `~/.local/bin/clara` to the copy. It SHALL NOT install `switchaudio-osx`. Changes in the repo SHALL NOT affect `clara` until they are copied again.

Verified by: manual

#### Scenario: Edited the repo
- **WHEN** `transcribe.py` is edited in the repo but not copied
- **THEN** the next call is still processed by the old copy

#### Scenario: Config module installed
- **WHEN** `install.sh` finishes
- **THEN** `~/.local/share/clara/clara_config.py` exists beside `clara` and `transcribe.py`

#### Scenario: Helper built
- **WHEN** `install.sh` finishes on a Mac with the Command Line Tools
- **THEN** the audio helper is in `~/.local/share/clara/` and `clara doctor` prints a ✓ line for it

#### Scenario: No Command Line Tools
- **WHEN** `swiftc` is not available
- **THEN** `install.sh` prints "Install the Command Line Tools first: xcode-select --install" and exits 1 before copying anything
