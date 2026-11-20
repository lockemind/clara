# Clara

Records calls on macOS (mic + call audio as two tracks) and transcribes them on-device: EN/PT, Whisper large-v3 on MLX, pyannote to tell speakers apart. Before changing behaviour, read the spec for that area in `openspec/specs/<capability>/spec.md` (what Clara must do) and [ARCHITECTURE.md](ARCHITECTURE.md) (how and why). [HOW-IT-WORKS.md](HOW-IT-WORKS.md) is the plain-language version.

## Layout

- `clara`: Bash CLI (`start`, `stop`, `status`, `process`, `name`, `voices`, `summarize`, `devices`, `doctor`).
- `record.py`: the recorder. PortAudio via `sounddevice`, one process for both tracks, stops on SIGTERM.
- `transcribe.py`: the whole post-call pipeline (VAD → diarization → language choice → Whisper → hallucination filter → Markdown → summary).
- `tests/test_transcribe.py`: unit tests for the pure logic.
- `openspec/`: OpenSpec specs (`specs/`, what Clara does) and changes (`changes/`, proposed behaviour changes).
- `docs/initiatives/`: investigations and plans (see below).

## The repo is not what runs

`install.sh` copies `clara`, `clara-menu.sh`, `record.py` and `transcribe.py` into `~/.local/share/clara/`, which has its own venv. `~/.local/bin/clara` points there. After changing a file, copy it over, or the user's next call still runs the old code:

```bash
cp clara clara-menu.sh record.py transcribe.py ~/.local/share/clara/
```

A new Python dependency goes into `requirements.txt` (pinned) **and** has to be installed into `~/.local/share/clara/venv`.

## Testing

- Unit tests: `~/.local/share/clara/venv/bin/python -m unittest discover tests` (there's no pytest).
- `bash -n clara` after editing the CLI.
- **Test recording without touching `~/Calls`:** point `XDG_CONFIG_HOME` at a temp dir whose `clara/config` is a copy of `~/.config/clara/config` with `CALLS_DIR` set to a temp dir and `SUMMARY="off"`. Then run `clara start --no-summary test`, play audio with `afplay`/`say`, and `clara stop`. Afterwards, put the system output back with `SwitchAudioSource -t output -s "<headset>"`.
- To check audio capture, play a known 1 kHz tone (`ffmpeg -f lavfi -i "sine=f=1000:d=10"`) and check the duration and cuts in `others.wav`. Comparing the lengths of `me.wav` and `others.wav` also catches dropped samples.

## Data on the user's machine

- Transcripts and summaries: `~/Calls/*.md`. Raw sessions: `~/Calls/.raw/<session>/`, kept only when the config has `KEEP_AUDIO=1`. The transcriber log is `~/Calls/.raw/process.log`.
- Config: `~/.config/clara/config` (overrides the defaults at the top of `clara`). Known voices: `~/.config/clara/voices.json`.
- Treat transcripts and audio as private: read them locally, and never send them to an external service unless the user asks. Some calls must stay local only; check memory before sending one anywhere.

## Lessons already paid for

- ffmpeg's avfoundation input drops 5–10% of BlackHole audio. Don't go back to it for recording; ffmpeg is fine for decoding and for listing devices.
- Runs of exact zeros in `others.wav` are usually the call app gating silence, not lost audio. Only gaps inside speech matter.
- A lot of "Speaker N" text that is just "E aí" or "Obrigado" is Whisper hallucinating on noise, not a real speaker.
- The audio setup (*Calls Output* Multi-Output Device: BlackHole as clock, drift correction on the headset) is correct. Don't "fix" it the other way round.

## Conventions

- Conventional commits with a scope: `fix(clara): …`, `feat(transcribe): …`, `docs: …`. Separate concerns go in separate commits. Commit only when asked.
- Behaviour changes go through an OpenSpec change: the `openspec-propose` → `openspec-apply-change` → `openspec-verify-change` → `openspec-archive-change` skills (archiving updates `openspec/specs/`). Run `openspec validate --all --strict` before committing. Also update README.md, ARCHITECTURE.md and HOW-IT-WORKS.md where they describe the behaviour.
- Match the existing style: short comments that explain *why*, small functions, stdlib first.
- Each change uses a schema. When the user asks for a change without naming one, ask which fits:
  - `spec-driven` (default): new or changed behaviour.
  - `bugfix`: something is broken. Report → investigation → specs (often skipped) → tasks; the reproduce check must fail before the fix.
  - `tuning`: quality work measured on local calls (filters, thresholds, model upgrades). Plan (approved before anything runs) → results → specs → tasks; artifacts hold numbers and opaque session labels only.
- Bugfix and tuning changes use `openspec-new-change` + `openspec-continue-change` (one artifact per step), not `openspec-propose`: their planning runs checks and needs the user's review between steps. Planning may run tests and scripts on temp data but never edits tracked files.
- **Initiatives:** an investigation or plan that doesn't change behaviour gets a `docs/initiatives/YYYY-MM-DD-slug.md` (Status, Problem, Findings including wrong turns, Changes, Verification, Follow-ups) and a row in `docs/initiatives/README.md`. Work that changes behaviour is an OpenSpec change instead: put the findings and wrong turns in its `design.md` (or `investigation.md` / `results.md` for bugfix and tuning changes), and add a row to the initiatives index linking to the change. Update an existing initiative or change rather than starting a duplicate.
