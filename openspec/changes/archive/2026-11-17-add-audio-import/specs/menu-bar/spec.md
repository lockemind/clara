# Spec Delta

## ADDED Requirements

### Requirement: Import recordings from the menu

The menu SHALL offer "Import recordings…" whether or not a call is recording. It SHALL open a file picker limited to audio files with multiple selection, run `clara import` on the chosen files directly (no launchd job, since importing needs no microphone), and show its output in an alert if it fails. Cancelling the picker SHALL do nothing.

Verified by: manual

#### Scenario: Import three talks
- **WHEN** the user picks three `.m4a` files from "Import recordings…"
- **THEN** a notification says "Imported 3, skipped 0" and the menu lists them as waiting for transcription

#### Scenario: Import during a call
- **WHEN** the user imports a file from the menu while recording
- **THEN** the recording continues, and the file is transcribed after the call stops
