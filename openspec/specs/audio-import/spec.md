# audio-import Specification

## Purpose
Turn audio files recorded outside Clara, such as phone voice recordings, into sessions that the normal pipeline transcribes, without touching the original files.

## Requirements

### Requirement: Importing files and folders

`clara import <path>…` SHALL accept audio files and folders. A folder SHALL contribute its non-hidden files with an audio extension (`m4a`, `mp3`, `wav`, `aac`, `caf`, `flac`, `ogg`, `opus`), not recursively. A given file or folder entry without an audio stream SHALL be reported as not audio and skipped.

Verified by: unit

#### Scenario: Phone recordings folder
- **WHEN** the user runs `clara import ~/Documents/"Voice Recorder"` and the folder holds six `.m4a` files and a `.DS_Store`
- **THEN** six recordings are imported and `.DS_Store` is ignored

#### Scenario: Not an audio file
- **WHEN** the user runs `clara import notes.txt`
- **THEN** it is reported as not audio and nothing is imported for it

### Requirement: Originals are never changed

The system SHALL copy each imported file into a new session folder under `<CALLS_DIR>/.raw/` as the session's mixed recording, keeping its format. It SHALL NOT move, modify or delete the original. A session SHALL become pending only after the copy is complete.

Verified by: unit

#### Scenario: Audio not kept
- **WHEN** `KEEP_AUDIO` is `false` and an imported recording has been transcribed
- **THEN** the session's copy is gone and the original file is unchanged

### Requirement: Start time of an imported recording

The system SHALL take the recording's start time from a `YYMMDD_HHMMSS` or `YYYYMMDD_HHMMSS` stamp in the file name (local time). Without one, it SHALL use the file's embedded creation time minus its duration, and otherwise its modified time minus its duration.

Verified by: unit

#### Scenario: Voice Recorder file name
- **WHEN** the file is `Voice 261110_100416.m4a`
- **THEN** the transcript header shows `2026-11-10 10:04`

#### Scenario: No stamp in the name
- **WHEN** the file is `talk.m4a`, 45 min long, with an embedded creation time of 10:49
- **THEN** the start time is 10:04

### Requirement: Title and session name

An imported session SHALL take the file name without its extension as its title, and be named `YYYY-MM-DD_HHMM_<slug>` from its start time, following the same slug and `-2`, `-3` rules as recorded sessions.

Verified by: unit

#### Scenario: Voice Recorder file
- **WHEN** `Voice 261110_100416.m4a` is imported
- **THEN** the session and transcript are named `2026-11-10_1004_voice-261110-100416` and titled "Voice 261110_100416"

### Requirement: Already imported files are skipped

The system SHALL remember the content of every file it imports and skip a file whose content was imported before, wherever it now lives, saying which session it went to.

Verified by: unit

#### Scenario: Importing the folder twice
- **WHEN** the user imports the same folder again after adding one new recording
- **THEN** only the new recording is imported and the others are reported as already imported

### Requirement: Summary mode per import

`clara import` SHALL accept `--private`, `--cloud` and `--no-summary` with the same meaning as on `clara start`, defaulting to `SUMMARY`. The mode SHALL apply to every file in that import.

Verified by: unit

#### Scenario: Private import
- **WHEN** the user runs `clara import --private talk.m4a`
- **THEN** the session's summary is written with the local model

### Requirement: Import report

`clara import` SHALL print one line per file (imported with its session name, already imported, or not audio), notify a total ("Imported N, skipped M"), and exit 1 when any file could not be imported. With no paths it SHALL print usage and exit 1.

Verified by: manual

#### Scenario: Mixed results
- **WHEN** three new recordings and one already imported are given
- **THEN** the notification reads "Imported 3, skipped 1" and the exit code is 0

### Requirement: Imports start transcription unless a call is recording

After importing, `clara import` SHALL start background transcription when no recording is in progress. During a recording it SHALL only queue the sessions and say they will be transcribed after the call.

Verified by: manual

#### Scenario: Import during a call
- **WHEN** a call is being recorded and the user imports two files
- **THEN** both sessions are pending, no transcription runs until `clara stop`, and then both are transcribed
