# Spec Delta

## ADDED Requirements

### Requirement: No transcription starts during a recording

A processing run SHALL check before each session whether a recording is in progress (the current session's recorder is alive) and, if so, stop without starting it. Sessions left pending SHALL be picked up by the run that `clara stop` starts. A session already being transcribed SHALL finish.

Verified by: unit

#### Scenario: Call starts during a long import
- **WHEN** six imported talks are being transcribed and a call starts after the second finishes
- **THEN** the third is not started until the call is stopped, and the run started by `clara stop` transcribes the call and the remaining talks

#### Scenario: Crashed recording
- **WHEN** the current-session pointer exists but its recorder is dead
- **THEN** processing continues as if nothing were recording
