# Spec Delta

## MODIFIED Requirements

### Requirement: The mic track is never separated

When `DIARIZE` is `true` (the default), the system SHALL run speaker diarization (`DIARIZATION_MODEL`, default `pyannote/speaker-diarization-community-1`) on the call track and on an imported mixed recording, taking one speaker at a time. The mic track SHALL always be "Me".

Verified by: manual

#### Scenario: Diarization off
- **WHEN** `DIARIZE` is `false`
- **THEN** every call-track line is labelled "Others"

#### Scenario: Imported talk with questions
- **WHEN** an imported recording has a presenter and two people asking questions
- **THEN** its lines are labelled "Speaker 1", "Speaker 2" and "Speaker 3" in order of first appearance
