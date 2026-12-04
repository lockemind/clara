# Spec Delta

## ADDED Requirements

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

`./install.sh --update` SHALL copy the app files, build the audio helper and record the version, and install the Python packages only when `requirements.txt` differs from the one last installed. It SHALL skip Homebrew, the models, the menu plugin and the summary question. Without an existing install, it SHALL say to run `./install.sh` and exit 1 having changed nothing.

Verified by: manual

#### Scenario: Code changed
- **WHEN** `record.py` was edited in the repo and the user runs `./install.sh --update`
- **THEN** the installed `record.py` matches the repo, `clara --version` shows the current commit, and no Homebrew or model step runs

#### Scenario: Requirements changed
- **WHEN** `requirements.txt` differs from the one last installed
- **THEN** `--update` installs the Python packages into the app's venv

#### Scenario: Nothing installed yet
- **WHEN** the app folder or its venv doesn't exist and the user runs `./install.sh --update`
- **THEN** it prints `Clara is not installed yet: run ./install.sh first` and exits 1
