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

`install.sh` SHALL install `ffmpeg`, `python@3.12`, `switchaudio-osx` and BlackHole 2ch, copy `clara`, `clara-menu.sh`, `record.py` and `transcribe.py` to `~/.local/share/clara/`, and link `~/.local/bin/clara` to the copy. Changes in the repo SHALL NOT affect `clara` until they are copied again.

Verified by: manual

#### Scenario: Edited the repo
- **WHEN** `transcribe.py` is edited in the repo but not copied
- **THEN** the next call is still processed by the old copy

### Requirement: Isolated Python environment

`install.sh` SHALL create `~/.local/share/clara/venv` with Python 3.12 if missing and install the pinned `requirements.txt` into it. Re-running SHALL reuse the venv.

Verified by: manual

#### Scenario: Re-install
- **WHEN** `install.sh` runs a second time
- **THEN** the existing venv is kept and its packages are brought in line with `requirements.txt`

### Requirement: Starter config is written once

`install.sh` SHALL write a commented config with the defaults only when no config file exists. An existing config SHALL never be overwritten.

Verified by: manual

#### Scenario: Existing config
- **WHEN** the user has customised `~/.config/clara/config` and re-runs `install.sh`
- **THEN** the config is unchanged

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
