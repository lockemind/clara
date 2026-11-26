# Spec Delta

## ADDED Requirements

### Requirement: One TOML config file

The system SHALL read its settings from `${XDG_CONFIG_HOME:-~/.config}/clara/config.toml`, parsed as TOML. Each key the file sets SHALL override that key's default. A missing file SHALL leave every default in place.

Verified by: unit, `ConfigFileTest`; manual (CLAUDE.md test-recording recipe uses a temp `XDG_CONFIG_HOME`)

#### Scenario: Test without touching ~/Calls
- **WHEN** `XDG_CONFIG_HOME` points to a folder whose `clara/config.toml` sets `CALLS_DIR` to a temp folder
- **THEN** sessions and transcripts go to that temp folder

#### Scenario: No config file
- **WHEN** the config folder has no `config.toml` and no `config`
- **THEN** `clara status` runs with the defaults and `CALLS_DIR` is `~/Calls`

### Requirement: Every component reads the same settings

The recorder CLI, the transcriber and the menu SHALL take every setting from the config file and the one set of defaults. No environment variable SHALL change a setting, except `XDG_CONFIG_HOME`, which chooses the config folder.

Verified by: unit, `ConfigFileTest.test_environment_does_not_override_the_file`, `TranscriberConfigTest`

#### Scenario: Environment variable ignored
- **WHEN** the config sets `CALLS_DIR = "/tmp/a"` and `clara` runs with `CALLS_DIR=/tmp/b` in its environment
- **THEN** both `clara` and the transcriber use `/tmp/a`

#### Scenario: Transcriber sees a key only the file sets
- **WHEN** the config sets `KEEP_AUDIO = true`
- **THEN** the transcriber keeps the session's WAVs after writing the transcript, without `clara` passing the value on

### Requirement: An old bash config is not read

When the config folder has a `config` file and no `config.toml`, every `clara` command except the usage SHALL print a message naming both files and exit 1, before doing anything else. The old file SHALL NOT be read, converted, modified or deleted.

Verified by: unit, `ConfigFileTest.test_old_bash_config_alone_stops`

#### Scenario: Upgraded without moving the settings
- **WHEN** the config folder holds only `config`, and the user runs `clara status`
- **THEN** stderr shows `clara: <dir>/config is no longer read. Write your settings as TOML in <dir>/config.toml (see README, "Config"). The old file is left as it is.`, the exit status is 1, and `config` is byte-for-byte unchanged

#### Scenario: Both files present
- **WHEN** the config folder holds `config` and `config.toml`
- **THEN** only `config.toml` is read and `config` is ignored

### Requirement: An invalid config stops Clara

A config file that is not valid TOML, that sets a key Clara does not know, or that gives a key a value of the wrong type SHALL make every `clara` command except the usage print `clara: <file>: <problem>` on stderr and exit 1, before recording, processing or changing anything.

Verified by: unit, `ConfigErrorTest`

#### Scenario: Not TOML
- **WHEN** the config holds `CALLS_DIR=~/Calls` (bash style, unquoted)
- **THEN** `clara status` prints `clara: <file>: not valid TOML: <parser message>` and exits 1

#### Scenario: Mistyped key
- **WHEN** the config sets `CALL_DIR = "/tmp/x"`
- **THEN** `clara status` prints `clara: <file>: unknown key CALL_DIR (did you mean CALLS_DIR?)` and exits 1

#### Scenario: Number where a string is expected
- **WHEN** the config sets `LANGS = 3`
- **THEN** `clara status` prints `clara: <file>: LANGS must be a string, not 3` and exits 1

#### Scenario: Unknown summary mode
- **WHEN** the config sets `SUMMARY = "private"`
- **THEN** `clara status` prints `clara: <file>: SUMMARY must be one of cloud, local, off, not 'private'` and exits 1

### Requirement: Switches are TOML booleans

`SWITCH_OUTPUT`, `KEEP_AUDIO` and `DIARIZE` SHALL take `true` or `false`. Any other value, including `0` and `1`, SHALL be an invalid config whose message says to use `true` or `false`.

Verified by: unit, `ConfigErrorTest.test_zero_or_one_for_a_switch_is_an_error`

#### Scenario: Old-style 1
- **WHEN** the config sets `KEEP_AUDIO = 1`
- **THEN** `clara status` prints `clara: <file>: KEEP_AUDIO must be true or false, not 1` and exits 1

### Requirement: A leading ~ in paths is the home folder

In `CALLS_DIR`, `VOICES_FILE`, `SUMMARY_CLAUDE_CONFIG_DIR`, and in `MODEL`, `DIARIZATION_MODEL` and `LOCAL_SUMMARY_MODEL` (which may name a local model folder), a value that is `~` or starts with `~/` SHALL have that `~` replaced by the user's home folder. Nothing else in any value SHALL be expanded: no `$VARIABLE`, and no `~` elsewhere in the value.

Verified by: unit, `ConfigFileTest.test_only_a_leading_tilde_is_expanded`

#### Scenario: Tilde
- **WHEN** the config sets `CALLS_DIR = "~/Work calls"`
- **THEN** transcripts go to `<home>/Work calls`

#### Scenario: Shell variable
- **WHEN** the config sets `SUMMARY_CLAUDE_CONFIG_DIR = "$HOME/.claude-work"`
- **THEN** the value is used as written, with a literal `$HOME` in the folder name

## MODIFIED Requirements

### Requirement: Recording keys and defaults

The system SHALL accept these recording keys with these defaults: `CALLS_DIR` (`~/Calls`), `MIC_DEVICE` (`default`), `CAPTURE_DEVICE` (`BlackHole 2ch`), `CALL_OUTPUT` (`Calls Output`), `SWITCH_OUTPUT` (`true`), `SILENCE_CHECK_SECONDS` (`30`, a whole number of seconds, `0` or more).

Verified by: unit, `ConfigFileTest.test_defaults_without_a_file`

#### Scenario: Specific mic
- **WHEN** the config sets `MIC_DEVICE` to a name listed by `clara devices`
- **THEN** `me.wav` is recorded from that device

#### Scenario: Negative delay
- **WHEN** the config sets `SILENCE_CHECK_SECONDS = -5`
- **THEN** `clara status` prints `clara: <file>: SILENCE_CHECK_SECONDS must be a whole number, 0 or more, not -5` and exits 1

### Requirement: Transcription keys and defaults

The system SHALL accept these transcription and summary keys with these defaults: `MODEL` (`mlx-community/whisper-large-v3-mlx`), `LANGS` (`en,pt`), `PROMPT` (empty), `KEEP_AUDIO` (`false`), `DIARIZE` (`true`), `DIARIZATION_MODEL` (`pyannote/speaker-diarization-community-1`), `SUMMARY` (`cloud`), `SUMMARY_MODEL` (`claude-opus-5-5`), `SUMMARY_CLAUDE_CONFIG_DIR` (empty), `LOCAL_SUMMARY_MODEL` (`mlx-community/Qwen3-30B-A3B-Instruct-2507-4bit`).

Verified by: unit, `ConfigFileTest.test_defaults_without_a_file`

#### Scenario: Faster model
- **WHEN** the config sets `MODEL = "mlx-community/whisper-large-v3-turbo"`
- **THEN** transcription uses that model

#### Scenario: Another speaker model
- **WHEN** the config sets `DIARIZATION_MODEL` to another pyannote pipeline
- **THEN** diarization loads that pipeline, and `clara doctor` checks that it is downloaded

### Requirement: Voices live next to the config

The voice library SHALL be `voices.json` in the same folder as `config.toml`, unless the config sets `VOICES_FILE`.

Verified by: unit, `ConfigFileTest.test_voices_file_follows_the_config_folder`

#### Scenario: Custom XDG_CONFIG_HOME
- **WHEN** `XDG_CONFIG_HOME=/tmp/x` and the config does not set `VOICES_FILE`
- **THEN** known voices are read from and written to `/tmp/x/clara/voices.json`

### Requirement: Unknown commands print usage

`clara` with no command or an unknown one SHALL print the command list and exit 1, without reading the config.

Verified by: manual (overnight end-to-end check)

#### Scenario: Typo
- **WHEN** the user runs `clara strat`
- **THEN** the usage is printed and the exit code is 1

#### Scenario: Typo with a broken config
- **WHEN** the config is not valid TOML and the user runs `clara strat`
- **THEN** the usage is printed and the exit code is 1

## REMOVED Requirements

### Requirement: One config file, sourced by bash
**Reason**: The config becomes TOML at `config.toml` so that Python reads it directly and one table of defaults serves every component.
**Migration**: Rewrite the settings of `~/.config/clara/config` as TOML in `~/.config/clara/config.toml`: quote every string, write `SWITCH_OUTPUT`, `KEEP_AUDIO` and `DIARIZE` as `true`/`false`, and replace `$HOME` with `~`. See "One TOML config file".

### Requirement: Settings reach the transcriber
**Reason**: The transcriber reads the config file itself, so `clara` no longer passes settings as environment variables, and `DIARIZATION_MODEL` is an ordinary key.
**Migration**: Set `DIARIZATION_MODEL` and the other keys in `config.toml`. Environment variables of the same names are ignored. See "Every component reads the same settings".
