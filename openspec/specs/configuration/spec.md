# configuration

## Purpose

Let the user change Clara's devices, folders, models and behaviour in one file, with defaults that work without one.

## Requirements

### Requirement: One config file, sourced by bash

The system SHALL read `${XDG_CONFIG_HOME:-~/.config}/clara/config` as bash, after setting the defaults, so any key it sets overrides that default. A missing config file SHALL leave the defaults in place.

Verified by: manual (CLAUDE.md test-recording recipe uses a temp `XDG_CONFIG_HOME`)

#### Scenario: Test without touching ~/Calls
- **WHEN** `XDG_CONFIG_HOME` points to a folder whose `clara/config` sets `CALLS_DIR` to a temp folder
- **THEN** sessions and transcripts go to that temp folder

### Requirement: Recording keys and defaults

The system SHALL accept these recording keys with these defaults: `CALLS_DIR` (`~/Calls`), `MIC_DEVICE` (`default`), `CAPTURE_DEVICE` (`BlackHole 2ch`), `CALL_OUTPUT` (`Calls Output`), `SWITCH_OUTPUT` (`1`), `SILENCE_CHECK_SECONDS` (`30`).

Verified by: none

#### Scenario: Specific mic
- **WHEN** the config sets `MIC_DEVICE` to a name listed by `clara devices`
- **THEN** `me.wav` is recorded from that device

### Requirement: Transcription keys and defaults

The system SHALL accept these transcription and summary keys with these defaults: `MODEL` (`mlx-community/whisper-large-v3-mlx`), `LANGS` (`en,pt`), `PROMPT` (empty), `KEEP_AUDIO` (`0`), `DIARIZE` (`1`), `SUMMARY` (`cloud`), `SUMMARY_MODEL` (`claude-opus-5-5`), `SUMMARY_CLAUDE_CONFIG_DIR` (empty), `LOCAL_SUMMARY_MODEL` (`mlx-community/Qwen3-30B-A3B-Instruct-2507-4bit`).

Verified by: none

#### Scenario: Faster model
- **WHEN** the config sets `MODEL="mlx-community/whisper-large-v3-turbo"`
- **THEN** transcription uses that model

### Requirement: Settings reach the transcriber

The CLI SHALL pass the transcriber's settings (`CALLS_DIR`, `MODEL`, `LANGS`, `PROMPT`, `KEEP_AUDIO`, `DIARIZE`, `VOICES_FILE`, and the summary keys) as environment variables. `DIARIZATION_MODEL` SHALL be read from the environment only.

Verified by: none

#### Scenario: Keep audio
- **WHEN** the config sets `KEEP_AUDIO=1`
- **THEN** the transcriber keeps the session's WAVs after writing the transcript

### Requirement: Voices live next to the config

The voice library SHALL be `voices.json` in the same folder as the config file.

Verified by: none

#### Scenario: Custom XDG_CONFIG_HOME
- **WHEN** `XDG_CONFIG_HOME=/tmp/x`
- **THEN** known voices are read from and written to `/tmp/x/clara/voices.json`

### Requirement: Unknown commands print usage

`clara` with no command or an unknown one SHALL print the command list and exit 1.

Verified by: none

#### Scenario: Typo
- **WHEN** the user runs `clara strat`
- **THEN** the usage is printed and the exit code is 1
