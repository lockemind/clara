# Spec Delta

## ADDED Requirements

### Requirement: Installing with Homebrew

The repo SHALL be a Homebrew tap whose `clara` formula installs Clara's files in Homebrew's folder, builds the audio helper there, records the version as `clara <version> (Homebrew, installed <date>)`, links `clara` into Homebrew's `bin`, and depends on `ffmpeg` and `python@3.12`. After install it SHALL say to install BlackHole and run `clara setup`.

Verified by: manual

#### Scenario: Fresh install
- **WHEN** the user taps the repo and runs `brew install clara`
- **THEN** `clara --version` prints `clara 0.1.0 (Homebrew, installed <today>)`, and the notes name `brew install --cask blackhole-2ch` and `clara setup`

#### Scenario: Setup after install
- **WHEN** the user runs `clara setup` after `brew install clara`
- **THEN** the venv is built in `~/.local/share/clara/venv`, and `clara doctor` checks the audio helper and transcriber in Homebrew's folder

#### Scenario: Homebrew's test
- **WHEN** `brew test clara` runs
- **THEN** it passes, having run `clara --version`
