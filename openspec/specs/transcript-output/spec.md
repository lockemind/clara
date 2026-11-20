# transcript-output

## Purpose

Turn the transcribed lines of both tracks into one readable Markdown transcript per call in `CALLS_DIR`.

## Requirements

### Requirement: Lines are joined into turns

The system SHALL join a line to the same speaker's previous line when the language matches, the gap between them is 1.5 s or less, and the turn started less than 60 s before the new line, regardless of what other speakers said in between. Otherwise the line SHALL start a new turn with its own timestamp.

Verified by: unit, `MergeTest` (join, gap, monologue and language-switch tests)

#### Scenario: Close lines from one speaker
- **WHEN** "Me" says "Hello" from 0–1 s and "there" from 2–3 s, both in English
- **THEN** the transcript has one turn "Hello there" at 00:00

#### Scenario: Gap too long
- **WHEN** the same speaker's lines are 3 s apart
- **THEN** they are separate turns

#### Scenario: Language switch
- **WHEN** a speaker's next line follows closely but is in another language
- **THEN** it starts a new turn

#### Scenario: Long monologue
- **WHEN** one speaker talks without pause for 150 s
- **THEN** the speech appears as three turns, at 00:00, 01:00 and 02:00

### Requirement: Turns are ordered by start time

The system SHALL order turns from all tracks and speakers by start time. A short interjection from another speaker SHALL appear after the turn it interrupted rather than splitting it.

Verified by: unit, `MergeTest.test_interleaves_tracks_by_start_time`, `test_an_interjection_does_not_cut_the_other_speakers_turn`

#### Scenario: Interjection
- **WHEN** Speaker 1 talks from 0–10 s in several close lines and "Me" says "Ok." at 5 s
- **THEN** Speaker 1's turn appears whole at 00:00, followed by "Me: Ok." at 00:05

### Requirement: Markdown layout

The system SHALL write the transcript as front matter (see "Front matter records the summary mode"), then `# <title>` (the session's title, or the session name), then a line `YYYY-MM-DD HH:MM · <N> min · languages: <codes>` (recording start, rounded duration of the longer track, sorted languages used), then one `> ⚠️ <warning>` line per warning, then one line per turn: `**[<timestamp>] <speaker>** (<lang>): <text>` ending in two spaces (a Markdown hard line break).

Verified by: unit

#### Scenario: Ordinary call
- **WHEN** a 47-min call titled "Weekly sync" started 2026-10-12 15:40 with English and Portuguese speech, no warnings, recorded with `--private`
- **THEN** the file starts with `---`, `summary: local`, `---`, then `# Weekly sync`, then `2026-10-12 15:40 · 47 min · languages: en, pt`, then turn lines such as `**[03:12] Me** (pt): …  `

### Requirement: Naming hint for unnamed speakers

When any speaker is unnamed (`Speaker N`), the system SHALL add a `> To name a speaker (and recognise them next time): clara name <file stem> "<first unnamed>" "Their Name"` line right after the header line, before any warnings.

Verified by: manual

#### Scenario: Unnamed speakers
- **WHEN** the transcript contains "Speaker 1" and "Speaker 2"
- **THEN** the line after the header shows how to name "Speaker 1" with `clara name`

### Requirement: Empty transcript

When no lines survive transcription and filtering, the system SHALL still write the transcript, with `languages: —` and `_No speech detected._` in place of turns.

Verified by: manual

#### Scenario: No speech
- **WHEN** both tracks contain only silence
- **THEN** the file has the header, `languages: —`, the silent-track warnings, and `_No speech detected._`

### Requirement: Timestamp format

The system SHALL show turn timestamps as `MM:SS`, and as `H:MM:SS` once past an hour.

Verified by: unit, `TimestampTest`

#### Scenario: Timestamp past an hour
- **WHEN** a turn starts at 3725 s
- **THEN** its timestamp is `1:02:05`

### Requirement: Missing or silent tracks are warned about

The system SHALL add a warning when a track file is missing or under 1 KB ("No <track> track was recorded.") and when a track is silent, with a hint: check the Multi-Output Device for the call track, or the input device and microphone permission for the mic track. An imported session SHALL get neither track warning, only "The recording was silent." when its recording is silent.

Verified by: manual

#### Scenario: Call audio not routed
- **WHEN** `others.wav` is all silence
- **THEN** the transcript has a warning that the others track was silent, pointing at the Multi-Output Device

#### Scenario: Imported recording
- **WHEN** an imported recording with speech is transcribed
- **THEN** the transcript has no warning about missing me or others tracks

### Requirement: Written atomically without overwriting

The system SHALL write `<CALLS_DIR>/<session>.md` via a `.md.tmp` file renamed into place. If that name exists, it SHALL use `<session>-2.md`, `<session>-3.md`, and so on, never overwriting an existing transcript.

Verified by: manual

#### Scenario: Re-processing a session
- **WHEN** `<session>.md` already exists and the session is processed again
- **THEN** the new transcript is written as `<session>-2.md` and the original is untouched

### Requirement: Front matter records the summary mode

The transcript's front matter SHALL be the lines `---`, `summary: <mode>` and `---`, where `<mode>` is the session's summary mode: `cloud`, `local` or `off`. It records how the call was recorded, because the raw session folder may be deleted.

Verified by: unit, `TranscriptLayoutTest`

#### Scenario: Private call
- **WHEN** a call recorded with `--private` is transcribed
- **THEN** its front matter says `summary: local`

#### Scenario: Imported recording
- **WHEN** a recording imported with `--no-summary` is transcribed
- **THEN** its front matter says `summary: off`
