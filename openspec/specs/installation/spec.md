# installation

## Purpose

Install Clara from the repo onto the Mac: its tools, an isolated Python environment, the CLI on the `PATH`, a starter config, the models, and the menu bar plugin.

## Requirements

### Requirement: Apple Silicon Mac with Homebrew only

`install.sh` SHALL exit with a message unless it runs on macOS on Apple Silicon with Homebrew installed.

Verified by: none

#### Scenario: Intel Mac
- **WHEN** `install.sh` runs on an Intel Mac
- **THEN** it prints "Needs macOS on Apple Silicon." and exits 1

### Requirement: Installed copy is what runs

`install.sh` SHALL install `ffmpeg`, `python@3.12` and BlackHole 2ch (not `switchaudio-osx`), build the audio helper with the Command Line Tools' `swiftc`, copy the app's scripts and the built helper to `~/.local/share/clara/`, and link `~/.local/bin/clara` to the copy. Changes in the repo SHALL NOT affect `clara` until they are copied again.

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

### Requirement: Isolated Python environment

`install.sh` SHALL create `~/.local/share/clara/venv` with Python 3.12 if missing and install the pinned `requirements.txt` into it. Re-running SHALL reuse the venv.

Verified by: manual

#### Scenario: Re-install
- **WHEN** `install.sh` runs a second time
- **THEN** the existing venv is kept and its packages are brought in line with `requirements.txt`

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

### Requirement: Models are downloaded at install

`install.sh` SHALL run the transcriber's warmup so the models are downloaded once and later runs work offline. A failed warmup SHALL NOT fail the install.

Verified by: manual

#### Scenario: Speaker model not accepted yet
- **WHEN** warmup fails because the gated diarization model can't be downloaded
- **THEN** the install finishes, saying transcription works with remote speakers as "Others"

### Requirement: Menu bar plugin when SwiftBar is installed

When SwiftBar is installed, `install.sh` SHALL link `clara-menu.sh` into SwiftBar's plugin folder as `clara.5s.sh`, using `~/.local/share/clara/menubar` as the plugin folder if SwiftBar has none.

Verified by: manual

#### Scenario: SwiftBar without a plugin folder
- **WHEN** SwiftBar is installed but has no plugin folder set
- **THEN** the plugin is linked in `~/.local/share/clara/menubar` and SwiftBar is pointed at it

### Requirement: PATH hint

If `~/.local/bin` isn't on the `PATH`, `install.sh` SHALL print the line to add to `~/.zshrc`.

Verified by: none

#### Scenario: Fresh Mac
- **WHEN** `~/.local/bin` is not on `PATH`
- **THEN** the installer prints `export PATH="$HOME/.local/bin:$PATH"` to add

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
