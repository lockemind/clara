# Spec Delta

## MODIFIED Requirements

### Requirement: Cleanup after a transcript

After writing the transcript, the system SHALL delete the session folder, or, when `KEEP_AUDIO` is `true`, rename `done` to `transcribed` and remove `failed` and `attempts`. It SHALL then notify "Transcript ready: <file>".

Verified by: manual

#### Scenario: Audio kept
- **WHEN** `KEEP_AUDIO` is `true` and a session is transcribed
- **THEN** its folder holds the audio and a `transcribed` marker, and it is no longer pending

### Requirement: Warmup downloads the models

`transcribe.py --warmup` SHALL load Whisper and the VAD, and the diarization model when `DIARIZE` is `true`. If the diarization model can't be loaded, it SHALL explain how to accept its terms and log in to Hugging Face, and exit 1.

Verified by: none

#### Scenario: Gated model
- **WHEN** the Hugging Face terms for the diarization model haven't been accepted
- **THEN** warmup exits 1 with the steps to fix it
