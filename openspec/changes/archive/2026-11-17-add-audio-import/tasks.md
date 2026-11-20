# Tasks

## 1. Import into sessions (`transcribe.py`)

- [x] 1.1 Add `import_start_time(path, duration, creation_time, mtime)` (file-name stamp → creation time minus duration → mtime minus duration) and verify with unit tests: `Voice 261110_100416.m4a` → 2026-11-10 10:04, `talk.m4a` with a 10:49 creation time and 45 min → 10:04, and no metadata → mtime minus duration
- [x] 1.2 Add `session_name(started, title)` matching `clara start`'s slug and `-2` rules, and verify with unit tests for `Voice 261110_100416` → `2026-11-10_1004_voice-261110-100416`, an accented title, an empty title, and a taken name
- [x] 1.3 Add `import_files(paths, mode)`: expand folders (audio extensions, non-hidden, not recursive), probe with ffprobe, hash, check and append `.raw/imported.tsv`, copy to `mixed.<ext>`, write `title`/`summary`/`started`, then `done` last. Verify with unit tests (ffprobe mocked) that a folder with a `.DS_Store` imports only the audio, a second import of the same content is skipped with its session named, a non-audio file is reported, the original's bytes and mtime are unchanged, and the session has `done` only after the copy
- [x] 1.4 Wire up `--import [--summary MODE] PATH…` in `main()`: per-file lines, final `Imported N, skipped M` line, exit 1 on any failure. Verify by running it against a temp `CALLS_DIR` with a short `say`-generated m4a

## 2. Mixed track in the pipeline (`transcribe.py`)

- [x] 2.1 Make `process_session` use `mixed.*` as the only track when present: label "Speaker 1", diarize when `DIARIZE=1`, no bleed check, no me/others warnings, "The recording was silent." when silent. Verify with a unit test of the track and warning selection, and by processing a session from 1.4 end to end (transcript has no "Me", no track warnings, start time from the file name)
- [x] 2.2 Make diarization failure fall back to the track's own label ("Speaker 1" for mixed) and save voices for mixed-track speakers. Verify with a unit test that `name_speakers` keeps "Speaker 1" for a single speaker on a mixed track, and that `.speakers/<call>.json` is written after the 2.1 run

## 3. Don't compete with live calls

- [x] 3.1 Add `recording_in_progress()` (`.raw/.current` names a folder whose `record.pid` is alive) and check it before each session in the processing loop, returning without starting the session. Verify with unit tests: live pid → stops before the next session; dead pid or no `.current` → continues
- [x] 3.2 Add `clara import` to `clara` (flags as `clara start`, usage text and help header, notify with the final line, `start_processing` only when not recording, otherwise print that the sessions will be transcribed after the call). Verify with `bash -n clara`, then with the CLAUDE.md test recipe (temp `XDG_CONFIG_HOME`/`CALLS_DIR`, `SUMMARY="off"`): an import while idle is transcribed, and an import during `clara start --no-summary test` stays pending until `clara stop`, then both are transcribed

## 4. Menu bar

- [x] 4.1 Add "Import recordings…" to every menu state in `clara-menu.sh`: an `import` action that runs `choose file of type {"public.audio"} with multiple selections allowed`, does nothing on Cancel, runs `clara import` directly, and alerts on failure. Verify `bash -n clara-menu.sh`, then from SwiftBar: pick two files while idle (notification and queue lines appear), and once during a test recording (stays queued)

## 5. Docs and deploy

- [x] 5.1 Update README (new "Importing recordings" section with the Voice Recorder example and the "originals are copied" note), ARCHITECTURE (§4.3 `mixed.*` and `imported.tsv`, §4.4 `clara import`, §4.4.1 menu item, §5.1 `--import` and the recording gate, §5.2–5.3 mixed track) and HOW-IT-WORKS. Verify that each documented command runs as written against the temp config
- [x] 5.2 Copy to the installed app (`cp clara clara-menu.sh record.py transcribe.py ~/.local/share/clara/`), run the full unit suite with the app's venv and `openspec validate --all --strict`, and verify `clara import --help`-style usage shows the new command

## 6. Real-world check

- [x] 6.1 With `KEEP_AUDIO=1`, import the shortest real talk (30 min) and check that the transcript header date, speaker labels and language are plausible and that `process.log`'s dropped-segment lines don't hide real speech. Record the findings in the change's design.md (Risks) before importing the rest

## Workflow follow-up

- Archive the change with `/opsx:archive` after review, so `openspec/specs/` gains `audio-import` and the modified requirements.
- Add a row to `docs/initiatives/README.md` linking to the archived change, per CLAUDE.md.
