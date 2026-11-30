#!/usr/bin/env python3
"""Transcribe recorded call sessions on-device.

Each session folder has two tracks: me.wav (your mic) and others.wav (system
audio). Each track is split at pauses with Silero VAD, the language of every
chunk is detected separately (so EN/PT switching works), and the chunk is
transcribed with Whisper large-v3 via MLX (Apple Silicon GPU). The tracks are
merged by timestamp into one Markdown file, and the audio is deleted.

An imported recording (`--import`, e.g. a phone voice memo) is a session holding a single
mixed.<ext> track with everyone on it: it is diarized like the call track, with no "Me".
"""
from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

import clara_config

SR = 16000
# Settings come from config.toml (clara_config.py), never from the environment.
try:
    CONFIG = clara_config.load()
except clara_config.ConfigError as exc:
    sys.exit(f"clara: {exc}")
CALLS_DIR = Path(CONFIG["CALLS_DIR"])
RAW_DIR = CALLS_DIR / ".raw"
MODEL = CONFIG["MODEL"]
LANGS = [l.strip() for l in CONFIG["LANGS"].split(",") if l.strip()]
PROMPT = CONFIG["PROMPT"] or None
KEEP_AUDIO = CONFIG["KEEP_AUDIO"]
DIARIZE = CONFIG["DIARIZE"]
DIARIZATION_MODEL = CONFIG["DIARIZATION_MODEL"]
# Known voices, by name (filled by `clara name`), and each call's speaker voices.
VOICES_FILE = Path(CONFIG["VOICES_FILE"])
SPEAKERS_DIR = CALLS_DIR / ".speakers"
# Summary after each transcript: "cloud" (Claude, through the claude CLI), "local" (an MLX
# model, nothing leaves the Mac) or "off". `clara start --private/--cloud/--no-summary` overrides it per call.
SUMMARY = CONFIG["SUMMARY"]
SUMMARY_MODEL = CONFIG["SUMMARY_MODEL"]
# The Claude account for cloud summaries: a Claude Code config dir (CLAUDE_CONFIG_DIR). Empty: claude's default.
SUMMARY_CLAUDE_CONFIG_DIR = CONFIG["SUMMARY_CLAUDE_CONFIG_DIR"]
LOCAL_SUMMARY_MODEL = CONFIG["LOCAL_SUMMARY_MODEL"]
SUMMARY_PROMPT = """\
You are given the transcript of a work call, recorded and transcribed automatically. "Me" is the person who \
recorded the call; the summary is for them. Speech may be in English and European Portuguese, and the automatic \
transcription has errors: misheard words, garbled lines when people talk over each other. Lines are \
"**[mm:ss] Speaker** (lang): text".

Write three sections in English, in Markdown, and nothing else:

## Summary
5 to 8 bullets on what happened: the topics, what was decided, open questions. Skip small talk unless it led somewhere.

## Next steps
One `### <name>` heading per person who took on or was given something (use "Me" for the person who recorded \
the call), each with bullets: the action, then the timestamp in brackets, e.g. "Send the deck to the client \
[12:34]". Add a `### Unassigned` heading for actions nobody took. Only actions people actually agreed to or were \
asked to do, not ideas floated. If there are none, write "None."

## References
Things mentioned that Me may want to look up: books, films, series, websites, products, tools, talks, podcasts, \
papers, people worth following. One bullet each: **Name** (type) — who mentioned it [timestamp]: one line on why \
it came up. Correct an obviously misheard name only when you are sure (say "transcribed as X"). Never invent a \
URL: give a link only if one was said; otherwise nothing. Skip generic things everybody knows (Slack, GitHub) \
unless something specific was said about them. If there are none, write "None."

Stick to what is in the transcript. If something is unclear, say so instead of guessing.

Transcript:

"""

# Language choice per speaker (see choose_languages). Whisper calls most clips under 2 s
# English whatever was said, so they don't vote; longer chunks count more and more, in full
# from FULL_VOTE_SECONDS. Switching language costs SWITCH_COST (in log-probability).
MIN_VOTE_SECONDS = 2.0
FULL_VOTE_SECONDS = 6.0
SWITCH_COST = 1.5
MAX_CHUNK_SECONDS = 28     # keep chunks inside one Whisper window
MERGE_GAP_SECONDS = 1.5    # join consecutive lines from the same speaker/language
MAX_TURN_SECONDS = 60      # a longer monologue is cut into several timestamped lines
MAX_ATTEMPTS = 3           # automatic tries per session; `clara process` retries regardless
TRACKS = (("me.wav", "Me"), ("others.wav", "Others"))
MIXED = "Speaker 1"        # label of an imported recording's single track
AUDIO_EXTENSIONS = {".m4a", ".mp3", ".wav", ".aac", ".caf", ".flac", ".ogg", ".opus"}
# A date and time stamp in a file name, as phone recorders write it: "Voice 261110_100416".
NAME_STAMP = re.compile(r"(?<!\d)(\d{6}|\d{8})_(\d{6})(?!\d)")
MIN_PIECE_SECONDS = 0.5    # a speaker change that leaves less than this is not split off
MIN_VOICE_SIMILARITY = 0.7  # cosine similarity from which a speaker is taken to be a known voice

# Whisper was trained on subtitles and emits these on noise or near-silence.
# Credits never occur in a call, so they are dropped wherever they appear.
CREDIT_PHRASES = (
    "amara.org", "subtitles by", "subtitled by", "thanks for watching", "thank you for watching",
    "legendas pela comunidade", "legendado por", "obrigado por assistir", "obrigada por assistir",
)
# These are also things people really say, so they are dropped only when Whisper itself
# thinks the segment is probably not speech.
FILLER_PHRASES = {"you", "thank you", "thanks", "bye", "obrigado", "obrigada", "tchau"}
FILLER_NO_SPEECH_PROB = 0.5
MAX_COMPRESSION_RATIO = 2.4  # above this the text is a repetition loop (Whisper's own threshold)
# Real speech in calls scores above about -1.0; invented text ("Americans need it?" over noise)
# usually scores below -1.5.
MIN_AVG_LOGPROB = -1.5
# Sounds, not words: they only break up the transcript.
NON_WORDS = {"mm", "mmhmm", "mhm", "hmm", "hm", "uhhuh", "uh", "um", "ah", "eh", "oh", "hum", "uhum", "humhum"}
# A mic chunk this much quieter than the call audio at the same moment is leaked call
# audio or noise, not you speaking.
BLEED_RATIO = 0.15


@dataclass
class Line:
    start: float
    end: float
    speaker: str
    lang: str
    text: str


def log(msg: str) -> None:
    print(f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {msg}", flush=True)


def notify(msg: str) -> None:
    # The message goes in as an argument, never into the script text: a quote would end the
    # AppleScript string, and a crafted title (an imported file's name) would run as code.
    subprocess.run(["osascript", "-e", "on run argv", "-e", 'display notification (item 1 of argv) with title "Clara"',
                    "-e", "end run", msg], capture_output=True)


def load_audio(path: Path) -> np.ndarray:
    # Decode through ffmpeg so a WAV with an unfinalised header (crash) still loads.
    out = subprocess.run(
        ["ffmpeg", "-nostdin", "-v", "error", "-i", str(path), "-f", "s16le", "-ac", "1", "-ar", str(SR), "-"],
        capture_output=True, check=True,
    ).stdout
    return np.frombuffer(out, np.int16).astype(np.float32) / 32768.0


_vad = None


def speech_chunks(audio: np.ndarray) -> list[tuple[float, float]]:
    global _vad
    import torch
    from silero_vad import get_speech_timestamps, load_silero_vad

    if _vad is None:
        _vad = load_silero_vad()
    stamps = get_speech_timestamps(
        torch.from_numpy(audio), _vad, sampling_rate=SR,
        min_silence_duration_ms=300, speech_pad_ms=200,
        max_speech_duration_s=MAX_CHUNK_SECONDS,
    )
    chunks: list[list[float]] = []
    for t in stamps:
        s, e = t["start"] / SR, t["end"] / SR
        if chunks and s - chunks[-1][1] <= 0.6 and e - chunks[-1][0] <= MAX_CHUNK_SECONDS:
            chunks[-1][1] = e
        else:
            chunks.append([s, e])
    return [(s, e) for s, e in chunks]


def language_probs(audio: np.ndarray) -> dict[str, float]:
    """Whisper's language probabilities for one chunk, limited to LANGS and renormalised."""
    import mlx.core as mx
    from mlx_whisper.audio import N_FRAMES, N_SAMPLES, log_mel_spectrogram, pad_or_trim
    from mlx_whisper.transcribe import ModelHolder

    # Same holder and dtype as mlx_whisper.transcribe(), so the model is loaded only once.
    model = ModelHolder.get_model(MODEL, mx.float16)
    mel = log_mel_spectrogram(audio, n_mels=model.dims.n_mels, padding=N_SAMPLES)
    _, probs = model.detect_language(pad_or_trim(mel, N_FRAMES, axis=-2).astype(mx.float16))
    allowed = {lang: probs.get(lang, 0.0) for lang in LANGS}
    total = sum(allowed.values())
    if total <= 0:
        return {lang: 1 / len(LANGS) for lang in LANGS}
    return {lang: p / total for lang, p in allowed.items()}


def vote(dur: float, probs: dict[str, float], lang: str) -> float:
    """How strongly a chunk speaks for a language: its log-probability, weighted by length.
    The weight grows with the square of the length, so many short clips can't add up to
    one clear sentence."""
    if dur < MIN_VOTE_SECONDS:
        return 0.0
    return min(1.0, dur / FULL_VOTE_SECONDS) ** 2 * float(np.log(max(probs.get(lang, 0.0), 1e-6)))


def main_language(chunks: list[tuple[float, dict[str, float]]]) -> str:
    langs = list(chunks[0][1])
    # Ties (nothing long enough to vote) go to the first of LANGS, as listed in the config.
    return max(langs, key=lambda l: (sum(vote(d, p, l) for d, p in chunks), -langs.index(l)))


def choose_languages(chunks: list[tuple[float, dict[str, float]]], main: str | None = None) -> list[str]:
    """Pick a language for each of one speaker's chunks, given (duration, probabilities).

    Whisper's detection is unreliable on short clips and leans towards English, so chunks
    are not decided one by one. A Viterbi pass finds the language sequence with the best
    total score, where a chunk's log-probability is weighted by its length and every switch
    costs SWITCH_COST. People mostly keep speaking one language, so a one-second "okay"
    can't flip it, while one clear sentence of 5 s or more in the other language can.
    The sequence is taken to start and end in `main` (by default this speaker's main
    language), so a stray stretch at either end costs two switches, like one in the middle.
    """
    if not chunks:
        return []
    langs = list(chunks[0][1])
    main = main or main_language(chunks)
    edge = {l: 0.0 if l == main else -SWITCH_COST for l in langs}
    score = dict(edge)
    back: list[dict[str, str]] = []
    for dur, probs in chunks:
        step, new = {}, {}
        for l in langs:
            prev = max(langs, key=lambda p: score[p] - (SWITCH_COST if p != l else 0.0))
            step[l] = prev
            new[l] = score[prev] - (SWITCH_COST if prev != l else 0.0) + vote(dur, probs, l)
        back.append(step)
        score = new
    path = [max(langs, key=lambda l: score[l] + edge[l])]
    for step in reversed(back[1:]):
        path.append(step[path[-1]])
    return path[::-1]


def transcribe_chunk(audio: np.ndarray, lang: str) -> dict:
    import mlx_whisper

    return mlx_whisper.transcribe(audio, language=lang, path_or_hf_repo=MODEL,
                                  condition_on_previous_text=False, initial_prompt=PROMPT, verbose=None)


def is_hallucination(seg: dict) -> bool:
    text = seg["text"].lower()
    if any(p in text for p in CREDIT_PHRASES):
        return True
    if seg.get("compression_ratio", 0.0) > MAX_COMPRESSION_RATIO:
        return True
    if seg.get("avg_logprob", 0.0) < MIN_AVG_LOGPROB:
        return True
    bare = re.sub(r"[^\w\s]", "", text).strip()
    if not bare:  # empty or punctuation only
        return False
    if all(w.replace("-", "") in NON_WORDS for w in re.sub(r"[^\w\s-]", "", text).split()):
        return True
    return bare in FILLER_PHRASES and seg.get("no_speech_prob", 0.0) > FILLER_NO_SPEECH_PROB


def diarize(audio: np.ndarray) -> tuple[list[tuple[float, float, str]], dict[str, np.ndarray]]:
    """Who spoke when on one track, as sorted, non-overlapping (start, end, label) turns,
    plus a voice embedding per label."""
    import torch
    from pyannote.audio import Pipeline

    pipeline = Pipeline.from_pretrained(DIARIZATION_MODEL)
    pipeline.to(torch.device("mps" if torch.backends.mps.is_available() else "cpu"))
    out = pipeline({"waveform": torch.from_numpy(audio)[None], "sample_rate": SR})
    # The exclusive version gives one speaker at a time, which is what a transcript needs.
    turns = sorted((t.start, t.end, label)
                   for t, _, label in out.exclusive_speaker_diarization.itertracks(yield_label=True))
    labels = out.speaker_diarization.labels()
    embs = out.speaker_embeddings if out.speaker_embeddings is not None else np.zeros((0, 0))
    voices = {lab: embs[i] for i, lab in enumerate(labels) if i < len(embs) and np.any(embs[i])}
    return turns, voices


def split_by_speaker(chunks: list[tuple[float, float]],
                     turns: list[tuple[float, float, str]]) -> list[tuple[float, float, str]]:
    """Cut VAD chunks where the diarization turns change speaker.

    Audio no turn covers goes to the preceding speaker in the chunk (or the nearest turn),
    and pieces shorter than MIN_PIECE_SECONDS are joined to a neighbour.
    """
    out: list[tuple[float, float, str]] = []
    for s, e in chunks:
        inside = [(max(a, s), min(b, e), lab) for a, b, lab in turns if b > s and a < e]
        if not inside:
            if turns:
                nearest = min(turns, key=lambda t: min(abs(t[0] - e), abs(t[1] - s)))
                out.append((s, e, nearest[2]))
            continue
        pieces: list[list] = []
        for i, (ps, _, lab) in enumerate(inside):
            start = s if i == 0 else ps
            end = inside[i + 1][0] if i + 1 < len(inside) else e
            if pieces and pieces[-1][2] == lab:
                pieces[-1][1] = end
            else:
                pieces.append([start, end, lab])
        i = 0
        while len(pieces) > 1 and i < len(pieces):
            if pieces[i][1] - pieces[i][0] >= MIN_PIECE_SECONDS:
                i += 1
                continue
            # Join a too-short piece to its longer neighbour.
            j = i - 1 if i == len(pieces) - 1 or (
                i > 0 and pieces[i - 1][1] - pieces[i - 1][0] >= pieces[i + 1][1] - pieces[i + 1][0]) else i + 1
            lo, hi = min(i, j), max(i, j)
            pieces[lo:hi + 1] = [[pieces[lo][0], pieces[hi][1], pieces[j][2]]]
            i = 0
        out += [(a, b, lab) for a, b, lab in pieces]
    return out


def name_speakers(pieces: list[tuple[float, float, str]], base: str) -> list[tuple[float, float, str]]:
    """Rename diarization labels to "Speaker 1", "Speaker 2"… in order of first appearance.
    With a single speaker, the track's own label is kept."""
    order = list(dict.fromkeys(lab for _, _, lab in pieces))
    if len(order) <= 1:
        return [(a, b, base) for a, b, _ in pieces]
    names = {lab: f"Speaker {i}" for i, lab in enumerate(order, 1)}
    return [(a, b, names[lab]) for a, b, lab in pieces]


def similarity(a: np.ndarray, b: np.ndarray) -> float:
    na, nb = np.linalg.norm(a), np.linalg.norm(b)
    return float(a @ b / (na * nb)) if na and nb else 0.0


def recognize(voices: dict[str, np.ndarray], library: dict[str, list[np.ndarray]]) -> dict[str, str]:
    """Match a call's speakers to known voices: {speaker label: name}.

    A speaker is compared with every saved sample of a person and scores the best one.
    The closest pairs are matched first, and each name is given to one speaker at most.
    """
    pairs = sorted(((max(similarity(v, s) for s in samples), label, name)
                    for label, v in voices.items() for name, samples in library.items() if samples),
                   reverse=True)
    found: dict[str, str] = {}
    for score, label, name in pairs:
        if score >= MIN_VOICE_SIMILARITY and label not in found and name not in found.values():
            found[label] = name
    return found


def load_library() -> dict[str, list[np.ndarray]]:
    """voices.json: {name: [{"call": transcript name, "voice": [floats]}, …]}."""
    try:
        raw = json.loads(VOICES_FILE.read_text())
    except (OSError, ValueError):
        return {}
    return {name: [np.array(s["voice"], dtype=np.float32) for s in samples] for name, samples in raw.items()}


def rms(audio: np.ndarray) -> float:
    return float(np.sqrt(np.mean(audio ** 2))) if len(audio) else 0.0


def is_bleed(own: np.ndarray, call: np.ndarray) -> bool:
    return rms(own) < BLEED_RATIO * rms(call)


def transcribe_track(audio: np.ndarray, speaker: str, separate_speakers: bool = False,
                     call_audio: np.ndarray | None = None
                     ) -> tuple[list[Line], list[str], dict[str, np.ndarray]]:
    """With call_audio (the other track), chunks that are only leaked call audio are skipped.
    Returns the lines, warnings, and the voice of each separated speaker by final label."""
    warnings: list[str] = []
    voices: dict[str, np.ndarray] = {}
    peak = float(np.abs(audio).max()) if len(audio) else 0.0
    chunks = speech_chunks(audio) if peak > 1e-3 else []
    if call_audio is not None:
        kept = [(s, e) for s, e in chunks
                if not is_bleed(audio[int(s * SR):int(e * SR)], call_audio[int(s * SR):int(e * SR)])]
        if len(kept) < len(chunks):
            log(f"  {speaker}: skipped {len(chunks) - len(kept)} chunk(s) of leaked call audio")
        chunks = kept
    pieces = [(s, e, speaker) for s, e in chunks]
    if separate_speakers and chunks:
        t0 = time.time()
        try:
            turns, raw_voices = diarize(audio)
            split = split_by_speaker(chunks, turns)
            pieces = name_speakers(split, speaker)
            label = {raw: new for (_, _, raw), (_, _, new) in zip(split, pieces)}
            voices = {label[raw]: v for raw, v in raw_voices.items() if raw in label}
            known = recognize(voices, load_library())
            pieces = [(a, b, known.get(lab, lab)) for a, b, lab in pieces]
            voices = {known.get(lab, lab): v for lab, v in voices.items()}
            n = len({lab for _, _, lab in pieces})
            log(f"  {speaker}: {n} speaker(s) found in {time.time() - t0:.0f}s"
                + (f", recognised: {', '.join(sorted(known.values()))}" if known else ""))
        except Exception as exc:  # optional step: keep the track's own label rather than fail the call
            log(f"  {speaker}: speaker separation failed: {exc!r}")
            pieces, voices = [(s, e, speaker) for s, e in chunks], {}
            where = "in the recording" if speaker == MIXED else f"on the {speaker.lower()} track"
            warnings.append(f"Speakers {where} were not separated ({type(exc).__name__}).")

    # Detect first, decide per speaker over the whole call, then transcribe.
    if len(LANGS) == 1:
        langs = [LANGS[0]] * len(pieces)
    else:
        scored = [(e - s, language_probs(audio[int(s * SR):int(e * SR)])) for s, e, _ in pieces]
        # Anchored in the track's main language: someone who only says short things
        # ("ok", "sim") gives too little evidence to settle a language on their own.
        main = main_language(scored) if scored else None
        langs = [""] * len(pieces)
        for who in {lab for _, _, lab in pieces}:
            idx = [i for i, p in enumerate(pieces) if p[2] == who]
            for i, lang in zip(idx, choose_languages([scored[i] for i in idx], main)):
                langs[i] = lang

    lines: list[Line] = []
    dropped = 0
    for i, ((s, e, who), lang) in enumerate(zip(pieces, langs), 1):
        r = transcribe_chunk(audio[int(s * SR):int(e * SR)], lang)
        for seg in r.get("segments", []):
            if not re.search(r"\w", seg["text"]):
                continue
            if is_hallucination(seg):
                dropped += 1
                log(f"  {who}: dropped likely hallucination at {ts(s + seg['start'])}: {seg['text'].strip()!r}")
                continue
            lines.append(Line(s + seg["start"], s + seg["end"], who, lang, seg["text"].strip()))
        if i % 25 == 0:
            log(f"  {speaker}: {i}/{len(pieces)} chunks")
    if dropped:
        log(f"  {speaker}: dropped {dropped} likely hallucinated segment(s)")
    return lines, warnings, voices


def merge(lines: list[Line]) -> list[Line]:
    """Join each speaker's lines into turns, then order the turns by when they start.

    Turns are built per speaker, ignoring the others, so an "okay" from someone else
    no longer cuts a sentence in two: it is placed after the turn it interrupted.
    """
    turns: list[Line] = []
    last: dict[str, Line] = {}
    for ln in sorted(lines, key=lambda l: l.start):
        prev = last.get(ln.speaker)
        if (prev and prev.lang == ln.lang and ln.start - prev.end <= MERGE_GAP_SECONDS
                and ln.start - prev.start < MAX_TURN_SECONDS):
            prev.text += " " + ln.text
            prev.end = max(prev.end, ln.end)
        else:
            last[ln.speaker] = Line(**vars(ln))
            turns.append(last[ln.speaker])
    return sorted(turns, key=lambda l: l.start)


def ts(sec: float) -> str:
    sec = int(sec)
    h, m, s = sec // 3600, sec % 3600 // 60, sec % 60
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


def read(p: Path, default: str = "") -> str:
    return p.read_text().strip() if p.exists() else default


def session_tracks(session: Path) -> list[tuple[Path, str]]:
    """(file, label) of each track: an imported recording alone, otherwise me.wav and others.wav."""
    mixed = sorted(session.glob("mixed.*"))
    if mixed:
        return [(mixed[0], MIXED)]
    return [(session / fname, speaker) for fname, speaker in TRACKS]


def track_warning(speaker: str, missing: bool, silent: bool) -> str | None:
    if speaker == MIXED:  # an imported file: there's no mic or routing to check
        return "The recording was silent." if missing or silent else None
    if missing:
        return f"No {speaker.lower()} track was recorded."
    if silent:
        hint = (" — check the system output was the Multi-Output Device" if speaker == "Others"
                else " — check the input device and microphone permission")
        return f"The {speaker.lower()} track was silent{hint}."
    return None


def process_session(session: Path) -> Path:
    t0 = time.time()
    log(f"Processing {session.name}")
    title = read(session / "title", session.name)
    started = int(read(session / "started", "0") or 0)

    all_lines: list[Line] = []
    warnings: list[str] = []
    duration = 0.0
    audio: dict[str, np.ndarray] = {}
    for path, speaker in session_tracks(session):
        missing = not path.exists() or path.stat().st_size < 1024
        if not missing:
            audio[speaker] = load_audio(path)
            duration = max(duration, len(audio[speaker]) / SR)
        silent = not missing and (not len(audio[speaker]) or float(np.abs(audio[speaker]).max()) <= 1e-3)
        if w := track_warning(speaker, missing, silent):
            warnings.append(w)
    voices: dict[str, np.ndarray] = {}
    for speaker, track in audio.items():
        lines, track_warnings, track_voices = transcribe_track(
            track, speaker, separate_speakers=DIARIZE and speaker in ("Others", MIXED),
            call_audio=audio.get("Others") if speaker == "Me" else None)
        warnings += track_warnings
        voices.update(track_voices)
        all_lines.extend(lines)

    lines = merge(all_lines)
    langs = sorted({l.lang for l in lines})
    when = datetime.fromtimestamp(started) if started else datetime.now()

    md = [f"# {title}", "",
          f"{when:%Y-%m-%d %H:%M} · {round(duration / 60)} min · languages: {', '.join(langs) or '—'}", ""]
    md += [f"> ⚠️ {w}" for w in warnings] + ([""] if warnings else [])
    md += [f"**[{ts(l.start)}] {l.speaker}** ({l.lang}): {l.text}  " for l in lines]
    if not lines:
        md.append("_No speech detected._")

    out = CALLS_DIR / f"{session.name}.md"
    n = 2
    while out.exists():
        out = CALLS_DIR / f"{session.name}-{n}.md"
        n += 1
    unnamed = sorted({l.speaker for l in lines if l.speaker.startswith("Speaker ")})
    if unnamed:
        md[4:4] = [f'> To name a speaker (and recognise them next time): clara name {out.stem} "{unnamed[0]}" "Their Name"', ""]
    mode = read(session / "summary", SUMMARY)  # chosen at `clara start`
    # Prepended last so the index above stays right. Kept in the transcript because .raw/ may be deleted.
    md[0:0] = ["---", f"summary: {mode}", "---"]
    tmp = out.with_suffix(".md.tmp")
    tmp.write_text("\n".join(md) + "\n")
    tmp.rename(out)
    if voices:
        save_call_voices(out.stem, voices)

    if KEEP_AUDIO:
        (session / "done").rename(session / "transcribed")
        for marker in ("failed", "attempts"):
            (session / marker).unlink(missing_ok=True)
    else:
        shutil.rmtree(session)
    log(f"Wrote {out.name} ({len(lines)} lines) in {time.time() - t0:.0f}s")

    if mode in ("cloud", "local") and lines:
        t0 = time.time()
        try:  # optional step: a failed summary never costs the transcript
            log(f"Wrote {summarize(out, mode).name} ({mode}) in {time.time() - t0:.0f}s")
        except Exception as exc:
            log(f"  summary failed: {exc!r}")
            notify(f"Summary failed (retry with: clara summarize {out.stem})")
    return out


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data))
    tmp.rename(path)


def save_call_voices(call: str, voices: dict[str, np.ndarray]) -> None:
    write_json(SPEAKERS_DIR / f"{call}.json", {lab: v.tolist() for lab, v in voices.items()})


def name_speaker(call: str, label: str, name: str) -> int:
    """Rename a speaker in a transcript and save their voice under that name."""
    call = Path(call).name.removesuffix(".md")
    transcript = CALLS_DIR / f"{call}.md"
    if not transcript.exists():
        print(f"No transcript {transcript}")
        return 1
    text = transcript.read_text()
    tag = f"] {label}**"
    if tag not in text and label != name:
        print(f'No "{label}" in {transcript.name}')
        return 1
    transcript.write_text(text.replace(tag, f"] {name}**"))

    voices_path = SPEAKERS_DIR / f"{call}.json"
    try:
        voices = json.loads(voices_path.read_text())
    except (OSError, ValueError):
        voices = {}
    if label not in voices:
        print(f"Renamed {label} to {name}; no voice was saved for this call, so it won't be recognised from it.")
        return 0
    voice = voices.pop(label)
    voices[name] = voice
    write_json(voices_path, voices)

    try:
        library = json.loads(VOICES_FILE.read_text())
    except (OSError, ValueError):
        library = {}
    samples = library.setdefault(name, [])
    if not any(s["call"] == call and s["voice"] == voice for s in samples):
        samples.append({"call": call, "voice": voice})
    write_json(VOICES_FILE, library)
    done = "Saved the voice" if label == name else f"Renamed {label} to {name} and saved the voice"
    print(f"{done} ({len(samples)} sample(s) for {name}).")
    return 0


def list_voices() -> int:
    library = load_library()
    if not library:
        print('No known voices yet. Name a speaker with: clara name <call> "Speaker 1" "Their Name"')
    for name, samples in sorted(library.items()):
        print(f"{name}: {len(samples)} sample(s)")
    return 0


def ask_claude(prompt: str) -> str:
    """Claude through the claude CLI: no tools, no settings, hooks or MCP servers, nothing saved."""
    claude = shutil.which("claude") or str(Path.home() / ".local" / "bin" / "claude")
    env = os.environ | ({"CLAUDE_CONFIG_DIR": SUMMARY_CLAUDE_CONFIG_DIR} if SUMMARY_CLAUDE_CONFIG_DIR else {})
    r = subprocess.run([claude, "-p", "--model", SUMMARY_MODEL, "--tools", "", "--setting-sources", "",
                        "--strict-mcp-config", "--no-session-persistence"],
                       input=prompt, capture_output=True, text=True, timeout=900, cwd=CALLS_DIR, env=env)
    if r.returncode or not r.stdout.strip():
        raise RuntimeError(f"claude exited {r.returncode}: {(r.stderr or r.stdout).strip()[:300]}")
    return r.stdout.strip()


def ask_local(prompt: str) -> str:
    from mlx_lm import generate, load
    from mlx_lm.sample_utils import make_sampler

    model, tok = load(LOCAL_SUMMARY_MODEL)
    chat = tok.apply_chat_template([{"role": "user", "content": prompt}], add_generation_prompt=True)
    return generate(model, tok, chat, max_tokens=3000, sampler=make_sampler(temp=0.7, top_p=0.8)).strip()


def split_front_matter(text: str) -> tuple[dict[str, str], str]:
    """({key: value}, body) of a file starting with `---` lines; ({}, text) without a closing fence."""
    lines = text.split("\n")
    if lines[0] != "---" or "---" not in lines[1:]:
        return {}, text
    end = lines.index("---", 1)
    fields = {}
    for line in lines[1:end]:
        key, colon, value = line.partition(":")
        if colon:
            fields[key.strip()] = value.strip()
    return fields, "\n".join(lines[end + 1:])


def transcript_title(text: str, fallback: str) -> str:
    body = split_front_matter(text)[1]
    return body.splitlines()[0].removeprefix("# ") if body.strip() else fallback


def summary_path(transcript: Path) -> Path:
    return transcript.with_name(f"{transcript.stem}.summary.md")


def summary_lock():
    """Held while a summary is written, so two models never run together. Waits its turn."""
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    lock = open(RAW_DIR / ".summary.lock", "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        log("Waiting for another summary to finish")
        fcntl.flock(lock, fcntl.LOCK_EX)
    return lock


def summarize(transcript: Path, mode: str, overwrite: bool = True) -> Path | None:
    """Write <call>.summary.md next to the transcript. The transcript is not changed. Without
    `overwrite`, returns None if a summary appeared while this one waited its turn."""
    with summary_lock():
        out = summary_path(transcript)
        if not overwrite and out.exists():
            return None
        text = transcript.read_text()
        body = split_front_matter(text)[1]  # the front matter is Clara's, not the call's
        local = mode == "local"
        reply = (ask_local if local else ask_claude)(SUMMARY_PROMPT + body)
        title = transcript_title(text, transcript.stem)
        by = f"the local model {LOCAL_SUMMARY_MODEL.split('/')[-1]}" if local else SUMMARY_MODEL
        md = [f"# {title} — summary", "", f"Written by {by} from [the transcript]({transcript.name}).", ""]
        if local:
            md += ["> ⚠️ Local models can miss or invent actions: check against the transcript.", ""]
        tmp = out.with_suffix(".tmp")
        tmp.write_text("\n".join(md + [reply]) + "\n")
        tmp.rename(out)
        return out


def recorded_mode(transcript: Path) -> str | None:
    """How the call was recorded (cloud, local or off): front matter, then the raw session, else None."""
    modes = ("cloud", "local", "off")
    mode = split_front_matter(transcript.read_text())[0].get("summary")
    if mode in modes:
        return mode
    # The exact stem only: "-2" may be part of a real title, so it isn't stripped.
    mode = read(RAW_DIR / transcript.stem / "summary")
    return mode if mode in modes else None


CONSENT_REASONS = {
    "local": "This call was recorded as private.",
    "off": "This call was recorded with no summary.",
    None: "Clara doesn't know how this call was recorded.",
}


def resolve_call(call: str) -> tuple[Path | None, str | None]:
    """(the transcript CALL names, None), or (None, why not): a bare name or a path in CALLS_DIR."""
    name = Path(call).name.removesuffix(".md")
    if name.endswith(".summary"):
        return None, f"{name}.md is a summary: pick the transcript ({name.removesuffix('.summary')}.md)."
    if "/" in call and Path(call).expanduser().resolve().parent != CALLS_DIR.resolve():
        return None, f"Only transcripts in {CALLS_DIR} can be summarised."
    transcript = CALLS_DIR / f"{name}.md"
    if not transcript.exists():
        return None, f"No transcript {transcript}"
    return transcript, None


def cloud_consent(transcript: Path, ask: bool = True) -> tuple[bool, str | None]:
    """(True, None) if a cloud summary may be sent: the call was recorded cloud, or the user says
    yes when `ask` and there is a terminal. Otherwise (False, the recorded mode)."""
    recorded = recorded_mode(transcript)
    if recorded == "cloud":
        return True, None
    if ask and sys.stdin.isatty():
        if input(f"{CONSENT_REASONS[recorded]} Send it to Claude anyway? [y/N] ").strip().lower() in ("y", "yes"):
            return True, None
    return False, recorded


def summarize_call(call: str, mode: str, allow_cloud: bool = False, overwrite: bool = False,
                   background: bool = False, detached: bool = False, as_json: bool = False) -> int:
    """`clara summarize`. Exit 1: not a transcript, or (with --json) the model failed; 4: a summary
    exists; 3: no consent to send it. Every check runs before `background` hands the work to a
    detached copy of this script. The result is one outcome (ARCHITECTURE §4.4.2), printed as
    today's sentences, or with `as_json` as one JSON object with progress on stderr."""
    result = {"schema": 1, "outcome": None, "mode": mode, "call": None}

    def finish(rc: int, outcome: str, *lines: str, **fields) -> int:
        result.update(outcome=outcome, **fields)
        if as_json:
            print(json.dumps(result, ensure_ascii=False))
        else:
            for line in lines:
                (log if detached else print)(line)
        return rc

    def progress(line: str) -> None:
        if detached:
            log(line)
        else:
            print(line, file=sys.stderr) if as_json else print(line)

    transcript, why = resolve_call(call)
    if not transcript:
        return finish(1, "error", why, message=why)
    result["call"] = transcript.stem
    if not overwrite and summary_path(transcript).exists():
        return finish(4, "exists", f"{transcript.stem} already has a summary. To replace it, add --overwrite.")
    if mode == "cloud" and not allow_cloud:
        ok, recorded = cloud_consent(transcript, ask=not as_json)
        if not ok:
            reason = CONSENT_REASONS[recorded]
            lines = (("Nothing was sent.",) if sys.stdin.isatty() else
                     (f"{reason} Send it to Claude anyway?", "Nothing was sent. To send it, add --allow-cloud."))
            return finish(3, "consent_needed", *lines, reason=reason, recorded_mode=recorded)
    if background:
        RAW_DIR.mkdir(parents=True, exist_ok=True)
        args = [sys.executable, str(Path(__file__).resolve()), "--summarize", transcript.stem, mode,
                "--allow-cloud", "--detached"] + (["--overwrite"] if overwrite else [])
        with open(RAW_DIR / "process.log", "a") as logf:
            subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=logf, stderr=subprocess.STDOUT,
                             start_new_session=True)
        return finish(0, "started", f"Summarizing {transcript.name} ({mode}) in the background; "
                                    "a notification will say when it's done.")

    title = transcript_title(transcript.read_text(), transcript.stem)
    progress(f"Summarizing {transcript.name} ({mode})…")
    try:
        out = summarize(transcript, mode, overwrite)
    except Exception as exc:
        if detached:
            log(f"  summary failed: {exc!r}")
            notify(f"Summary failed: {title} (see process.log)")
            return 1
        if not as_json:
            raise
        return finish(1, "error", message=f"summary failed: {exc}" if str(exc) else f"summary failed: {exc!r}")
    if out is None:  # another run wrote it while this one waited for the lock
        if detached:
            notify(f"Summary already exists: {title}")
        return finish(4, "exists", f"{transcript.stem} already has a summary; left unchanged.")
    if detached:
        notify(f"Summary written: {title}")
    return finish(0, "written", f"Wrote {out}", summary=str(out))


def import_start_time(path: Path, duration: float, creation_time: str | None, mtime: float) -> int:
    """When an imported recording started, in epoch seconds.

    The stamp in the file name (local time) comes first: one phone file's embedded date
    disagrees with its name. The embedded creation time (UTC) and the modified time both
    mark the end of the recording, so the duration is taken off them.
    """
    m = NAME_STAMP.search(path.stem)
    if m:
        day, clock = m.groups()
        try:
            fmt = ("%y%m%d" if len(day) == 6 else "%Y%m%d") + "%H%M%S"
            return int(datetime.strptime(day + clock, fmt).timestamp())
        except ValueError:
            pass
    if creation_time:
        try:
            end = datetime.fromisoformat(creation_time)
            end = end if end.tzinfo else end.replace(tzinfo=timezone.utc)
            if end.year > 1970:  # some recorders leave the field at zero
                return int(end.timestamp() - duration)
        except ValueError:
            pass
    return int(mtime - duration)


def slugify(title: str) -> str:
    # Same rule as `clara start`: lowercase, every run of other characters becomes one "-".
    return re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")


def session_name(started: int, title: str) -> str:
    """A free session name, as `clara start` makes it: YYYY-MM-DD_HHMM_<slug>, then -2, -3…"""
    base = f"{datetime.fromtimestamp(started):%Y-%m-%d_%H%M}_{slugify(title) or 'call'}"
    name, n = base, 2
    while (RAW_DIR / name).exists():
        name, n = f"{base}-{n}", n + 1
    return name


def probe(path: Path) -> dict | None:
    """Duration and embedded creation time of an audio file, or None if it has no audio."""
    r = subprocess.run(["ffprobe", "-v", "error", "-of", "json", "-show_entries",
                        "stream=codec_type:format=duration:format_tags=creation_time", str(path)],
                       capture_output=True, text=True)
    try:
        info = json.loads(r.stdout or "{}") if r.returncode == 0 else {}
    except ValueError:
        info = {}
    if not any(s.get("codec_type") == "audio" for s in info.get("streams", [])):
        return None
    fmt = info.get("format", {})
    try:
        duration = float(fmt.get("duration") or 0)
    except ValueError:
        duration = 0.0
    return {"duration": duration, "creation_time": (fmt.get("tags") or {}).get("creation_time")}


def sha256(path: Path) -> str:
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def read_ledger() -> dict[str, str]:
    """imported.tsv: one `sha256<TAB>session<TAB>original path` line per imported file."""
    try:
        rows = (RAW_DIR / "imported.tsv").read_text().splitlines()
    except OSError:
        return {}
    return {cols[0]: cols[1] for cols in (r.split("\t") for r in rows) if len(cols) >= 2}


def expand_import_paths(paths: list[Path]) -> list[Path]:
    """Files as given; a folder gives its non-hidden audio files, not recursively."""
    files: list[Path] = []
    for p in paths:
        p = Path(p).expanduser()
        if p.is_dir():
            files += sorted(f for f in p.iterdir() if f.is_file() and not f.name.startswith(".")
                            and f.suffix.lower() in AUDIO_EXTENSIONS)
        else:
            files.append(p)
    return files


def import_file(src: Path, mode: str, ledger: dict[str, str]) -> tuple[str, str]:
    """Copy one recording into a new pending session: (outcome, detail).
    Outcomes: imported (detail: session), already (session), not-audio, missing, failed (error)."""
    if not src.is_file():
        return "missing", ""
    info = probe(src)
    if info is None:
        return "not-audio", ""
    digest = sha256(src)  # by content, so a moved or renamed file is still recognised
    if digest in ledger:
        return "already", ledger[digest]
    started = import_start_time(src, info["duration"], info["creation_time"], src.stat().st_mtime)
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    session = RAW_DIR / session_name(started, src.stem)
    session.mkdir()
    try:
        # Copied, never moved: the original stays where the user keeps it.
        shutil.copyfile(src, session / f"mixed{src.suffix.lower() or '.audio'}")
        (session / "title").write_text(src.stem + "\n")
        (session / "summary").write_text(mode + "\n")
        (session / "started").write_text(f"{started}\n")
        (session / "done").touch()  # last: only now can processing pick it up
    except BaseException:
        shutil.rmtree(session, ignore_errors=True)
        raise
    # After `done`: a crash in between imports the file again next time rather than losing it.
    with open(RAW_DIR / "imported.tsv", "a") as f:
        f.write(f"{digest}\t{session.name}\t{str(src.resolve()).replace(chr(10), ' ')}\n")
    ledger[digest] = session.name
    return "imported", session.name


def import_files(paths: list[Path], mode: str) -> list[tuple[Path, str, str]]:
    """Import every recording in `paths`: (file, outcome, detail) for each, in order."""
    ledger = read_ledger()
    results = []
    for src in expand_import_paths(paths):
        try:
            outcome, detail = import_file(src, mode, ledger)
        except Exception as exc:
            outcome, detail = "failed", f"{type(exc).__name__}: {exc}"
        results.append((src, outcome, detail))
    return results


def import_main(paths: list[Path], mode: str) -> int:
    if not paths:
        print("Usage: clara import [--private|--cloud|--no-summary] FILE_OR_FOLDER…")
        return 1
    if not shutil.which("ffprobe"):
        print("ffprobe not found — brew install ffmpeg")
        return 1
    results = import_files(paths, mode)
    lines = {"imported": "Imported {name} → {detail}", "already": "Already imported: {name} (→ {detail})",
             "not-audio": "Not audio, skipped: {path}", "missing": "Not found: {path}",
             "failed": "Failed: {path}: {detail}"}
    for src, outcome, detail in results:
        print(lines[outcome].format(name=src.name, path=src, detail=detail))
    imported = sum(o == "imported" for _, o, _ in results)
    if not results:
        print("No recordings found.")
    print(f"Imported {imported}, skipped {len(results) - imported}")
    return 1 if not results or any(o not in ("imported", "already") for _, o, _ in results) else 0


def recording_in_progress() -> bool:
    """True while `clara start`'s recorder is alive: .current names a session whose record.pid runs."""
    try:
        session = Path((RAW_DIR / ".current").read_text().strip())
        pid = int((session / "record.pid").read_text())
    except (OSError, ValueError):
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def attempts(session: Path) -> int:
    try:
        return int(read(session / "attempts", "0"))
    except ValueError:
        return 0


def pending(retry_failed: bool = False) -> list[Path]:
    if not RAW_DIR.exists():
        return []
    sessions = sorted(p for p in RAW_DIR.iterdir() if p.is_dir() and (p / "done").exists())
    return sessions if retry_failed else [s for s in sessions if attempts(s) < MAX_ATTEMPTS]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pending", action="store_true", help="process every finished recording")
    ap.add_argument("--retry-failed", action="store_true",
                    help=f"with --pending, include recordings that already failed {MAX_ATTEMPTS} times")
    ap.add_argument("--warmup", action="store_true", help="download/load the models once")
    ap.add_argument("--name", nargs=3, metavar=("CALL", "SPEAKER", "NAME"),
                    help="rename a speaker in a transcript and remember their voice")
    ap.add_argument("--voices", action="store_true", help="list the known voices")
    ap.add_argument("--summarize", nargs=2, metavar=("CALL", "MODE"),
                    help="(re)write a transcript's summary; MODE: cloud or local")
    ap.add_argument("--allow-cloud", action="store_true",
                    help="with --summarize, send a call that wasn't recorded for a cloud summary")
    ap.add_argument("--overwrite", action="store_true", help="with --summarize, replace an existing summary")
    ap.add_argument("--background", action="store_true",
                    help="with --summarize, check now, then write the summary in a detached process")
    ap.add_argument("--detached", action="store_true", help=argparse.SUPPRESS)  # the --background child
    ap.add_argument("--json", action="store_true",
                    help="with --summarize, print one JSON outcome and never ask a question")
    ap.add_argument("--import", dest="import_", action="store_true",
                    help="turn the audio files or folders given as PATHs into pending sessions (copied)")
    ap.add_argument("--summary", choices=("cloud", "local", "off"), default=SUMMARY,
                    help="with --import, the summary mode of the new sessions")
    ap.add_argument("sessions", nargs="*", type=Path, metavar="PATH")
    args = ap.parse_args()

    if args.import_:
        return import_main(args.sessions, args.summary)
    if args.name:
        return name_speaker(*args.name)
    if args.summarize:
        return summarize_call(*args.summarize, allow_cloud=args.allow_cloud, overwrite=args.overwrite,
                              background=args.background, detached=args.detached, as_json=args.json)
    if args.voices:
        return list_voices()

    if args.warmup:
        import mlx_whisper
        mlx_whisper.transcribe(np.zeros(SR, dtype=np.float32), path_or_hf_repo=MODEL, language="en", verbose=None)
        speech_chunks(np.zeros(SR, dtype=np.float32))
        if DIARIZE:
            try:
                diarize(np.zeros(SR, dtype=np.float32))
            except Exception as exc:
                print(f"Speaker model not downloaded ({type(exc).__name__}). Accept its terms at "
                      f"https://huggingface.co/{DIARIZATION_MODEL}, run: hf auth login, then this again.")
                return 1
        print("Models ready.")
        return 0

    lock = take_processing_lock()
    if lock is None:
        log("Another transcription run is active; it will pick this up.")
        return 0

    return process_all(args.sessions, args.retry_failed)


def take_processing_lock():
    """The run's exclusive lock on .raw/.lock, holding this process's pid so `clara status` can
    tell a run is active (ARCHITECTURE §5.1). Opened without truncating: a run that finds the lock
    taken must not wipe the holder's pid. None if another run holds it."""
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    lock = open(RAW_DIR / ".lock", "a")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        lock.close()
        return None
    lock.truncate(0)
    lock.write(f"{os.getpid()}\n")
    lock.flush()
    return lock


def process_all(sessions: list[Path], retry_failed: bool = False) -> int:
    """Transcribe the given sessions, or everything pending until nothing is left. Stops
    before the next session while a call is being recorded: the run `clara stop` starts
    picks the rest up, so transcription never competes with a live call."""
    failed = 0
    done_paths: set[Path] = set()
    while True:
        todo = [s for s in (sessions or pending(retry_failed)) if s not in done_paths]
        if not todo:
            break
        for session in todo:
            if recording_in_progress():
                log("A call is being recorded; the rest will be transcribed after it.")
                return 1 if failed else 0
            done_paths.add(session)
            # Counted before the work starts, so a hard crash (OOM, kill) uses up a try too.
            tries = attempts(session) + 1
            (session / "attempts").write_text(f"{tries}\n")
            try:
                out = process_session(session)
                notify(f"Transcript ready: {out.name}")
            except Exception as exc:  # keep the audio so it can be retried with `clara process`
                failed += 1
                (session / "failed").write_text(repr(exc))
                log(f"FAILED {session.name}: {exc!r}")
                if tries >= MAX_ATTEMPTS:
                    notify(f"Transcription failed {tries} times, giving up: {session.name}")
                else:
                    notify(f"Transcription failed: {session.name}")
        if sessions:
            break
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
