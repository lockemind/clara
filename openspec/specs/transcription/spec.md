# transcription

## Purpose

Turn each recorded track into timestamped lines of text on the Mac: split the audio at pauses, skip what isn't the user speaking, and decode every chunk with Whisper in the language chosen for it.

## Requirements

### Requirement: Tracks are decoded through ffmpeg

The system SHALL decode `me.wav` and `others.wav` to 16 kHz mono through ffmpeg, so a WAV whose header was never finalised (the recorder crashed) still loads. Both tracks SHALL be decoded before either is transcribed.

Verified by: none

#### Scenario: Recorder killed mid-call
- **WHEN** `others.wav` has an unfinalised header
- **THEN** its audio is still transcribed

### Requirement: The mic track is labelled Me

The system SHALL label every line from `me.wav` as "Me". Lines from `others.wav` SHALL be labelled "Others" unless diarization separates or names the speakers.

Verified by: manual

#### Scenario: One-to-one call without diarization
- **WHEN** `DIARIZE` is `false`
- **THEN** the transcript's speakers are only "Me" and "Others"

### Requirement: Silent tracks are not transcribed

The system SHALL not transcribe a track whose peak amplitude is 1e-3 or less.

Verified by: none

#### Scenario: Mic muted for the whole call
- **WHEN** `me.wav` is all near-zero samples
- **THEN** no "Me" lines appear and the transcript warns that the me track was silent

### Requirement: Speech is split into chunks at pauses

The system SHALL split each track into speech chunks with Silero VAD (300 ms minimum silence, 200 ms padding) and SHALL join neighbouring chunks 0.6 s or less apart, as long as no chunk exceeds 28 s.

Verified by: none

#### Scenario: Long monologue
- **WHEN** someone speaks for 90 s with only short pauses
- **THEN** the speech is split into chunks of at most 28 s each

#### Scenario: Short pause
- **WHEN** two bursts of speech are 0.4 s apart and together last 10 s
- **THEN** they are transcribed as one chunk

### Requirement: Call audio leaking into the mic is skipped

The system SHALL skip a chunk of the mic track whose RMS is below 0.15 of the call track's RMS over the same span, and log how many chunks were skipped.

Verified by: unit, `BleedTest`

#### Scenario: Call audio heard through the mic
- **WHEN** a mic chunk has RMS 0.004 while the call track has RMS 0.07 at the same moment
- **THEN** the chunk is skipped

#### Scenario: Speaking while the call is quiet
- **WHEN** a mic chunk has RMS 0.01 and the call track is silent
- **THEN** the chunk is transcribed

### Requirement: Chunks are decoded independently

The system SHALL decode each chunk with Whisper (`MODEL`) in the language chosen for it, without conditioning on the previous chunk's text, passing `PROMPT` (if set) as the initial prompt.

Verified by: none

#### Scenario: Hallucination in one chunk
- **WHEN** Whisper invents text in one chunk
- **THEN** the next chunk's transcription is not influenced by it

### Requirement: Segment times are call times

The system SHALL offset each Whisper segment's start and end by its chunk's start, so every line's timestamp is its position in the call.

Verified by: none

#### Scenario: Segment late in the call
- **WHEN** a chunk starts at 600 s and a segment in it starts 2 s into the chunk
- **THEN** the line is timestamped 10:02

### Requirement: An imported recording is one mixed track

A session holding a mixed recording (an imported file) SHALL be transcribed as a single track in place of `me.wav` and `others.wav`. No line SHALL be labelled "Me" automatically, and the mic leak check SHALL NOT apply. Without speaker separation, every line SHALL be labelled "Speaker 1".

Verified by: manual

#### Scenario: Conference talk
- **WHEN** an imported 45-min talk is transcribed while `DIARIZE` is `false`
- **THEN** every line is labelled "Speaker 1", and no line is labelled "Me"

#### Scenario: Compressed format
- **WHEN** the imported file is AAC in an `.m4a` container
- **THEN** it is decoded and transcribed like a WAV track
