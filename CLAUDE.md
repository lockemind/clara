# Clara

Records calls on macOS (mic + call audio as two tracks) and transcribes them on-device: EN/PT, Whisper large-v3 on MLX, pyannote to tell speakers apart. Before changing behaviour, read the spec for that area in `openspec/specs/<capability>/spec.md` (what Clara must do) and [ARCHITECTURE.md](ARCHITECTURE.md) (how and why). [HOW-IT-WORKS.md](HOW-IT-WORKS.md) is the plain-language version.

## Layout

- `clara`: Bash CLI (`start`, `stop`, `status`, `process`, `name`, `voices`, `summarize`, `setup`, `devices`, `doctor`).
- `clara-audio.swift`: the audio helper (Core Audio). With `CAPTURE = "tap"` (the default, macOS 14.2+) it is the recorder: `record` writes both tracks through a process tap on the mic's clock, and `inputs`/`check-input` list and check the mics it opens. With `CAPTURE = "blackhole"` it builds "Clara Call Output" from the current output plus `CAPTURE_DEVICE` on start, switches back and deletes it on stop, and `describe`s for `doctor`. Built with `swiftc`, never committed as a binary. `spikes/process-tap/` holds the spike it came from.
- `menubar/`: `Clara.app`, the menu bar app (SwiftUI, a shell over `clara`: `status --json`, `summarize --json`). `menubar/build.sh <dest>` builds it; `clara setup` installs it in `~/Applications` and signs it with the user's "Clara Local Signing" certificate so the microphone permission survives upgrades (ARCHITECTURE §4.4.1). Test its logic with `<app>/Contents/MacOS/Clara --probe …` against a `scripts/test-env.sh` folder; test setup's install with `CLARA_APPS_DIR` set to a temp folder (setup then doesn't open it). `clara-menu.sh` is the older SwiftBar plugin, still linked.
- `record.py`: the BlackHole recorder. PortAudio via `sounddevice`, one process for both tracks, stops on SIGTERM.
- `transcribe.py`: the whole post-call pipeline (VAD → diarization → language choice → Whisper → hallucination filter → Markdown → summary).
- `clara_config.py`: every config key and default, and the reader of `config.toml` for `clara`, the menu and `transcribe.py`. Stdlib only; never import numpy or `transcribe` from it.
- `clara_status.py`: `clara status`, as text or `--json` (the contract is ARCHITECTURE §4.4.2). Stdlib only too: the menu runs it every 5 s.
- `clara_providers.py`: the summary providers (`claude-cli`, `anthropic`, `openai-compatible`, `mlx`), API-key lookup (environment, then Keychain) and `--check` for `doctor`. Stdlib at import; `anthropic` and `mlx_lm` are imported inside their functions.
- `clara_setup.py`: `clara setup`, which asks how summaries are written and edits `config.toml` line by line.
- `tests/test_transcribe.py`, `tests/test_clara_config.py`, `tests/test_clara_status.py`, `tests/test_clara_providers.py`, `tests/test_clara_setup.py`: unit tests for the pure logic, the config, the status, the providers and setup (whose golden tests pin the text the SwiftBar plugin parses).
- `Formula/clara.rb`: the Homebrew formula; this repo is also the tap (ARCHITECTURE §2, "Homebrew", for testing it locally and releasing). Never push or tag without the owner's permission.
- `CONTRIBUTING.md`, `scripts/check.sh`, `.githooks/` and `.github/workflows/ci.yml`: how others work on Clara; every check a change must pass (`scripts/check.sh`, run by the pre-push hook, which `install.sh` switches on with `core.hooksPath`); the backup post-commit hook; CI, which runs the same checks on a clean Mac only for release tags or by hand (keep them in step with the Testing section below).
- `openspec/`: OpenSpec specs (`specs/`, what Clara does) and changes (`changes/`, proposed behaviour changes).
- `docs/initiatives/`: investigations and plans (see below).

## The repo is not what runs

`install.sh` copies `clara`, `clara-menu.sh`, `record.py`, `transcribe.py`, `clara_config.py`, `clara_status.py`, `clara_providers.py` and `clara_setup.py` into `~/.local/share/clara/`, runs `clara setup --environment` (the venv in `~/.local/share/clara/venv`, models, menu link; the code can live elsewhere, as with Homebrew), builds `clara-audio` there from `clara-audio.swift`, and records the version and commit in `installed-version`. `~/.local/bin/clara` points there. After changing a file, update the installed copy (not during a recording), or the user's next call still runs the old code:

```bash
./install.sh --update   # app files, audio helper, version; Python packages only if requirements.lock changed
```

Don't copy files by hand: `clara --version` would then name a commit that isn't what runs. Python packages are installed from `requirements.lock` (every package pinned, hash-checked). To add or change one, edit `requirements.txt` (top-level packages and why), run `scripts/lock.sh` (needs `uv`: `brew install uv`), then `./install.sh --update`; commit both files. Never edit the lock by hand.

## Testing

- Everything at once: `scripts/check.sh` (unit tests, `bash -n`, helper build, OpenSpec, formula style; about 20 s). It also runs before each push.
- Unit tests: `~/.local/share/clara/venv/bin/python -m unittest discover tests` (there's no pytest).
- `bash -n clara` after editing the CLI.
- **Test recording without touching `~/Calls`:** point `XDG_CONFIG_HOME` at a temp dir whose `clara/config.toml` is a copy of `~/.config/clara/config.toml` with `CALLS_DIR` set to a temp dir and `SUMMARY = "off"`. Environment variables such as `CALLS_DIR=…` are ignored; only the file counts. Then run `clara start --no-summary test`, play audio with `afplay`/`say`, and `clara stop`. With the tap (the default) nothing is switched, and the system-audio permission is the terminal app's. With `CAPTURE = "blackhole"`, `clara stop` switches the output back; if a test left it elsewhere, run `~/.local/share/clara/clara-audio stop "<headset UID or name>"` (`clara-audio list` shows both).
- **Test the repo's files without installing them:** make a temp folder with symlinks to `clara`, `clara-menu.sh`, `record.py`, `transcribe.py`, `clara_config.py`, `clara_status.py`, `clara_providers.py`, `clara_setup.py` and `requirements.lock`, plus `clara-audio` built into it with `swiftc -O`, then run `CLARA_APP_DIR=<folder> XDG_CONFIG_HOME=<temp> ./clara …` (the menu honours `CLARA_APP_DIR` too). `scripts/test-env.sh` does this. The venv stays `~/.local/share/clara/venv`; to test `clara setup` itself, set `CLARA_DATA_DIR` to a temp folder too, and point `CLARA_APP_DIR` at the installed folder so the menu link it checks is the real one, unchanged.
- To check audio capture, play a known 1 kHz tone (`ffmpeg -f lavfi -i "sine=f=1000:d=10"`) and check the duration and cuts in `others.wav` with `scripts/tone-check.py <session>`. Comparing the lengths of `me.wav` and `others.wav` also catches dropped samples.

## Data on the user's machine

- Transcripts and summaries: `~/Calls/*.md`. Raw sessions: `~/Calls/.raw/<session>/`, kept only when the config has `KEEP_AUDIO = true`. The transcriber log is `~/Calls/.raw/process.log`.
- Config: `~/.config/clara/config.toml` (TOML; overrides the defaults in `clara_config.py`). An old bash `~/.config/clara/config` may still sit beside it: it is no longer read, and Clara never touches it. Known voices: `~/.config/clara/voices.json`.
- Treat transcripts and audio as private: read them locally, and never send them to an external service unless the user asks. Some calls must stay local only; check memory before sending one anywhere.
- **Cloud summaries send a transcript off the Mac.** Never trigger one while testing unless the task asks for it: test with `SUMMARY = "off"`, `--private`, a stub `openai-compatible` server on 127.0.0.1, or the providers' stubbed unit tests. Never put an API key in `config.toml`, a command line or a log; keys live in the Keychain (service `clara`) or `CLARA_*` variables. `clara doctor` must never contact a non-loopback host.

## Working mode

- **The plan drives the work.** [docs/initiatives/2026-11-20-public-release-path.md](docs/initiatives/2026-11-20-public-release-path.md) is the roadmap. When asked for "next", take its next open item, propose it as an OpenSpec change, and list the owner's decisions. Once they are answered, apply, verify and archive without stopping between steps.
- **Stop and ask only for:** a decision that is the owner's, anything that would write to `~/Calls` or `~/.config/clara` (except `~/.config/clara/eval/`), anything that sends data off the Mac, and a check that needs the owner (a real call, hardware).
- **Ask in one line per decision, with a recommended default:** `Licence: MIT? (default: yes)`. Group them; never bury a question in prose. An unanswered default holds only when it is easy to reverse.
- **Before an audio test** (it switches the system output and plays sound), ask whether the owner is on a call.
- **Checks the agent can't run:** find a stand-in it can (the menu's launchd start instead of clicking the menu; a recording in Bluetooth call mode instead of a real call). What still needs the owner goes in an "Owner checks" list without checkboxes, and into the change's follow-ups when it is archived.
- **Test helpers:** `scripts/test-env.sh` sets up a temp app folder and config for end-to-end checks; `scripts/tone-check.py` measures a session's tracks after a tone test.
- **Guard rails** (`.claude/settings.json`): file tools can't read or write `~/Calls` or the owner's config and voices, or change the settings, hooks or `~/Backups`. `.claude/hooks/guard-shell.py` blocks shell commands that name `~/Calls` or `~/.config/clara` (except `eval/`), run `clara start|stop|process|import|summarize|name|setup` without a temp `XDG_CONFIG_HOME`, read Keychain items, or rewrite git history. It ignores quoted text and heredocs except for paths, so edit docs that mention `~/Calls` with the Edit tool. When it blocks something legitimate, say so and ask the owner; don't work around it. Each commit is copied to `~/Backups/clara.git` by `.githooks/post-commit`. `.githooks/` is tracked and editable: don't change the hooks unless the owner asks.

## Lessons already paid for

- ffmpeg's avfoundation input drops 5–10% of BlackHole audio. Don't go back to it for recording; ffmpeg is fine for decoding. Device names come from the recorder too (`clara-audio inputs`/`check-input` with the tap, `record.py --list`/`--check` with BlackHole): ffmpeg's list is a different framework's, and `doctor` once passed a partial name the recorder couldn't open.
- Runs of exact zeros in `others.wav` are usually the call app gating silence, not lost audio. Only gaps inside speech matter.
- A lot of "Speaker N" text that is just "E aí" or "Obrigado" is Whisper hallucinating on noise, not a real speaker.
- The call output's clock setup (BlackHole as clock, drift correction on the headset), which `clara-audio` builds into "Clara Call Output", is correct. Don't "fix" it the other way round.
- Core Audio: an aggregate's drift setting lives on its owned subdevice objects (class `kAudioSubDeviceClassID`), not on the devices `kAudioAggregateDevicePropertyActiveSubDeviceList` returns. Just after a device is created or deleted, the default output can briefly name a device that can't be read; wait for it to settle.
- Never paste text into AppleScript source (`osascript -e "… \"$msg\" …"`). Pass it with `on run argv` and read `item 1 of argv`. A quote in a call title broke every such notification, and a crafted title (an imported file's name) ran shell commands.

## Conventions

- Conventional commits with a scope: `fix(clara): …`, `feat(transcribe): …`, `docs: …`. Separate concerns go in separate commits. Commit each finished step yourself (a task group, a verification, an archive) without asking; never push or tag: publishing to GitHub is the owner's (the shell guard blocks it).
- Behaviour changes go through an OpenSpec change: the `openspec-propose` → `openspec-apply-change` → `openspec-verify-change` → `openspec-archive-change` skills (archiving updates `openspec/specs/`). Run `openspec validate --all --strict` before committing. Also update README.md, ARCHITECTURE.md and HOW-IT-WORKS.md where they describe the behaviour.
- Match the existing style: short comments that explain *why*, small functions, stdlib first.
- Each change uses a schema. When the user asks for a change without naming one, ask which fits:
  - `spec-driven` (default): new or changed behaviour.
  - `bugfix`: something is broken. Report → investigation → specs (often skipped) → tasks; the reproduce check must fail before the fix.
  - `tuning`: quality work measured on local calls (filters, thresholds, model upgrades). Plan (approved before anything runs) → results → specs → tasks; artifacts hold numbers and opaque session labels only.
- Bugfix and tuning changes use `openspec-new-change` + `openspec-continue-change` (one artifact per step), not `openspec-propose`: their planning runs checks and needs the user's review between steps. Planning may run tests and scripts on temp data but never edits tracked files.
- **Initiatives:** an investigation or plan that doesn't change behaviour gets a `docs/initiatives/YYYY-MM-DD-slug.md` (Status, Problem, Findings including wrong turns, Changes, Verification, Follow-ups) and a row in `docs/initiatives/README.md`. Work that changes behaviour is an OpenSpec change instead: put the findings and wrong turns in its `design.md` (or `investigation.md` / `results.md` for bugfix and tuning changes), and add a row to the initiatives index linking to the change. Update an existing initiative or change rather than starting a duplicate.
