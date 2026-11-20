# Adopt OpenSpec (reverse-engineered baseline)

**Status:** done (baseline complete, follow-ups open)

## Problem

Clara's behaviour is described in prose (ARCHITECTURE.md, README.md, HOW-IT-WORKS.md) and in the code itself. We want to use [OpenSpec](https://github.com/Fission-AI/OpenSpec) for future work. OpenSpec changes are written as deltas against existing specs, so first we need a baseline: specs for what Clara does today, worked out from the code.

## Findings

- OpenSpec CLI installed: 1.15.0 (`~/.local/bin/openspec`). The latest is 1.16.0. Pin whichever version runs `init` and record it here.
- A trial `openspec init --tools claude` in a scratch dir creates `openspec/config.yaml` (`schema: spec-driven`), `openspec/specs/`, `openspec/changes/archive/`, `.claude/commands/opsx/*` and `.claude/skills/openspec-*`. It does **not** touch CLAUDE.md, so we edit CLAUDE.md by hand.
- Spec format: `# <cap>`, `## Purpose`, `## Requirements`, `### Requirement: <name>` (SHALL), `#### Scenario: <name>` with `- **WHEN** / **THEN**`.
- `openspec validate --specs --strict` is the gate.
- Size: about 1,100 lines of code (`clara` 286, `record.py` 75, `transcribe.py` 718, `clara-menu.sh`), with 314 lines of tests. That's small enough to do in one pass without fanning out work to subagents.

## Plan

### 1. Rules for the reverse-engineering

- **Source-of-truth order:** code (`clara`, `clara-menu.sh`, `record.py`, `transcribe.py`, `install.sh`) → `tests/test_transcribe.py` → ARCHITECTURE.md → README / HOW-IT-WORKS. If two disagree, the code wins.
- **Spec only what you can observe:** files written, session state transitions, CLI output and exit codes, the shape of the Markdown, config keys and their defaults, and thresholds a user would notice. Leave out internal function structure.
- **Don't improve anything during the baseline.** If code and docs disagree, or the behaviour looks wrong, spec what the code does and log the issue under *Gaps* below. Each gap later becomes either a docs fix or the first real OpenSpec change.
- **Lessons already paid for** become requirements only in a form you can observe, e.g. "me.wav and others.wav durations match within X". The *why* stays in ARCHITECTURE.md.
- **Privacy:** nothing from `~/Calls`, `.raw/` or `process.log` goes into a spec, not even as an example. Use made-up examples.

### 2. Capabilities (`openspec/specs/<cap>/spec.md`)

| Capability | Covers | Main sources |
|---|---|---|
| `recording` | start/stop, two tracks, session folder, state machine, SIGTERM stop, silence check | `clara`, `record.py`, ARCH §4.2–4.5 |
| `audio-setup` | `devices`, `doctor`, the expected Multi-Output routing | `clara`, ARCH §4.1, README §2 |
| `menu-bar` | start/stop and summary-mode submenu | `clara-menu.sh`, ARCH §4.4.1 |
| `processing` | `process` entry points, queueing, process.log, failure handling | `clara`, `transcribe.py`, ARCH §5.1, §5.8 |
| `transcription` | per-track VAD → Whisper | ARCH §5.2 |
| `diarization` | splitting the call track into speakers | ARCH §5.3 |
| `known-voices` | `voices`, `name`, matching against voices.json | ARCH §5.4, README "Names" |
| `language-decision` | choosing EN/PT per segment | ARCH §5.5 |
| `hallucination-filter` | dropping Whisper noise output | ARCH §5.6 |
| `transcript-output` | merge, Markdown layout, file naming | ARCH §5.7 |
| `summary` | `summarize`, modes, `--no-summary` | ARCH §5.9, README "Summaries" |
| `configuration` | config file, keys, defaults, XDG | ARCH §6, `clara` header |
| `installation` | install.sh, `~/.local/share/clara` copy, venv | `install.sh`, README §1 |

There are 13 capabilities. If a spec ends up with fewer than about three requirements, merge it into its neighbour (likely candidates: `audio-setup` into `recording`, `diarization` into `known-voices`).

### 3. Order of work

1. **Batch 1, the capabilities the tests cover:** `language-decision`, `hallucination-filter` and `transcript-output`. The existing unit tests already work as WHEN/THEN scenarios, so this batch checks the method.
2. **Batch 2, the rest of the pipeline:** `transcription`, `diarization`, `known-voices`, `summary` and `processing`.
3. **Batch 3, the capabilities with no tests:** `recording`, `audio-setup`, `menu-bar`, `configuration` and `installation`.

After each batch, run `openspec validate --specs --strict` and have the user review it before starting the next.

### 4. Bootstrap mechanism

Write straight into `openspec/specs/`. There is no spec yet for a delta to apply to, so the change → archive workflow adds nothing here. The alternative was one big `baseline` change that gets archived at the end; we skipped it because it is the same content plus an archive step.

### 5. Verification map

Each requirement gets one tag: **unit** (a named test in `tests/test_transcribe.py`), **manual** (the recipe in CLAUDE.md's Testing section: temp `XDG_CONFIG_HOME`, 1 kHz tone, comparing track lengths) or **none**. Put the tag in the requirement body as a short line (`Verified by: unit, test_x`). Collect the **none** list as a follow-up here; don't write new tests during the baseline.

### 6. Coexistence with the existing docs

- **`docs/initiatives/` vs `openspec/changes/`. Decided 2026-11-06 (default accepted).** The two overlap: Problem/Changes/Verification are close to proposal/tasks. Proposed default: any work that changes behaviour is an OpenSpec change, and its `design.md` takes the Findings, including wrong turns. Initiatives stay for investigations that don't change behaviour, and the index table links to archived changes so there's still one history.
- **ARCHITECTURE.md** keeps the *how* and *why*. The specs are authoritative for the *what*. If the two conflict, fix whichever one is wrong. In practice that usually means ARCHITECTURE.md, because the specs are checked against the code.
- **CLAUDE.md edits:**
  - Line "Read ARCHITECTURE.md before changing behaviour" becomes: read `openspec/specs/<cap>` for the area you're touching, plus ARCHITECTURE.md for the why.
  - "When behaviour changes, update README.md, ARCHITECTURE.md and HOW-IT-WORKS.md": add "via an OpenSpec change (`/opsx:propose` → `/opsx:apply` → `/opsx:archive`)".
  - Initiatives bullet: reword to match the decision above.
  - Layout: add `openspec/`.
- **`openspec/config.yaml` `context:`** only the constraints an agent can't infer: macOS only, on-device only, transcripts are private, EN/PT, and the repo isn't what runs (copy to `~/.local/share/clara`).

### 7. Commits (when asked)

1. `chore: init openspec`: `openspec/` scaffold and `.claude/` commands and skills.
2. `docs(openspec): baseline specs`: one commit per batch.
3. `docs: adopt openspec in CLAUDE.md` (plus config.yaml context).
4. `docs: update openspec adoption initiative`.

## Progress

- `openspec init --tools claude` with OpenSpec **1.15.0**.
- `openspec/config.yaml` `context:` set (macOS, on-device, privacy, EN/PT, repo-is-not-what-runs).
- CLAUDE.md updated: read specs before changing behaviour, OpenSpec change workflow, new initiatives rule, `openspec/` in Layout.
- Batch 1 written and validated: `language-decision` (5 requirements), `hallucination-filter` (7), `transcript-output` (8). Every scenario invented for the specs (not taken from a test) was checked against the real functions with a one-off script.
- Batch 2 written and validated: `transcription` (7), `diarization` (6), `known-voices` (7), `summary` (8), `processing` (9). The two suspect behaviours below were reproduced with a scratch `CALLS_DIR`, not only read off the code.
- Batch 3 written and validated: `recording` (8), `audio-setup` (6), `menu-bar` (5), `configuration` (6), `installation` (7). None of these have unit tests; they were specified from `clara`, `clara-menu.sh`, `record.py` and `install.sh` directly. The slug behaviour was checked by running the same `tr`/`sed` pipeline.
- Wrong turn: the first drafts put several behaviours, with long `Verified by:` lists, into single requirements. Strict validation warns when a requirement is over 500 characters, so they were split, one behaviour per requirement.

## Gaps (code vs docs, found while specifying)

- **ARCHITECTURE §5.7 format** leaves out three things the code writes: the `> To name a speaker … clara name …` hint (inserted *before* the warnings), `_No speech detected._`, and `languages: —` when empty. → docs fix.
- **ARCHITECTURE §5.6** doesn't mention that segments with no word characters are skipped silently, before the filter runs and without logging. → docs fix.
- **ARCHITECTURE §5.5** doesn't say that with a single entry in `LANGS`, detection is skipped entirely. → docs fix.
- **Stale naming hint (behaviour).** `clara name` only replaces `] WHO**` turn tags, so the `> To name a speaker … "Speaker 1"` hint stays after Speaker 1 has been named. Reproduced. → OpenSpec change.
- **Empty diarization drops the call track (behaviour, risk).** If pyannote succeeds but returns no turns, `split_by_speaker` assigns no chunks, so every call-track line silently disappears: no warning, and nothing falls back to "Others". Unit test `test_without_turns_nothing_is_assigned` pins this behaviour, but the transcription path never guards against it. → OpenSpec change (fall back to "Others" with a warning).
- **ARCHITECTURE §5.1** says `--warmup` loads Whisper and VAD. It also loads the diarization model when `DIARIZE=1`, and exits 1 with Hugging Face instructions if it can't. → docs fix.
- **ARCHITECTURE §5.7 step 4** says `KEEP_AUDIO=1` renames `done` → `transcribed`. It also deletes `failed` and `attempts`. → docs fix.
- **Accented titles get mangled slugs (behaviour).** The slug keeps only `a-z0-9`, so "Reunião Ação" becomes `reuni-o-a-o`. The `title` file and transcript heading keep the original. → OpenSpec change if wanted (transliterate).
- **`DIARIZATION_MODEL` can't be set in the config (behaviour).** `clara` doesn't export it, so it reaches the transcriber only from the shell environment. `clara doctor` also checks a hard-coded `pyannote--speaker-diarization-community-1` cache folder whatever the model. ARCHITECTURE §6 already says "environment only", so this is consistent but awkward. → decide: export it, or leave it.
- **Drift correction wording.** README §2 says "Enable Drift Correction on BlackHole", and ARCHITECTURE §7 says "Drift correction on BlackHole helps". CLAUDE.md and the garbled-call-track initiative say the correct setup is BlackHole as clock with drift correction on the headset. → docs fix (README, ARCHITECTURE). Fixed 2026-11-20.
- **ARCHITECTURE §4.4** says `clara doctor` checks ffmpeg, devices, Multi-Output Device, transcriber and model. It also checks the speaker model, the Claude account for cloud summaries and the local summary model. → docs fix.
- **CLAUDE.md's `cp` line** leaves out `clara-menu.sh`, which `install.sh` copies. → docs fix.

## Changes

_Not committed yet._

## Verification

- `openspec validate --specs --strict`: 13 specs, all pass. `openspec list --specs` shows 89 requirements.
- Every requirement has a `Verified by:` tag: 25 unit, 32 manual, 32 none.
- Unit tests still pass. No spec contains real call content or client names (grepped).

## Follow-ups

- Resolve each gap: a docs fix, or an OpenSpec change.
- 32 requirements are tagged **none**. List: `grep -B3 '^Verified by: none' openspec/specs/*/spec.md`. Most of the logic behind them is inline in functions that load models or touch files (`language_probs`, `speech_chunks`, `transcribe_track`, `process_session`, `main`), so testing it would first mean pulling that logic into small pure functions.
- Decide whether to upgrade OpenSpec to 1.16.
