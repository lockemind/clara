# Spec Delta

## RENAMED Requirements

- FROM: `### Requirement: Only the call track is separated`
- TO: `### Requirement: The mic track is never separated`

## MODIFIED Requirements

### Requirement: The mic track is never separated

When `DIARIZE` is `1` (the default), the system SHALL run speaker diarization (`DIARIZATION_MODEL`, default `pyannote/speaker-diarization-community-1`) on the call track and on an imported mixed recording, taking one speaker at a time. The mic track SHALL always be "Me".

Verified by: manual

#### Scenario: Diarization off
- **WHEN** `DIARIZE=0`
- **THEN** every call-track line is labelled "Others"

#### Scenario: Imported talk with questions
- **WHEN** an imported recording has a presenter and two people asking questions
- **THEN** its lines are labelled "Speaker 1", "Speaker 2" and "Speaker 3" in order of first appearance

### Requirement: Diarization failure never loses the call

If diarization fails (for example, the model isn't downloaded), the system SHALL log the error, add a warning to the transcript naming the exception type, and transcribe the track under its own label: "Others" for the call track, "Speaker 1" for a mixed recording.

Verified by: none

#### Scenario: Model not downloaded
- **WHEN** the diarization model can't be loaded
- **THEN** the transcript is still written, the call track is "Others", and a warning says the speakers were not separated

#### Scenario: Model not downloaded, imported recording
- **WHEN** the diarization model can't be loaded while transcribing an imported recording
- **THEN** every line is "Speaker 1" and the transcript warns that the speakers were not separated
