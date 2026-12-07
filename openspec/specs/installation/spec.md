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

### Requirement: Isolated Python environment

`clara setup` SHALL create `~/.local/share/clara/venv` with Python 3.12 if missing and install `requirements.lock` into it, every package at its locked version, refusing any package file whose hash differs from the locked one. Re-running SHALL reuse the venv. `install.sh` runs it.

Verified by: manual

#### Scenario: Re-install
- **WHEN** `install.sh` runs a second time
- **THEN** the existing venv is kept and its packages are brought in line with `requirements.lock`

#### Scenario: Same packages on every install
- **WHEN** two installs a week apart run from the same commit
- **THEN** both venvs hold the same packages at the same versions, as `pip freeze` shows

#### Scenario: A package file changed
- **WHEN** a downloaded package file doesn't match its hash in `requirements.lock`
- **THEN** the install stops with pip's hash error

### Requirement: Starter config is written once

`clara setup` SHALL write a commented `config.toml` that lists every key with its default, `SUMMARY` commented out and every other key set, only when the config folder has neither `config.toml` nor an old `config`. An existing `config.toml` SHALL never be overwritten. When only an old `config` exists, it SHALL leave it unchanged, write no `config.toml`, and say that the settings must be moved to `config.toml` by hand.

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

`clara setup` SHALL run the transcriber's warmup when the Whisper model is not downloaded, or when `DIARIZE` is `true` and the speaker model named by `DIARIZATION_MODEL` is not downloaded, so the models are downloaded once and later runs work offline. A failed warmup SHALL NOT fail setup or the install.

Verified by: manual

#### Scenario: Speaker model not accepted yet
- **WHEN** warmup fails because the gated diarization model can't be downloaded
- **THEN** the install finishes, saying transcription works with remote speakers as "Others"

#### Scenario: Speaker model after logging in
- **WHEN** the Whisper model is downloaded, the speaker model isn't, and the user has since accepted its terms and logged in, then runs `clara setup`
- **THEN** setup runs the warmup and the speaker model is downloaded

#### Scenario: Both models present
- **WHEN** both models are in the Hugging Face cache and the user runs `clara setup --environment`
- **THEN** no warmup runs

### Requirement: Menu bar plugin when SwiftBar is installed

When SwiftBar is installed, `clara setup` SHALL link `clara-menu.sh` into SwiftBar's plugin folder as `clara.5s.sh`, using `~/.local/share/clara/menubar` as the plugin folder if SwiftBar has none.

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

### Requirement: The installed version is recorded

Each install SHALL record in the app folder the version from the repo's `VERSION` file, the repo's commit (marked when it had uncommitted changes, or "not from a git checkout"), and the install date. `clara --version` and `clara version` SHALL print it as `clara <version> (<commit>, installed <date>)` and exit 0, without reading the config.

Verified by: manual

#### Scenario: Clean checkout
- **WHEN** `install.sh` runs from a checkout at commit `a1b2c3d` with nothing uncommitted, on 2026-12-04, and the user runs `clara --version`
- **THEN** it prints `clara 0.1.0 (a1b2c3d, installed 2026-12-04)` and exits 0

#### Scenario: Uncommitted changes
- **WHEN** the repo had uncommitted changes at install
- **THEN** `clara --version` prints `clara 0.1.0 (a1b2c3d + uncommitted changes, installed 2026-12-04)`

#### Scenario: Broken config
- **WHEN** `config.toml` is not valid TOML and the user runs `clara --version`
- **THEN** it prints the version and exits 0

#### Scenario: Installed before versions
- **WHEN** the app folder has no recorded version
- **THEN** `clara --version` prints `clara: version unknown (installed before versions) — run ./install.sh` and exits 1

### Requirement: Updating the installed copy

`./install.sh --update` SHALL copy the app files, build the audio helper, record the version, then run `clara setup --environment`, so the Python packages are installed only when `requirements.lock` differs from the one the venv was built from. It SHALL skip Homebrew and the summary question. Without an existing install, it SHALL say to run `./install.sh` and exit 1 having changed nothing.

Verified by: manual

#### Scenario: Code changed
- **WHEN** `record.py` was edited in the repo and the user runs `./install.sh --update`
- **THEN** the installed `record.py` matches the repo, `clara --version` shows the current commit, and no Homebrew or model step runs

#### Scenario: Requirements changed
- **WHEN** `requirements.lock` differs from the one last installed (it is regenerated whenever `requirements.txt` changes)
- **THEN** `--update` installs the Python packages into the app's venv

#### Scenario: Nothing installed yet
- **WHEN** the app folder or its venv doesn't exist and the user runs `./install.sh --update`
- **THEN** it prints `Clara is not installed yet: run ./install.sh first` and exits 1

### Requirement: Setup prepares the environment

`clara setup` SHALL first prepare the environment, running only the steps that are missing: the venv, the locked packages, the starter config, the models and the menu plugin. `clara setup --environment` SHALL do only that, ask nothing and work without a terminal. A step that fails SHALL say why; only a failed venv or package step SHALL stop setup.

Verified by: manual

#### Scenario: Nothing installed yet
- **WHEN** the code is in place but `~/.local/share/clara/venv` doesn't exist and the user runs `clara setup --environment`
- **THEN** the venv is created, the locked packages are installed, `pip check` is clean, and the command exits 0

#### Scenario: Already prepared
- **WHEN** the venv matches the lock, the config and models exist and the plugin is linked, and the user runs `clara setup --environment`
- **THEN** it installs, writes and downloads nothing, and exits 0

#### Scenario: No terminal
- **WHEN** `clara setup` (without `--environment`) runs with stdin not a terminal
- **THEN** it prepares the environment, then prints "clara setup asks questions: run it in a terminal." and exits 1

### Requirement: The code finds itself

`clara` and the menu plugin SHALL run the code in the folder their own files are in, following links, and SHALL use the venv in `~/.local/share/clara/venv` wherever the code is. A command that needs the venv when it is missing SHALL say to run `clara setup`.

Verified by: manual

#### Scenario: Code in another folder
- **WHEN** Clara's files are in a folder other than `~/.local/share/clara`, reached through a link on the `PATH`
- **THEN** `clara doctor` checks that folder's transcriber and audio helper and the venv in `~/.local/share/clara`

#### Scenario: Venv missing
- **WHEN** the venv doesn't exist and the user runs `clara devices`
- **THEN** it prints that Clara isn't set up and to run `clara setup`, and exits 1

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

### Requirement: Setup installs the menu bar app

After the environment steps, `clara setup` SHALL copy the built `Clara.app` to `~/Applications/Clara.app` when it is missing or differs, sign it with the "Clara Local Signing" certificate, and open it. Signing SHALL time out with a message rather than wait on an unanswered keychain dialog. A failure SHALL be reported and SHALL NOT stop setup.

Verified by: manual

#### Scenario: Upgrade keeps the microphone
- **WHEN** a new version is installed and `clara setup` re-signs the app with the same certificate
- **THEN** the app records without asking for the microphone again, and no keychain dialog appears

#### Scenario: Nothing changed
- **WHEN** the installed app matches the built one and `clara setup --environment` runs
- **THEN** the app is neither copied nor re-signed

### Requirement: A local code-signing certificate

When the login keychain has no "Clara Local Signing" code-signing identity, `clara setup` SHALL create one, with access for `codesign`, and before the first signing SHALL say that macOS will ask for the login password once and to choose "Always Allow".

Verified by: manual

#### Scenario: First setup
- **WHEN** the keychain has no Clara certificate and the user runs `clara setup`
- **THEN** the certificate is created, setup explains the keychain dialog, and the app is signed after the user answers it

#### Scenario: Certificate kept
- **WHEN** the certificate exists
- **THEN** setup creates no new one
