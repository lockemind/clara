# Spec Delta

## MODIFIED Requirements

### Requirement: The mic track is labelled Me

The system SHALL label every line from `me.wav` as "Me". Lines from `others.wav` SHALL be labelled "Others" unless diarization separates or names the speakers.

Verified by: manual

#### Scenario: One-to-one call without diarization
- **WHEN** `DIARIZE` is `false`
- **THEN** the transcript's speakers are only "Me" and "Others"

### Requirement: An imported recording is one mixed track

A session holding a mixed recording (an imported file) SHALL be transcribed as a single track in place of `me.wav` and `others.wav`. No line SHALL be labelled "Me" automatically, and the mic leak check SHALL NOT apply. Without speaker separation, every line SHALL be labelled "Speaker 1".

Verified by: manual

#### Scenario: Conference talk
- **WHEN** an imported 45-min talk is transcribed while `DIARIZE` is `false`
- **THEN** every line is labelled "Speaker 1", and no line is labelled "Me"

#### Scenario: Compressed format
- **WHEN** the imported file is AAC in an `.m4a` container
- **THEN** it is decoded and transcribed like a WAV track
