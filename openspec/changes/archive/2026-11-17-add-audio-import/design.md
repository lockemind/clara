# Design

## Context

See proposal.md for the motivation. Relevant facts:

- A session is a folder in `<CALLS_DIR>/.raw/`, marked pending by a `done` file. `process_session` reads `title`, `started` and `summary`, then walks the fixed `TRACKS` (`me.wav` → "Me", `others.wav` → "Others"). Only "Others" is diarized, and only "Me" gets the bleed check against the other track.
- Tracks are decoded with ffmpeg, so m4a/AAC already works. `ffprobe` comes with Homebrew's `ffmpeg`.
- The target files, checked with ffprobe: mono AAC at 48 kHz, 30–52 min each. Their `creation_time` tag is the **end** of the recording (start in the file name + duration ≈ creation time). One 2024 file has a creation date that doesn't match its name, so the name takes priority.
- `clara stop` and crash recovery start a `--pending` run that loops until nothing is pending. A run already going keeps going, even if a call starts.

## Goals / Non-Goals

**Goals:**
- Reuse the session pipeline unchanged where possible: queue, retries, `KEEP_AUDIO`, voices, summary.
- Keep the import logic in Python, where it can be unit-tested. `clara` only parses flags and decides whether to start processing.

**Non-Goals:**
- Splitting a stereo file into "Me" and "Others" channels. The phone files are mono; add this when a two-channel source turns up.
- Watched or one-click import folders.
- A summary prompt for talks.
- Re-importing a file on purpose (`--force`). Deleting its line from the ledger does that, if it's ever needed.

## Decisions

**1. Imported file stored as `mixed.<ext>` in a normal session folder.** `process_session` picks the tracks from what exists: `mixed.*` → one track labelled "Speaker 1", diarized, no bleed check. Otherwise the existing `TRACKS`.
- *Alternative:* transcode to `others.wav` and reuse the "Others" path. Rejected: it would label a talk "Others", raise the missing-me warning, and need a 16 kHz WAV that is 5× the size of the m4a, for nothing (ffmpeg decodes the m4a at transcription time anyway).

**2. `transcribe.py --import [--summary MODE] PATH…`, wrapped by `clara import`.** Same pattern as `--name` and `--summarize`. Python does the probing, copying, start time, naming and duplicate check, and prints the per-file lines. It exits 1 if any file failed, and prints a final `Imported N, skipped M` line that `clara` reuses for the notification.

**3. Session creation order: copy, write `title`/`summary`/`started`, then `done` last, then append the ledger.** A crash mid-copy leaves a folder without `done`, which processing ignores. Writing `done` before the ledger means a crash between the two re-imports the file next time rather than losing it.
- The session-name rules (slug, `-2` suffix) are reimplemented in Python with the same regex as `clara start`. A unit test pins the `Voice 261110_100416` case.

**4. Duplicate check by SHA-256 of the file content, in `<CALLS_DIR>/.raw/imported.tsv`** (`sha256<TAB>session name<TAB>original path`). Content, not path, so a moved or renamed file is still recognised. The ledger is append-only. It lives next to the sessions, so pointing `CALLS_DIR` at a temp dir (the test recipe) gives a clean ledger. Hashing 50 MB takes well under a second.
- *Alternative:* path + size + mtime. Rejected: it breaks on copy or rename and would double-transcribe a 50-min talk.

**5. Start time:**
1. The file-name stamp `(\d{6}|\d{8})_(\d{6})`, as local time.
2. Otherwise ffprobe `creation_time` (UTC) minus duration.
3. Otherwise the modified time minus duration.

`started` is written as epoch seconds, as for recordings.

**6. "Recording in progress" = `.raw/.current` names a folder whose `record.pid` is alive.** This is the same rule as `is_running` in `clara`, written once in Python (`recording_in_progress()`) and once in bash (already there).
- `clara import` uses the bash one to decide whether to start processing.
- The processing loop checks the Python one before each session and returns without starting it. The `clara stop` run picks the rest up, because it loops over everything pending.
- *Alternative:* only gate in `clara import`. Rejected: six 45-min talks take long enough that a call will often start mid-run, and the user's request was that transcription not compete with a live call.

**7. Menu bar: `choose file of type {"public.audio"} with multiple selections allowed`, run `clara import` directly.** No launchd job, since importing needs no microphone. The item is shown in every state. `clara import` sends the notification itself, so terminal and menu behave the same.

## Risks / Trade-offs

- [The processing gate delays transcription of a call that's just been stopped if another call starts right away] → acceptable: `clara stop` of the second call picks both up.
- [The gate reads `.current` without a lock: a call starting right after the check runs alongside one session] → bounded to a single session. A per-chunk check isn't worth the complexity.
- [Distant phone mic in a conference room: weaker voices, reverb, more hallucinations] → the existing filter and log apply. Check the first imported talks with `KEEP_AUDIO=1` (`process.log` lists dropped segments).
- [The summary prompt talks about "the call" and "Me"] → keep for v1. Next steps will mostly be "None", and References is useful for talks.
- [Six talks ≈ several hours of GPU time] → already runs under `caffeinate`. The menu shows the queue. Measured: the 30-min talk took 3 min to transcribe (1 min of it diarization), so the batch is closer to 30 min than hours.

### First real import (2026-11-12, 30-min talk, `KEEP_AUDIO=1`)

- **Header and naming:** date and time from the file name, 30 min, session and transcript named as the spec says. The cloud summary was written (23 s).
- **Speakers:** one speaker found, labelled "Speaker 1", voice saved in `.speakers/`. The presenter asks the room questions, but the audience's answers are too far from the phone to register as a speaker. Expect Q&A from a distant phone mic to be partly missing or merged into the presenter.
- **Language:** every line English, which matches the talk.
- **Coverage:** 48 lines, about 4,500 words (≈150 words/min), no gap over 90 s between lines.
- **Dropped segments:** 11, two of them subtitle credits. Eight of them fall between 19:57 and 21:42, where the talk is noisy (an apparent pause or room noise). They are invented or garbled text, not lost speech; the two that might be real ("All good?", "Oh") are a few words each. One dropped hallucination reused a word from the config's `PROMPT` vocabulary: the call-oriented vocabulary hint can steer Whisper's guesses on noise in talks. Not worth a per-import `PROMPT` yet; revisit if kept lines show it.
- **Verdict:** good enough to import the rest.

## Migration Plan

Nothing to migrate: existing sessions have no `mixed.*` file and take the existing path. Deploy with `cp clara clara-menu.sh record.py transcribe.py ~/.local/share/clara/`. Roll back by copying the previous versions. Rolling back with imported sessions still pending would make the old code write an empty "No me/others track" transcript for each one. Stop processing before rolling back. The originals are untouched, so they can be re-imported after removing their lines from `imported.tsv`.

## Open Questions

- Should talks get their own summary prompt (key points and references, no "Me" or next steps)? Decide after reading summaries of the first imported talks. It would be a separate change to `summary`.
