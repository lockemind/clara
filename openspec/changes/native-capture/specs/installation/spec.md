## MODIFIED Requirements

### Requirement: Installed copy is what runs

`install.sh` SHALL install `ffmpeg`, `python@3.12`, and BlackHole 2ch only on macOS older than 14.2 (not `switchaudio-osx`), build the audio helper with the Command Line Tools' `swiftc`, copy the app's scripts and the built helper to `~/.local/share/clara/`, and link `~/.local/bin/clara` to the copy. Changes in the repo SHALL NOT affect `clara` until they are copied again.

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

#### Scenario: No BlackHole needed
- **WHEN** `install.sh` runs on macOS 14.2 or later without BlackHole
- **THEN** it doesn't install BlackHole and asks for no password for it

### Requirement: Installing with Homebrew

The repo SHALL be a Homebrew tap whose `clara` formula installs Clara's files in Homebrew's folder, builds the audio helper there, records the version as `clara <version> (Homebrew, installed <date>)`, links `clara` into Homebrew's `bin`, and depends on `ffmpeg` and `python@3.12`. After install it SHALL say to run `clara setup`, and that BlackHole is needed only before macOS 14.2.

Verified by: manual

#### Scenario: Fresh install
- **WHEN** the user taps the repo and runs `brew install clara`
- **THEN** `clara --version` prints `clara <version> (Homebrew, installed <today>)`, and the notes name `clara setup` and say `brew install --cask blackhole-2ch` is only for macOS older than 14.2

#### Scenario: Setup after install
- **WHEN** the user runs `clara setup` after `brew install clara`
- **THEN** the venv is built in `~/.local/share/clara/venv`, and `clara doctor` checks the audio helper and transcriber in Homebrew's folder

#### Scenario: Homebrew's test
- **WHEN** `brew test clara` runs
- **THEN** it passes, having run `clara --version`
