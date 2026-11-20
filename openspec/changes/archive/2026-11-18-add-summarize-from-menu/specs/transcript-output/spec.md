# Spec Delta

## MODIFIED Requirements

### Requirement: Markdown layout

The system SHALL write the transcript as front matter (see "Front matter records the summary mode"), then `# <title>` (the session's title, or the session name), then a line `YYYY-MM-DD HH:MM · <N> min · languages: <codes>` (recording start, rounded duration of the longer track, sorted languages used), then one `> ⚠️ <warning>` line per warning, then one line per turn: `**[<timestamp>] <speaker>** (<lang>): <text>` ending in two spaces (a Markdown hard line break).

Verified by: unit

#### Scenario: Ordinary call
- **WHEN** a 47-min call titled "Weekly sync" started 2026-10-12 15:40 with English and Portuguese speech, no warnings, recorded with `--private`
- **THEN** the file starts with `---`, `summary: local`, `---`, then `# Weekly sync`, then `2026-10-12 15:40 · 47 min · languages: en, pt`, then turn lines such as `**[03:12] Me** (pt): …  `

## ADDED Requirements

### Requirement: Front matter records the summary mode

The transcript's front matter SHALL be the lines `---`, `summary: <mode>` and `---`, where `<mode>` is the session's summary mode: `cloud`, `local` or `off`. It records how the call was recorded, because the raw session folder may be deleted.

Verified by: unit, `TranscriptLayoutTest`

#### Scenario: Private call
- **WHEN** a call recorded with `--private` is transcribed
- **THEN** its front matter says `summary: local`

#### Scenario: Imported recording
- **WHEN** a recording imported with `--no-summary` is transcribed
- **THEN** its front matter says `summary: off`
