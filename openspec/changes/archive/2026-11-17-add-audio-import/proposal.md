# Proposal

## Why

Clara can only transcribe calls it recorded itself. Users also have phone recordings, for example conference talks of 30–52 min saved by a voice-recorder app (mono AAC m4a), that need the same on-device transcript, speaker labels and summary. Today there's no way to feed them in.

## What Changes

- New command `clara import <file|folder>…` (with `--private`, `--cloud`, `--no-summary` as on `clara start`). It turns each audio file into a session that the existing pipeline transcribes: queue, retries, transcript, voices and summary all work as they do for a recorded call.
  - The original file is copied. It is never moved, changed or deleted.
  - A file that was already imported is skipped.
  - The start time comes from the file name (`Voice YYMMDD_HHMMSS`), then from the file's metadata, then from its modified time.
- New kind of input: a single **mixed recording** with everyone on one track. It goes through speaker separation. Nobody is labelled "Me" automatically, and the mic-only steps (leak check, missing-mic warning) don't apply.
- New menu bar item **Import recordings…**: pick audio files, then they are imported, with a notification giving the counts.
- **No transcription starts while a call is being recorded.** Imports made during a call wait until `clara stop`. A background run that is already going finishes its current session and then waits too. This protects live calls from a busy GPU, whatever queued the work.

## Capabilities

### New Capabilities
- `audio-import`: turning external audio files into transcription sessions: accepted inputs, copying, start time and title, duplicate detection, summary mode, and command output.

### Modified Capabilities
- `transcription`: adds the mixed-recording track (no "Me", no leak check, single speaker labelled "Speaker 1").
- `diarization`: speaker separation also runs on a mixed recording; failure falls back to that track's label.
- `transcript-output`: imported sessions get no "No me/others track" warnings; a silent recording gets its own warning.
- `known-voices`: voices are saved and recognised for speakers on a mixed recording, not only on the call track.
- `processing`: no new session starts while a recording is in progress.
- `menu-bar`: adds the "Import recordings…" item.

## Impact

- `transcribe.py`: import logic (`--import`), mixed-track handling in `process_session` and `transcribe_track`, and the recording-in-progress check in the processing loop. New unit tests for start-time parsing, duplicate detection and session creation.
- `clara`: `import` subcommand and usage text. It only starts processing when no call is recording.
- `clara-menu.sh`: the Import item and the file picker.
- Uses `ffprobe` (installed with Homebrew's `ffmpeg`, already a dependency). No new Python packages.
- Docs: README (new "Importing recordings" section), ARCHITECTURE (§4.3 session files, §4.4 commands, §4.4.1 menu, §5.1–5.3), HOW-IT-WORKS.
- Out of scope for v1: watched or one-click import folder, and a summary prompt tailored to talks. The current prompt is written for calls; it is kept for now and recorded as an open question.
