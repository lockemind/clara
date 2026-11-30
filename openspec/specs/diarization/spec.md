# diarization

## Purpose

Tell apart the people on the call track, so each remote person gets their own label instead of a single "Others".

## Requirements

### Requirement: The mic track is never separated

When `DIARIZE` is `true` (the default), the system SHALL run speaker diarization (`DIARIZATION_MODEL`, default `pyannote/speaker-diarization-community-1`) on the call track and on an imported mixed recording, taking one speaker at a time. The mic track SHALL always be "Me".

Verified by: manual

#### Scenario: Diarization off
- **WHEN** `DIARIZE` is `false`
- **THEN** every call-track line is labelled "Others"

#### Scenario: Imported talk with questions
- **WHEN** an imported recording has a presenter and two people asking questions
- **THEN** its lines are labelled "Speaker 1", "Speaker 2" and "Speaker 3" in order of first appearance

### Requirement: Chunks are cut where the speaker changes

The system SHALL cut each speech chunk where the diarized speaker changes. Audio that no speaker turn covers SHALL stay with the speaker before it, and a chunk outside every turn SHALL go to the nearest turn's speaker.

Verified by: unit, `SplitBySpeakerTest.test_a_chunk_is_cut_where_the_speaker_changes`, `test_one_speaker_keeps_the_chunk_whole`, `test_a_chunk_outside_every_turn_takes_the_nearest_speaker`

#### Scenario: Speaker change inside a chunk
- **WHEN** a 0–10 s chunk has speaker A from 0–4 s and speaker B from 4.2–10 s
- **THEN** it becomes A from 0–4.2 s and B from 4.2–10 s

#### Scenario: Chunk outside every turn
- **WHEN** a 20–22 s chunk falls between A's turn ending at 5 s and B's turn starting at 23 s
- **THEN** it goes to B

### Requirement: Diarization flicker does not produce fragments

The system SHALL join a piece shorter than 0.5 s to its longer neighbour instead of giving it its own speaker.

Verified by: unit, `SplitBySpeakerTest.test_a_too_short_piece_joins_its_longer_neighbour`

#### Scenario: 0.3 s flicker
- **WHEN** a chunk has A for 2 s, B for 0.3 s, then C for 7.7 s
- **THEN** it becomes A then C, with B's 0.3 s going to C

### Requirement: Speakers are numbered by first appearance

The system SHALL label separated speakers "Speaker 1", "Speaker 2", … in order of first appearance. When only one speaker is found, the track's label ("Others") SHALL be kept.

Verified by: unit, `NameSpeakersTest`

#### Scenario: Two remote people
- **WHEN** the diarization finds two people
- **THEN** whoever speaks first is "Speaker 1" and the other "Speaker 2"

#### Scenario: One remote person
- **WHEN** the diarization finds one person
- **THEN** their lines are labelled "Others"

### Requirement: Diarization failure never loses the call

If diarization fails (for example, the model isn't downloaded), the system SHALL log the error, add a warning to the transcript naming the exception type, and transcribe the track under its own label: "Others" for the call track, "Speaker 1" for a mixed recording.

Verified by: none

#### Scenario: Model not downloaded
- **WHEN** the diarization model can't be loaded
- **THEN** the transcript is still written, the call track is "Others", and a warning says the speakers were not separated

#### Scenario: Model not downloaded, imported recording
- **WHEN** the diarization model can't be loaded while transcribing an imported recording
- **THEN** every line is "Speaker 1" and the transcript warns that the speakers were not separated

### Requirement: No speaker turns, no lines

If diarization succeeds but finds no speaker turns, the system SHALL assign none of the call track's chunks to a speaker, so they are not transcribed.

Verified by: unit, `SplitBySpeakerTest.test_without_turns_nothing_is_assigned`

#### Scenario: Diarization finds nobody
- **WHEN** VAD found speech chunks but diarization returns no turns
- **THEN** no call-track lines appear in the transcript
