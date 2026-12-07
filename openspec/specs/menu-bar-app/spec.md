# menu-bar-app Specification

## Purpose
A native macOS menu bar app, `Clara.app`, that shows whether a call is being recorded and starts, stops, imports and summarises calls by running `clara`, holding the microphone permission itself.

## Requirements

### Requirement: Recording state in the app's menu bar item

The app SHALL read `clara status --json` every 5 s and show `◯` when idle, a red `● <elapsed>` while recording, and `⚠` when the last recording ended unexpectedly, and SHALL list the status warnings and the transcription queue in its menu.

Verified by: manual

#### Scenario: Recording
- **WHEN** a recording has run for 3 min 5 s
- **THEN** the menu bar shows `● 3m05s` in red, and the menu has "Stop recording"

#### Scenario: Crashed recording
- **WHEN** the recorder died during a call
- **THEN** the menu bar shows `⚠`, and the menu has "Stop and transcribe"

#### Scenario: Waiting transcriptions
- **WHEN** two recordings are waiting for transcription
- **THEN** the menu lists that two recordings are waiting

### Requirement: Start from the app with a summary mode

When idle, the app's menu SHALL offer a Start submenu with "Cloud summary (<cloud label>)…", "Private summary (on this Mac)…" and "No summary…", marking `SUMMARY`'s mode as the default. Choosing one SHALL ask for a title (Cancel aborts; empty means no title) and run `clara start` with that mode's flag, as the app's own child process, showing `clara start`'s output if it fails.

Verified by: manual

#### Scenario: Private call
- **WHEN** the user picks "Private summary (on this Mac)…" and types "1:1"
- **THEN** a recording starts as if `clara start "1:1" --private` had been run

#### Scenario: Microphone from the app
- **WHEN** the app has the microphone permission and a recording is started from its menu
- **THEN** neither track is all zeros

### Requirement: Stop, import, summarize and open from the app

The app's menu SHALL offer, as the SwiftBar menu does: Stop (running `clara stop`); "Import recordings…" (an audio-file picker with multiple selection, then `clara import`); "Summarize a call" with a cloud and a private item (a Markdown picker in `CALLS_DIR`, then `clara summarize --background --json`); and "Open Calls folder". A failing command's message SHALL be shown in an alert; a cancelled picker SHALL do nothing.

Verified by: manual

#### Scenario: Import during a call
- **WHEN** the user imports a file from the app while recording
- **THEN** the recording continues, and the file is transcribed after the call stops

#### Scenario: Summary file picked
- **WHEN** the user chooses a `*.summary.md` file to summarize
- **THEN** an alert says to pick the transcript and nothing is summarised

### Requirement: The app's summary dialogs

When `clara summarize --json` reports `consent_needed`, the app SHALL show its `reason` and the destination with "Cancel" (the default) and "Send anyway", which re-runs with `--allow-cloud`. When it reports `exists`, the app SHALL ask "<call> already has a summary. Replace it?" with "Cancel" (the default) and "Replace", which re-runs with `--overwrite`. A re-run SHALL keep the flags earlier dialogs added.

Verified by: manual

#### Scenario: Private call sent to the cloud by mistake
- **WHEN** the user picks the cloud item for a call recorded as private and presses Enter in the dialog
- **THEN** nothing is sent to the cloud slot's provider

#### Scenario: Replacing a private call's summary in the cloud
- **WHEN** the call has a summary and was recorded as private, and the user picks "Replace"
- **THEN** the consent dialog follows, and only "Send anyway" sends the call, with both `--overwrite` and `--allow-cloud`

### Requirement: Start at login and version

The app SHALL register itself to start at login the first time it runs, offer a "Start at login" toggle that turns this on and off, and show the installed version (`clara --version`) in its menu.

Verified by: manual

#### Scenario: Turned off
- **WHEN** the user unticks "Start at login"
- **THEN** the app no longer starts at login, and the choice survives the app being reinstalled by `clara setup`

#### Scenario: Version
- **WHEN** the installed version is `clara 0.2.0 (Homebrew, installed 2026-12-10)`
- **THEN** the menu shows that line

### Requirement: The app may ask to record system audio

`Clara.app` SHALL declare why it records system audio (`NSAudioCaptureUsageDescription`), so that a recording started from it can ask macOS for the system-audio permission, and that permission SHALL survive an upgrade signed with the same certificate, like the microphone's.

Verified by: manual (owner check)

#### Scenario: First call from the app
- **WHEN** the first recording is started from the app with the tap
- **THEN** macOS asks once whether Clara may record system audio, and after Allow `others.wav` holds the call
