# Spec Delta

## MODIFIED Requirements

### Requirement: Isolated Python environment

`install.sh` SHALL create `~/.local/share/clara/venv` with Python 3.12 if missing and install `requirements.lock` into it, every package at its locked version, refusing any package file whose hash differs from the locked one. Re-running SHALL reuse the venv.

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

### Requirement: Updating the installed copy

`./install.sh --update` SHALL copy the app files, build the audio helper and record the version, and install the Python packages only when `requirements.lock` differs from the one last installed. It SHALL skip Homebrew, the models, the menu plugin and the summary question. Without an existing install, it SHALL say to run `./install.sh` and exit 1 having changed nothing.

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
