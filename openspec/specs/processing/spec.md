# processing

## Purpose

Run the transcription of finished recordings in the background, safely: one run at a time, retries for failures, and a failed call never loses its audio.

## Requirements

### Requirement: Finished recordings are pending

The system SHALL treat a session folder under `<CALLS_DIR>/.raw/` as pending when it has a `done` marker and fewer than 3 recorded attempts. An `attempts` file that can't be read SHALL count as zero.

Verified by: unit, `PendingTest`

#### Scenario: Still recording
- **WHEN** a session folder has no `done` marker
- **THEN** it is not processed

#### Scenario: Given up
- **WHEN** a session has `done` and `attempts` of 3
- **THEN** background runs skip it

### Requirement: Processing starts after each recording

After `clara stop` (and when `clara start` finds a recording that ended unexpectedly), the system SHALL start a background run over every pending session, kept awake with `caffeinate`, offline (`HF_HUB_OFFLINE=1`), and logging to `<CALLS_DIR>/.raw/process.log`. The run SHALL keep looking for new pending sessions until there are none, so a recording that stops during a run is picked up.

Verified by: manual

#### Scenario: Two calls back to back
- **WHEN** a second call stops while the first is still being transcribed
- **THEN** the same run transcribes the second call afterwards

### Requirement: One run at a time

The system SHALL hold an exclusive lock on `<CALLS_DIR>/.raw/.lock` while processing. A run that can't get it SHALL log that another run is active and exit 0.

Verified by: none

#### Scenario: Concurrent start
- **WHEN** a run is already active and another starts
- **THEN** the second exits immediately and the first picks up its sessions

### Requirement: Tries are counted before the work

The system SHALL increment a session's `attempts` before processing it, so a hard crash (out of memory, killed process) also uses up a try.

Verified by: none

#### Scenario: Out of memory
- **WHEN** the process is killed while transcribing a session for the first time
- **THEN** the session's `attempts` is 1

### Requirement: Failures keep the audio

When processing a session fails, the system SHALL write the exception to the session's `failed` file, keep its audio and `done` marker, log it, and notify "Transcription failed: <session>" (or "… failed N times, giving up" at the third try). The run SHALL continue with the next session and exit 1.

Verified by: none

#### Scenario: Third failure
- **WHEN** a session fails for the third time
- **THEN** its audio is kept, the notification says Clara is giving up, and later background runs skip it

### Requirement: Processing named sessions

`transcribe.py <session folder> …` SHALL process exactly the given folders, once each, whatever their markers or attempts, without looking for other pending sessions.

Verified by: none

#### Scenario: Re-run one session
- **WHEN** `transcribe.py ~/Calls/.raw/2026-10-12_1540_client-sync` runs while two other sessions are pending
- **THEN** only that session is processed

### Requirement: Manual processing retries everything

`clara process` SHALL process every session with a `done` marker in the foreground, including sessions at the attempt limit.

Verified by: none

#### Scenario: Retry after fixing the cause
- **WHEN** a session failed three times and the user runs `clara process`
- **THEN** it is processed again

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

### Requirement: No transcription starts during a recording

A processing run SHALL check before each session whether a recording is in progress (the current session's recorder is alive) and, if so, stop without starting it. Sessions left pending SHALL be picked up by the run that `clara stop` starts. A session already being transcribed SHALL finish.

Verified by: unit

#### Scenario: Call starts during a long import
- **WHEN** six imported talks are being transcribed and a call starts after the second finishes
- **THEN** the third is not started until the call is stopped, and the run started by `clara stop` transcribes the call and the remaining talks

#### Scenario: Crashed recording
- **WHEN** the current-session pointer exists but its recorder is dead
- **THEN** processing continues as if nothing were recording
