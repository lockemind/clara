# Clara — Architecture & Logic

A local-only pipeline for macOS (Apple Silicon). It records calls from any app and turns them into bilingual (EN/PT) Markdown transcripts. Recording, speech detection, language detection and transcription all run on-device, and audio never leaves the machine. The one exception is the optional cloud summary (5.9): when the user has chosen one, the transcript text goes to the cloud provider they picked. Private summaries stay on the Mac, and nothing is summarised until the user chooses.

This document describes how the current version works, why it was built that way, and where to extend it.

---

## 1. Goals & constraints

| Requirement | Consequence for the design |
|---|---|
| Works with **any** call app (Zoom, Teams, Meet, Slack, WhatsApp…) | Capture at the OS audio level, not through app integrations or bots |
| **No remote software**, everything local | Whisper runs on-device via MLX; the model is downloaded once and then used offline (`HF_HUB_OFFLINE=1`) |
| Calls are mostly **English, some Portuguese, with frequent switching** | Language is scored **per speech chunk** and chosen **per speaker** over the whole call, not once per file |
| Calls often have **several remote people** | The call track is diarized locally (pyannote), so they get separate labels |
| Processing can happen **after** the call | Recording and transcription are fully decoupled. Accuracy is preferred over speed (large-v3, not turbo) |
| **Audio is not kept** | The session folder is deleted after the transcript is written successfully. It is kept only on failure, so it can be retried |
| Apple Silicon Mac | MLX (Metal GPU) for Whisper. Homebrew for system dependencies |

Non-goals (for now): real-time transcription, cloud sync, multi-device use.

---

## 2. Components

```
clara/
├── clara           # Bash CLI: start/stop recording, status, manual processing, device listing
├── clara-menu.sh   # SwiftBar plugin: recording state in the menu bar, Start… dialog, Stop
├── transcribe.py   # Python: VAD → per-chunk language detection → Whisper → merge → Markdown
├── clara_config.py # every config key and default; reads config.toml for clara, the menu and transcribe.py
├── clara_status.py # `clara status`: one status object, printed as text or JSON (4.4.2)
├── clara_providers.py # the summary providers, API-key lookup, and `--check` for clara doctor (5.9)
├── clara_setup.py  # `clara setup`: asks how summaries are written and edits config.toml (5.9)
├── install.sh      # Homebrew deps, venv, starter config.toml, model warm-up, symlink into ~/.local/bin
├── requirements.txt # top-level Python dependencies, pinned, each with why it is there
├── requirements.lock # every package at an exact version with hashes, made from requirements.txt by scripts/lock.sh; what install.sh installs
├── tests/          # unit tests for the pure logic in transcribe.py (unittest, no audio or model)
└── README.md       # User-facing setup and usage
```

Runtime dependencies:

| Dependency | Role |
|---|---|
| `requirements.lock` | The Python packages, all 122 at exact versions with the hashes of their files, for Python 3.12 on Apple Silicon (macOS 14+). `install.sh` installs it with `--require-hashes --no-deps` and runs `pip check`, so every install gets the set that was tested |
| `sounddevice` (PortAudio) | `record.py` records two audio inputs into two WAV files. It is also where device names come from: `record.py --list` for `clara devices` and `--check` for `clara doctor`, so a listed or checked name is one the recorder opens |
| `ffmpeg` | Decodes the WAVs for Python |
| **BlackHole 2ch** | Virtual audio device that receives the call app's output so it can be recorded |
| `clara-audio` (Swift, Core Audio; built from `clara-audio.swift` by `install.sh` with the Command Line Tools' `swiftc`) | Builds the Multi-Output Device "Clara Call Output" on start, which sends system audio to your headphones **and** BlackHole at the same time; switches the system output to it, and back on stop, deleting it (4.1) |
| `mlx-whisper` | Whisper inference on the Apple GPU |
| `silero-vad` (+ PyTorch) | Voice activity detection, used to split audio at pauses |
| `mlx-lm` | The `mlx` summary provider: a local model in process |
| `anthropic` (official SDK, pinned) | The `anthropic` summary provider. Imported only when that provider runs |
| `security` | Reads and stores API keys in the login Keychain (service `clara`) |
| `pyannote.audio` | Speaker diarization of the call track (`speaker-diarization-community-1`, gated on Hugging Face, downloaded once) |
| `caffeinate` | Keeps the Mac awake while transcription runs |
| `osascript` | macOS notifications. The message is passed as an argument (`on run argv` … `item 1 of argv`), never pasted into the script text: a quote would break it, and a call title (for an import, the file's name) would run as AppleScript. The menu's dialogs pass their text the same way |

Installed layout:

```
~/.local/share/clara/              # app: clara, clara-menu.sh, clara-audio (built), record.py, transcribe.py, clara_config.py, clara_status.py, clara_providers.py, clara_setup.py,
                                   #   requirements.lock, installed-version ("clara 0.1.0 (<commit>, installed <date>)")
                                   # and the environment: venv/ (with the requirements.lock it was built from), menubar/
                                   # The code may live elsewhere (a Homebrew folder): clara and the menu run the code beside
                                   # their own file, following links, and always use the venv here (CLARA_APP_DIR and
                                   # CLARA_DATA_DIR move them, for tests)
~/.local/bin/clara                 # symlink → app/clara
~/.config/clara/config.toml        # config (TOML), see §6
~/.config/clara/voices.json        # known voices
~/.cache/huggingface/hub/          # Whisper model (~3 GB) and the pyannote speaker model
~/Calls/                           # transcripts (*.md)
~/Calls/.raw/                      # in-flight sessions, lock, process.log
```

**Homebrew.** The repo is also a tap (`Formula/clara.rb`): `brew tap lockemind/clara https://github.com/lockemind/clara`, `brew trust lockemind/clara` (Homebrew refuses to load a third-party tap's formulae until it is trusted), `brew install clara`, then `clara setup`. Checked from GitHub on 2026-12-04: without the trust step, `brew install clara` stops with "Refusing to load formula … from untrusted tap". The formula puts the app files and `requirements.lock` in `$(brew --prefix)/opt/clara/libexec`, builds `clara-audio` there with `swiftc`, writes `installed-version` as `clara <version> (Homebrew, installed <date>)`, and depends on `ffmpeg` and `python@3.12` (Apple Silicon, macOS 14+). Its `bin/clara` is a small script that sets `CLARA_APP_DIR` to the `opt` path and runs `libexec/clara`: a plain link would resolve to the versioned Cellar folder, which `brew upgrade` deletes, and the menu link `clara setup` makes would break. BlackHole is a cask, which a formula can't depend on, so the formula's notes say to install it. The venv, models and menu link come from `clara setup`, as with `install.sh` (`~/.local/share/clara`).

**Releasing** (only with the owner's permission, since it publishes): set `VERSION`, commit, tag `vX.Y.Z`, push the tag; compute `shasum -a 256` of `https://github.com/lockemind/clara/archive/refs/tags/vX.Y.Z.tar.gz`; set the formula's `url` and `sha256`, commit, push. Homebrew reads the formula from the default branch, so the formula update can follow the tag. Pushing the tag runs CI (`.github/workflows/ci.yml`), the full check on a clean Mac and the only time it runs on its own; wait for it to pass before filling the checksum. Day to day, `scripts/check.sh` runs the same checks before each push (`.githooks/pre-push`).

**Testing the formula locally** without publishing: `brew tap-new --no-git lockemind/clara`, copy the formula in with `url "file://<git archive of HEAD>"` and its checksum, `HOMEBREW_NO_AUTO_UPDATE=1 HOMEBREW_NO_INSTALL_UPGRADE=1 brew install --build-from-source lockemind/clara/clara`, then `brew uninstall clara` and `brew untap lockemind/clara`. Don't set `HOMEBREW_NO_INSTALL_FROM_API` (it clones the 1.5 GB homebrew/core tap), and expect `brew uninstall` to remove dependencies nothing else needs.

---

## 3. End-to-end flow

```mermaid
flowchart LR
  A[clara start] --> B[build + switch to Clara Call Output]
  B --> C[record.py: mic → me.wav<br/>BlackHole → others.wav]
  C --> D[clara stop]
  D --> E[SIGTERM record.py, restore output,<br/>delete Clara Call Output,<br/>write ended + done marker]
  E --> F[background: transcribe.py --pending]
  F --> G[per track: decode → VAD chunks<br/>call track: + diarization]
  G --> H[score language per chunk → choose per speaker → transcribe]
  H --> I[merge both tracks by timestamp]
  I --> J[write ~/Calls/&lt;session&gt;.md]
  J --> K[delete session folder + notify]
```

---

## 4. Recording (`clara`)

### 4.1 Audio routing

- **Me track:** `MIC_DEVICE` (default `"default"`, meaning the system input) goes to `me.wav`.
- **Others track:** `CAPTURE` picks how. `"tap"` (the default) records everything the Mac plays through a Core Audio process tap and changes no device. `"blackhole"` routes the system output through "Clara Call Output", which feeds both your headphones and BlackHole, and records `CAPTURE_DEVICE` ("BlackHole 2ch").

**Process tap** (`CAPTURE = "tap"`, macOS 14.2+). `clara start` runs `clara-audio record SESSION "$MIC_DEVICE"` (4.2). The helper builds a private aggregate device, invisible to other apps, whose clock is the mic and which holds a global tap of every process except its own, with drift correction on the tap. One IO callback delivers both streams (the mic's first, the tap's last), so the two tracks share a clock and come out the same length, at the mic's rate (24 kHz for AirPods in call mode). The tap hears what apps play before it reaches any device, so the system output is never switched, the volume keys keep working, and an output change mid-call doesn't interrupt it: only the ~1 s macOS itself drops while moving the app to the new device (the phase 5 spike, `docs/initiatives/2026-12-05-process-tap-spike.md`). It records every app's sound, as BlackHole recorded every sound sent to the system output. macOS asks the responsible app (Clara.app, or the terminal) once for permission to record system audio; a denied tap delivers zeros, which the silence check reports with the permission as the cause. `clara-audio tap-available` exits 1 before macOS 14.2, and `clara` then uses BlackHole with a note. The kind used is written to `<session>/capture`.

**Clara Call Output** (`CAPTURE = "blackhole"`). `clara start` runs `clara-audio start "$CAPTURE_DEVICE"`, which builds a public, stacked aggregate device (a Multi-Output Device) with the fixed UID `com.clara.call-output`: the output in use first, with drift correction, then the capture device as the clock. These are the settings measured correct by hand in the garbled-track investigation; only who builds them changed. The helper prints `switched <UID of the previous output>`, which goes into `prev_output`, and `clara stop` runs `clara-audio stop <UID>` to switch back and delete the device. Because it is built from the output in use at each start, any headset works with no setup. All Core Audio code lives in the helper, so no device name passes through a shell.

- **Left alone:** when the output at start is the capture device itself, or another aggregate that contains it (a hand-made Multi-Output Device), the helper prints `unchanged …`, builds and switches nothing, and no `prev_output` is written.
- **Leftovers:** a "Clara Call Output" still there at start (a crash or reboot mid-call) is found by its UID. If it is the current output, the output inside it is the one in use: remembered and rebuilt from. Otherwise it is deleted. Every `stop` deletes it after restoring.
- **UIDs, not names:** two outputs can share a name (two "DELL U2518D" monitors). `stop` falls back to one output with exactly that name only for a session started before `prev_output` held UIDs; with none or several, it deletes the device, lets macOS choose, and says which output it chose.
- **Failure:** if the helper fails (capture device missing, helper not installed), `clara start` warns on stderr and notifies, leaves the output as it was, and records anyway.
- **Turned off:** `SWITCH_OUTPUT = false` builds and switches nothing, for users who route audio themselves.

Recording the two sides as **separate tracks** is the key decision:

- Attribution between "Me" and the remote side is free and exact. Diarization only has to separate the remote people, on a track that never contains your voice.
- Language detection runs on each side independently. This matters when you speak Portuguese while the client speaks English.
- A silent track is easy to detect and report, for example when the output routing was wrong.

Assumption: you wear **headphones**. With speakers, the other side bleeds into the mic and is transcribed twice.

### 4.2 Recorders (`clara-audio record`, `record.py`)

`clara-audio record SESSION MIC_DEVICE` records through the tap (4.1). It opens the mic by `"default"` or exact Core Audio name, the same names `clara-audio inputs` lists and `check-input` checks, so with the tap `clara devices` and `doctor` ask the recorder that opens them. It writes mono 16-bit WAVs, patching the header's sizes after every write so a killed recording stays readable, counts gaps in the callbacks' sample times (logged as dropped buffers), and stops on SIGTERM like `record.py`.

`record.py SESSION MIC_DEVICE CAPTURE_DEVICE`, for BlackHole, opens two PortAudio input streams in one process, started together so both tracks share a start time. `MIC_DEVICE="default"` is the system input.

- Each track is mono 16-bit PCM at the device's own rate (16 kHz for a Bluetooth headset mic, 44.1 or 48 kHz for BlackHole). The transcriber resamples to 16 kHz when it decodes, so the device's rate is never changed.
- ffmpeg's avfoundation input used to do this job, but it silently dropped 5–10% of the BlackHole audio in pieces of about 12 ms, at any sample rate or queue size. The call track came out shorter than the mic track and, on bad days, garbled. PortAudio reads every sample.
- The process runs under `nohup` in the background. Its PID is written to `<session>/record.pid`, and the device names and rates go to `record.log`.
- Stopping sends **SIGTERM**: the recorder writes what is still queued and closes the WAVs. If it hasn't exited after about 10 s, it gets SIGKILL. The `wave` module rewrites the header on every write, so even a killed recording stays readable.

### 4.3 Session folder & state machine

```
~/Calls/.raw/
├── .current                         # path of the session being recorded (exists only while recording)
├── .lock                            # flock held by the running transcriber, holding its pid
├── process.log
├── imported.tsv                     # imported files: sha256 <TAB> session <TAB> original path (append-only)
└── 2026-10-12_1540_client-sync/
    ├── title          # raw title as typed
    ├── started        # epoch seconds
    ├── ended          # epoch seconds (written on stop)
    ├── prev_output    # UID of the output to restore on stop (written only when Clara Call Output was built; a name in sessions from before UIDs)
    ├── summary        # cloud, local or off (from SUMMARY or the start flags)
    ├── record.pid / record.log
    ├── me.wav / others.wav
    ├── mixed.<ext>    # instead of the WAVs: an imported recording, copied as is (m4a, mp3…)
    ├── done           # marker: recording finished, ready to transcribe
    ├── attempts       # number of transcription tries so far
    └── failed         # marker + repr(exception), if transcription failed
```

Session states, derived from which marker files exist:

| State | Condition | What happens next |
|---|---|---|
| Recording | `.current` points to the session and the PID is alive | `clara stop` |
| Orphaned | `.current` points to the session but the PID is dead (crash or reboot) | The next `clara start` or `clara stop` restores the output (deleting Clara Call Output), marks it `done` and starts the transcriber |
| Pending | `done` exists | The transcriber picks it up |
| Failed | `done` + `failed` exist, `attempts` < 3 | Kept. Retried on the next background run or by `clara process` |
| Given up | `done` + `failed` exist, `attempts` ≥ 3 | Kept. Skipped by background runs, retried only by `clara process` |
| Finished | the folder is gone (or `done` was renamed to `transcribed` when `KEEP_AUDIO = true`) | Transcript is in `~/Calls/` |

An imported session (`clara import`) is created directly in the Pending state: the copy, `title`, `summary` and `started` are written first and `done` last, so a crash mid-copy leaves a folder processing ignores. Its line in `imported.tsv` is appended after `done`, so a crash in between imports the file again rather than losing it.

Folder naming: `YYYY-MM-DD_HHMM_<slug>`. The slug is the lowercase title with non-alphanumeric runs collapsed to `-`, falling back to `call`. If the folder already exists (same title started twice in one minute), a `-2`, `-3`… suffix is added. The transcript uses the same base name.

### 4.4 Commands

| Command | Behaviour |
|---|---|
| `clara start [title]` | Recovers an orphaned session, creates the session folder, builds and switches to Clara Call Output (4.1), starts the recorder, verifies it's still alive after 1.5 s (otherwise prints the recorder log, rolls back and exits non-zero), notifies, and starts the silence check (4.5). `--private`, `--cloud` and `--no-summary` (anywhere in the arguments) set the summary mode for this call (5.9). Without one, and while `SUMMARY_CHOSEN` is false, it prints "Summaries are off until you choose: run clara setup." |
| `clara stop` | Stops the recorder, restores output and deletes Clara Call Output, writes `ended` and `done`, clears `.current`, starts the background transcriber |
| `clara status [--json]` | Shows the current recording, its elapsed time and whether any call audio has been captured, plus the number of pending and failed sessions. Built by `clara_status.py`; `--json` prints the same status as one JSON object (4.4.2) |
| `clara process` | Runs the transcriber in the foreground, including sessions that background runs gave up on |
| `clara import PATH…` | Imports audio files and folders as sessions (`transcribe.py --import`), prints one line per file and `Imported N, skipped M`, notifies that line, and exits 1 if any file failed. It starts the background transcriber only when no call is recording; otherwise the run started by `clara stop` picks the imports up. Takes `--private`, `--cloud` and `--no-summary`, and prints the same hint, like `clara start` |
| `clara name CALL WHO NAME` | Renames a speaker in a transcript and saves their voice (5.4) |
| `clara voices` | Lists the known voices and how many samples each has |
| `clara summarize CALL [--private\|--cloud] [--overwrite] [--allow-cloud] [--background]` | Writes `<call>.summary.md` (5.9). Without a mode flag it uses `SUMMARY`; when that is `off` or not chosen it prints "Choose a summary: add --private (on this Mac) or --cloud." and exits 1 (`transcribe.py` refuses mode `off`). The checks run in this order: a summary file or a path outside `CALLS_DIR` exits 1; an existing summary without `--overwrite` exits 4 (also in a terminal); a cloud summary of a call recorded `local`, `off` or unknown exits 3 unless the cloud slot stays on this Mac, `--allow-cloud` is given, or you answer `y` to the `Send it to <destination> anyway? [y/N]` question in a terminal. `--background` returns after the checks and writes the summary in a detached process |
| `clara setup [--environment]` | First prepares what Clara needs besides its code, each step only when missing: the venv in `~/.local/share/clara/venv` (Python 3.12), `requirements.lock` when it differs from the copy recorded inside the venv (`--require-hashes --no-deps`, then `pip check`), the starter `config.toml`, the models (the warmup, when the Whisper model or, with `DIARIZE` on, the gated speaker model is missing, so a `clara setup` after logging in to Hugging Face fetches it), and the SwiftBar plugin link. `--environment` stops there, asks nothing and works without a terminal; `install.sh` runs it. Then it asks, in a terminal, for the summary mode and that slot's provider, model and base URL, and sets those keys in `config.toml` (5.9). Exits 1 without a terminal, on a refused consent and on Ctrl-D, changing nothing |
| `clara devices` | Lists the input devices the recorder in use can open (`clara-audio inputs` with the tap, `record.py --list` with BlackHole), one exact name per line with the system default marked, to copy into `MIC_DEVICE` (or `CAPTURE_DEVICE`) |
| `clara doctor` | Checks ffmpeg, the mic and, with BlackHole, the capture device (with the recorder in use, `clara-audio check-input` or `record.py --check`: ✓ only for a name it opens exactly as written), the audio helper (with the tap, followed by a `·` line saying every app's sound is recorded; with BlackHole and `SWITCH_OUTPUT` on, by a `·` line from `clara-audio describe` naming the output the next call is heard on; it never builds, deletes or switches a device, nor creates a tap; on macOS before 14.2 a `·` line says BlackHole is used), the installed transcriber, the installed version (a `·` line that never fails it), the Whisper model, the speaker model named by `DIARIZATION_MODEL` (when `DIARIZE` is on) and each summary slot's provider through `clara_providers.py --check cloud local` (5.9). Exits non-zero if anything is missing; a summary slot fails it only when `SUMMARY` uses that slot |
| `clara --version`, `clara version` | Prints `installed-version`, written by `install.sh`, without reading the config; exits 1 with "version unknown" for an install from before versions |

Every command except the usage first reads the config (§6). A config error stops it with the message and exit 1 before anything else happens, so a bad config never half-starts a recording. `clara status` skips the bash step and lets `clara_status.py` read the config, so the menu pays for one Python start every 5 s, not two.

### 4.4.1 Menu bar (`Clara.app`, and the older `clara-menu.sh`)

**`Clara.app`** (`menubar/Clara.swift`, built by `menubar/build.sh` with `swiftc`, no Xcode) is a SwiftUI `MenuBarExtra` agent app (`LSUIElement`, bundle id `io.github.lockemind.clara`). It is a shell over the CLI: every 5 s it runs `clara status --json` and shows `◯` / red `● <m>m<ss>s` / `⚠` from `state`, the `warnings`, and the queue from `pending`/`failed`/`transcribing`; its actions run `clara start|stop|import|summarize` as child processes off the main thread, with dialogs (`NSAlert`, `NSOpenPanel`) back on it. Summaries use `clara summarize --background --json`: `exists` and `consent_needed` become the replace and consent dialogs (Cancel the default), re-running with `--overwrite` / `--allow-cloud`; the consent dialog adds "Send it to <cloud_label> anyway?" since the JSON reason leaves the destination out. It finds `clara` from `Contents/Resources/clara-app-dir`, which `clara setup` writes before signing, and runs it with a `PATH` that includes Homebrew and `~/.local/bin`. First launch registers it to start at login (`SMAppService.mainApp`); the toggle is the user's after that. `--probe menu|start|stop|import|summarize …` runs one action with scripted dialog answers and prints what the menu would show, for tests.

- **Microphone.** The recorder is the app's child, and macOS attributes a child's microphone use to the responsible app, so the recording gets the app's permission: no launchd job. The permission is tied to the code signature: `clara setup` signs the app with a per-user self-signed certificate ("Clara Local Signing", created once in the login keychain with `codesign`-only access), so a rebuilt app keeps it; an ad hoc signature would lose it on every upgrade (`docs/initiatives/2026-12-04-mic-permission-signing.md`). The first signing shows one keychain dialog, answered "Always Allow"; `codesign` runs under a 2-minute `timeout`, since it waits about ten minutes on an unanswered dialog.
- **Install.** `clara setup` copies `$APP_DIR/Clara.app` to `~/Applications/Clara.app` (`CLARA_APPS_DIR` moves it, for tests, and then it isn't opened) when the stamp in `Contents/Resources/clara-build` differs: a hash of the app's sources, recorded by `build.sh` (`clara-source`, since `swiftc`'s output differs between builds), and the code folder. Unchanged and still signed by the certificate: nothing is done, so an update neither re-signs nor restarts the app. Otherwise it signs the copy, quits the running app, waits for it, replaces it and opens it.

**`clara-menu.sh`**, the SwiftBar plugin below, still works and is linked by `clara setup` when SwiftBar is installed; it goes away in a later change.

A SwiftBar plugin, linked into SwiftBar's plugin folder as `clara.5s.sh` by `install.sh` (SwiftBar runs it every 5 s). It shows `◯` / `● <elapsed>` / `⚠` from the first line of `clara status` and lists the rest of that output under the menu. Menu items call the script itself with `ask`, `stop`, `import`, `summarize` or `open`.

- **Start** is a submenu with one item per summary mode (`--cloud`, `--private`, `--no-summary`), the config's `SUMMARY` marked as default (so "No summary" while nothing is chosen). The cloud item reads "Cloud summary (<`SUMMARY_CLOUD_LABEL`>)…": "Claude", "Claude API" or the base URL's host. Each item passes its flag as `param2`, then shows an AppleScript dialog for the title (Cancel / Start). The flag is always passed explicitly, so the item does what its label says even if the config changes later.
- **The recorder must not be SwiftBar's child.** macOS attributes microphone access to the *responsible* app, and SwiftBar has no microphone usage description, so it can never be granted: a recorder started from it gets exact zeros on both tracks (BlackHole is an audio input too). So the plugin writes a one-off LaunchAgent plist (`com.clara.menu.start`, `RunAtLoad`, `AbandonProcessGroup` so the recorder outlives `clara start`), bootstraps it, waits for its exit code and boots it out. A non-zero exit shows `clara start`'s output in an alert.
- **Stop** runs `clara stop` directly: neither stopping nor transcribing needs the mic.
- **Import recordings…** is shown in every state. It opens `choose file of type {"public.audio"} with multiple selections allowed` and runs `clara import` directly (no launchd: importing needs no mic). Cancel does nothing; a failure shows the output in an alert.
- **Summarize a call** is shown in every state, a submenu with **Cloud summary (<label>)…**, labelled as in Start, and **Private summary (on this Mac)…**. Each opens `choose file of type {"net.daringfireball.markdown", "public.plain-text"}` in `CALLS_DIR` and runs `clara summarize <file> --cloud|--private --background` directly (no launchd: no mic, and a private summary just waits on the summary lock). The plugin holds no rules of its own: it maps the exit status to a dialog and re-runs with the flag the dialog adds, keeping earlier ones. Exit 4 → "<call> already has a summary. Replace it?" (Cancel default; Replace adds `--overwrite`). Exit 3 → the CLI's first output line, which says why and names the destination ("… Send it to Claude (the Anthropic API) anyway?") (Cancel default; Send anyway adds `--allow-cloud`). The overwrite check comes first, so a private call with a summary picked for a cloud summary gets both dialogs in turn. Any other non-zero status shows the output in an alert, e.g. when a `.summary.md` is picked (the picker can't tell those apart).
- SwiftBar gives plugins a bare `PATH`, so the script sets one with Homebrew's and `~/.local/bin`.
- **Config.** `CALLS_DIR`, `SUMMARY` and `SUMMARY_CLOUD_LABEL` come from `clara_config.py --shell`, like in `clara`, so the menu has no defaults of its own. If the config is broken, the menu shows `⚠` with the error and no actions: each would fail with the same message. It runs `clara` from the app folder (`CLARA_APP_DIR`, default `~/.local/share/clara`, which `~/.local/bin/clara` links to), so a test app folder is used end to end; the launchd job gets `CLARA_APP_DIR` and `XDG_CONFIG_HOME` too.

### 4.4.2 JSON output

`clara status --json` prints exactly one JSON object and a newline on standard output, for the native menu app and for scripts. The text output is rendered from the same object, so the two cannot disagree. The SwiftBar plugin still parses the text.

| Field | Type | Meaning |
|---|---|---|
| `schema` | integer | `1`. See the versioning rule below |
| `state` | string | `idle`, `recording`, or `interrupted` (`.current` names a session whose recorder is not running) |
| `session` | object or `null` | `null` when idle. Otherwise `name` (session folder), `title`, `summary` (the mode), `started` (ISO 8601 with UTC offset) and `elapsed_seconds` (whole seconds while recording, `null` when interrupted). A file missing from the session gives `null` |
| `warnings` | array | While recording, one `{code, message}` per track holding only digital silence: `no_call_audio` (`others.wav`; the message names the system-audio permission when the session's `capture` is `tap`, the call app's speaker otherwise), `mic_silent` (`me.wav`). Empty otherwise |
| `pending` | integer | Sessions with a `done` marker, as the text counts them |
| `failed` | integer | Sessions with a `failed` marker |
| `transcribing` | boolean | `true` while the pid in `.raw/.lock` is alive (5.1) |
| `config` | object | `calls_dir` (absolute), `summary` (the configured `SUMMARY`) and `cloud_label` (the cloud slot as menus name it: "Claude", "Claude API" or the base URL's host), so a menu needs no other way to read the config |
| `version` | string or null | The line `clara --version` prints, read from `installed-version` beside `clara_status.py`; `null` for an install from before versions |

When the command can't run (an invalid config, an unknown option), the object is `{"schema": 1, "error": "<message>"}` with the text output's message minus its `clara: ` prefix, and the exit status is 1. With no venv at all ("Clara is not installed"), there is nothing to build JSON with: the message goes to standard error and standard output is empty.

**Versioning.** Every object carries `"schema": 1`. Within a version, fields may be added; no field is renamed, removed, or changes type or meaning, and no `state`, `outcome` or warning `code` value is renamed or removed. Breaking any of that raises the version. Consumers should key on `state`, `outcome`, `code` and `recorded_mode`; `message` and `reason` are display text and may be reworded.

Reading status never creates, changes or deletes a file and never starts a process: no `mkdir`, no lock probe.

`clara summarize CALL … --json` prints one object with `schema`, `outcome`, `mode` and `call` (the transcript name, or `null` when CALL names no transcript), plus the fields of its outcome. The exit status is the same as without `--json`. Progress lines ("Summarizing …") go to standard error.

| `outcome` | Exit | Extra fields | When |
|---|---|---|---|
| `written` | 0 | `summary`: the summary file's path | Written in the foreground |
| `started` | 0 | | `--background` passed every check; a notification follows |
| `exists` | 4 | | A summary exists and `--overwrite` wasn't given (also when one appeared while waiting for the summary lock) |
| `consent_needed` | 3 | `reason`: the sentence the text prints first; `recorded_mode`: `local`, `off` or `null` | A cloud summary of a call not recorded `cloud`, without `--allow-cloud`, when the cloud slot leaves the Mac. Nothing was sent. `reason` does not name the destination; the text output's question does |
| `error` | 1 | `message` | No mode (`SUMMARY` off or not chosen and no flag), CALL is a summary file, outside `CALLS_DIR` or missing, or the provider failed (no traceback) |

A config error or an unknown option gives the error object above instead.

### 4.5 Silence check

Wrong output routing records a silent "Others" track, and the audio can't be recovered afterwards. Two guards make this visible during the call:

- If building or switching to Clara Call Output fails, `clara start` sends a notification as well as the stderr warning, so it's seen when started from a hotkey.
- `SILENCE_CHECK_SECONDS` (default 30) after the start, a background check reads `others.wav` and `me.wav`. If either holds only zero samples, it notifies once for that track. BlackHole delivers exact digital silence when nothing is routed to it, so the check is a byte test with no decoding.
- The mic check matters as much: a mic macOS gives no access to (the app that ran `clara` lacks microphone permission), or an input device that sends nothing, records exact zeros too. A working mic is never exactly zero, even when you are quiet, because it picks up room noise. This happened on two real calls before the check existed, and the whole "Me" side was lost.

The call-track check can't tell wrong routing from a call where nobody has made a sound yet, so that notification is phrased as a question.

---

## 5. Transcription (`transcribe.py`)

### 5.1 Entry points

- `--pending`: process every session folder with a `done` marker and fewer than `MAX_ATTEMPTS` (3) tries. `--retry-failed` lifts that limit, and `clara process` passes it. The run loops until no new pending sessions appear, so a recording stopped *during* a run is still picked up.
- `<session paths…>`: process specific folders once.
- `--warmup`: download and load the Whisper model and VAD (used by the installer).
- `--name CALL WHO NAME` and `--voices`: behind `clara name` and `clara voices` (5.4).
- `--import [--summary MODE] PATH…`: behind `clara import`. A folder gives its non-hidden files with an audio extension, not recursively. Each file is probed with `ffprobe` (no audio stream: reported as not audio), hashed (SHA-256, checked against `imported.tsv`) and copied as `mixed.<ext>` into a new session (4.3). The start time is the `YYMMDD_HHMMSS` or `YYYYMMDD_HHMMSS` stamp in the file name (local time), otherwise the embedded `creation_time` minus the duration, otherwise the modified time minus the duration: both mark the *end* of a phone recording. The stamp wins because one phone file's metadata was found to disagree with its name. The session name follows `clara start`'s slug and `-2` rules.

**Concurrency:** a non-blocking `flock` on `~/Calls/.raw/.lock`. If another run holds it, the new run exits immediately, because the active run will pick up the new session thanks to the loop. The holder writes its pid into the file once it has the lock, which is how `clara status` reports `transcribing` without touching the lock. The file is opened without truncating, so a run that backs off leaves the holder's pid in place. A status probe that took the lock itself, even briefly, could make a starting run back off and strand a session until the next `clara stop`.

**Recording gate:** before each session the run checks whether a call is being recorded (`.current` names a session whose `record.pid` is alive, the same rule as `is_running` in `clara`) and, if so, returns without starting it. A session already being transcribed finishes. The run `clara stop` starts loops over everything pending, so it transcribes the call and whatever was left. This keeps a batch of long imports from competing with a live call for the GPU. The check isn't locked against a call starting right after it, so at most one session overlaps a call.

### 5.2 Per-track pipeline

`process_session` takes the session's tracks: `me.wav` ("Me") and `others.wav` ("Others"), or for an imported session its `mixed.<ext>` alone, labelled "Speaker 1". It decodes them first (ffmpeg to raw s16le at 16 kHz, then float32 in [-1, 1]), because the mic track is checked against the call track. A track whose peak amplitude is ≤ 1e-3 gets a warning in the transcript, with a hint about output routing ("Others") or mic permission ("Me"). An imported recording gets no missing-track warnings, only "The recording was silent." when it is. Then, for each track:

1. **VAD chunking** (Silero):
   - `min_silence_duration_ms=300`, `speech_pad_ms=200`, `max_speech_duration_s=28`. Silero splits long monologues at the best pause it can find inside that limit.
   - Adjacent segments with a gap of 0.6 s or less are merged, as long as the merged chunk stays at 28 s or less. This keeps every chunk inside one Whisper 30 s window.
2. **Bleed check ("Me" only):** a chunk whose RMS is below `BLEED_RATIO` (0.15) of the call track's RMS over the same span is skipped. That is leaked call audio or noise, not you speaking. On real calls your own speech measured at 0.27 or more, and the bleed lines (invented "Thank you." on a near-silent mic) at 0.006–0.09.
3. **Diarization ("Others" and an imported recording, see 5.3).**
4. **Language: score every chunk, then choose per speaker (see 5.5).**
5. **Transcribe** each chunk in its chosen language, then apply the hallucination filter (5.6).
6. Segment timestamps are offset by the chunk start, giving one `Line(start, end, speaker, lang, text)` per Whisper segment.

### 5.3 Diarization of the call track

`diarize()` runs pyannote's `speaker-diarization-community-1` pipeline on the whole call track (or the whole imported recording, which is treated the same way) (MPS when available) and takes its *exclusive* output: one speaker at a time, which is what a transcript needs. Then:

- `split_by_speaker()` cuts each VAD chunk where the speaker changes. Audio inside a chunk that no turn covers stays with the preceding speaker; a chunk outside every turn goes to the nearest turn. Pieces shorter than `MIN_PIECE_SECONDS` (0.5 s) are joined to their longer neighbour, so a diarization flicker doesn't produce a one-word line.
- `name_speakers()` renames pyannote's labels to "Speaker 1", "Speaker 2"… in order of first appearance. With one speaker the track's label stays: "Others", so 1:1 calls read as before, or "Speaker 1" for an imported recording.
- `recognize()` then replaces labels with names from known voices (5.4).

Diarization is optional (`DIARIZE = false` turns it off). If it fails (the model isn't downloaded, for example), the error is logged, the transcript gets a warning, and the track is transcribed with its single label ("Others", or "Speaker 1" for an imported recording). A call is never lost because of it.

The model is gated on Hugging Face: it needs an accepted licence and a login once to download (`transcribe.py --warmup`). After that it loads from the cache with `HF_HUB_OFFLINE=1`, like Whisper.

### 5.4 Recognising known voices

pyannote returns one voice embedding per speaker (the centroid of that speaker's segment embeddings). They feed a small voice library:

- **Per call:** after the transcript is written, each separated speaker's embedding is saved in `~/Calls/.speakers/<call>.json`, keyed by the label in the transcript. It is kept with the transcript, not the audio, so it survives `KEEP_AUDIO = false`.
- **Library:** `clara name CALL WHO NAME` renames `WHO` in that transcript, moves the key in the call's file, and appends the embedding to `~/.config/clara/voices.json` as `{name: [{"call", "voice"}, …]}`. Naming the same speaker of the same call twice doesn't add a duplicate.
- **Matching:** for every speaker and known person, the score is the best cosine similarity to any of that person's samples. Pairs are taken best first; a pair at or above `MIN_VOICE_SIMILARITY` gives the speaker that name, and each name goes to one speaker per call at most. Others keep "Speaker N" (or "Others"), and the transcript header shows the `clara name` command.

`MIN_VOICE_SIMILARITY` is 0.7. Measured on four calls (21 speakers): the same person across two calls scored 0.87–0.96 (five people), and different people at most 0.58. A speaker with little speech (about 30 s of "yes", "ok") gets a weak embedding that matches nobody well, so they stay unnamed rather than get a wrong name.

### 5.5 Language decision (the core of the bilingual support)

Whisper on its own detects the language once, from the first 30 s, and keeps it for the rest of the file. It may also *translate* speech into the detected language. Chunking at pauses and deciding per chunk avoids that, but per-chunk decisions have their own failure, measured on real calls: **Whisper calls most short clips English**. In two all-Portuguese calls, 65 of 84 chunks under 2 s came back as English, often at 0.95–0.99, while every chunk of 5 s or more was right. Decoding a Portuguese "sim, sim" as English gives "Same, same, same" or an invented sentence ("Who is the host?"), not just a wrong tag.

So the decision is made per speaker over the whole call:

```
for every chunk: probs = whisper language probabilities, limited to LANGS, renormalised
vote(chunk, lang) = 0                                            if duration < MIN_VOTE_SECONDS (2 s)
                  = min(1, duration / FULL_VOTE_SECONDS)² · log probs[lang]       # FULL_VOTE_SECONDS = 6
main language     = the language with the highest total vote on the whole track (ties: first of LANGS)
for each speaker on the track:
  choose_languages = Viterbi: maximise Σ vote − SWITCH_COST · (number of switches)  # SWITCH_COST = 1.5
                     the sequence is taken to start and end in the track's main language
```

- Clips under 2 s don't vote: they follow the language around them. The weight then grows with the *square* of the length, because Whisper's English bias on short clips is systematic, so thirty short "English" replies are not thirty pieces of evidence.
- A clear sentence of 5 s or more scores > 0.99 for its language and outweighs the two switches into and out of it. So do a few 3 s sentences in a row.
- Anchoring both ends in the track's main language means a stray stretch at the start or end costs two switches, like one in the middle. It also settles speakers who only say short things: diarization found such a "speaker" on a real call, and decided on its own evidence alone it came out English.
- Measured on the real calls: English chunks went from 86 to 0 (all-Portuguese call, both tracks), 85 to 0 (110-min interview) and 28 to 0 (another call), while the English test recording stays English.
- Each speaker gets their own sequence: you can speak Portuguese while a client speaks English, and with diarization each remote person is decided separately (on the same anchor).
- Restricting to `LANGS` matters because European Portuguese is often misdetected as Spanish or Galician.
- Detection reads Whisper's language-token probabilities through `mlx_whisper`'s `ModelHolder` and `model.detect_language`, the same calls `mlx_whisper.transcribe()` makes internally. That is why `mlx-whisper` is pinned.
- `condition_on_previous_text=False`: each chunk is independent, so a hallucination can't spread to the next chunk.
- `initial_prompt=PROMPT` (optional): vocabulary hint. Keep it short, because a long prompt can pull the decoded text towards itself.
- Whisper's own thresholds (no-speech 0.6, logprob -1.0, temperature fallback) stay at their mlx-whisper defaults.

Known limits: a single sentence shorter than about 5 s in the other language, surrounded by the main one, is transcribed in the main language. A switch **inside** one chunk (mid-sentence code-switching) is transcribed in one language.

### 5.6 Hallucination filter

Whisper was trained on subtitles and invents text on noise or near-silence. VAD removes most of the silence, and `is_hallucination()` drops what still gets through, per segment:

| Rule | Condition | Why |
|---|---|---|
| Subtitle credits | the text contains a `CREDIT_PHRASES` entry ("Legendas pela comunidade Amara.org", "Thanks for watching"…) | Never said in a call, so dropped unconditionally |
| Filler over silence | the whole segment is a `FILLER_PHRASES` entry ("Thank you.", "Obrigado."…) **and** `no_speech_prob` > 0.5 | People do say these, so they are only dropped when Whisper itself doubts there was speech |
| Repetition loop | `compression_ratio` > 2.4 | Whisper's own threshold for looping text that survived its temperature fallback |
| Low confidence | `avg_logprob` < -1.5 | Real speech on the measured calls never scored below -0.78; invented text ("Americans need it?", "ちぇ") scored -1.7 to -4.3 |
| Not words | every word is a `NON_WORDS` sound ("Mm-hmm", "Hmm", "Uh-huh"…) | Carries nothing and only breaks up the transcript |

Every dropped segment is written to `process.log` with its timestamp and text, so an over-eager rule is easy to spot.

### 5.7 Merge & output

1. Each speaker's lines are joined into **turns**: a line joins that speaker's previous line when the language matches and the gap is 1.5 s or less, regardless of what other speakers said in between. A turn that has run for `MAX_TURN_SECONDS` (60 s) is closed, and the next line starts a new one with its own timestamp, so a long monologue reads as several timestamped lines.
2. Turns are ordered by start time. A short interjection from someone else ("Ok.") is placed after the turn it interrupted instead of cutting it in two.
3. The Markdown is written atomically (`.md.tmp`, then `rename`). If a transcript with the same name already exists, a `-2`, `-3`… suffix is added.

Format:

```markdown
---
summary: local
---
# <title>

2026-10-12 15:40 · 47 min · languages: en, pt

> ⚠️ <warnings, if any>

**[03:12] Me** (pt): …  
**[03:18] Speaker 1** (en): …  
```

Each line ends with two trailing spaces, so lines render as hard line breaks in Markdown.

The front matter records the session's summary mode (`cloud`, `local` or `off`), so the consent check in 5.9 still works once `.raw/<session>/` is deleted. It is plain `key: value` lines between `---` fences, written and read by hand (`split_front_matter()`), with no YAML dependency. It is prepended after the naming hint is inserted, so the hint's index into the header stays right. `clara name` replaces speaker tags only, so it never touches it. Transcripts written before this have none.

4. Cleanup: `shutil.rmtree(session)`, or rename `done` → `transcribed` when `KEEP_AUDIO = true`.
5. Notification: "Transcript ready: …" or "Transcription failed: …".

### 5.8 Failure handling

- Any exception in a session writes `failed` (with the exception repr), keeps the audio, logs the error and notifies. The run continues with the next session and exits 1 if anything failed.
- The `done` marker is kept, so the failed session is retried on the next run (`clara process` or the next `clara stop`).
- Each try is counted in `attempts` **before** the work starts, so a hard crash (out of memory, killed process) uses up a try too. After `MAX_ATTEMPTS` (3) tries, background runs skip the session and only `clara process` retries it. This stops one broken recording from being re-run after every call.

### 5.9 Summary

After the transcript is written and the session cleaned up, `summarize()` writes `<call>.summary.md` next to it. The mode comes from the session's `summary` file, which `clara start` writes from `SUMMARY` or the flags, so a session retried later keeps the choice made at the start (and is summarised by whatever provider that slot has when it runs). A call with no speech gets no summary.

**The mode is where the transcript goes; the provider is who writes it.** `cloud`, `local` and `off` keep their meaning in the session file, the front matter, the flags and the consent check. Each mode that writes a summary is a *slot* with its own provider, model and base URL (§6):

| Slot | Providers | Can leave the Mac? |
|---|---|---|
| `local` | `mlx` (in process), `openai-compatible` (loopback only) | Never: a non-loopback `SUMMARY_LOCAL_BASE_URL` is a config error, so `--private` keeps its promise whatever is configured |
| `cloud` | `claude-cli`, `anthropic`, `openai-compatible` | Yes, except `openai-compatible` on a loopback URL, which counts as local and is never asked about |

Keeping the consent value separate from the backend is the point: "cloud" can now mean several destinations, so everything that tells the user where a transcript goes (the consent question, setup, the menu) asks `clara_config.destination()` / `cloud_label()` rather than saying "Claude".

**What is sent.** Every provider gets `SUMMARY_PROMPT` followed by the transcript without its front matter (5.7), as one user message, and nothing else: no audio, no voice embeddings, no other transcript. The title comes from the `# <title>` line. A key goes only to its own provider.

**The providers** (`clara_providers.py`; stdlib at import, `anthropic` and `mlx_lm` imported inside their functions, so `doctor` and `setup` start fast):

- **`claude-cli`:** `claude -p --model SUMMARY_CLOUD_MODEL` with `--tools ""`, `--setting-sources ""`, `--strict-mcp-config` and `--no-session-persistence`, run from `CALLS_DIR` with `CLAUDE_CONFIG_DIR` set to `SUMMARY_CLAUDE_CONFIG_DIR` when given, which picks the account. A pure text completion: your Claude Code hooks, plugins, MCP servers and project files are not loaded, and no session is saved.
- **`anthropic`:** the official SDK (Anthropic's guidance for Python: it handles retries on 429/5xx/529, typed errors and streaming). `Anthropic(api_key=<Clara's key>, base_url="https://api.anthropic.com", timeout=900, max_retries=2)`, after removing every `ANTHROPIC_*` variable from the process environment: the SDK would otherwise read `ANTHROPIC_BASE_URL`, `ANTHROPIC_CUSTOM_HEADERS` and login profiles from other tools. One streamed `beta.messages.stream` request (an ~60k-token input risks HTTP timeouts otherwise) with `max_tokens=16000` and `output_config.effort = "high"` (the next steps are what people act on; Opus 5.5 defaults to `medium`). For models that support it, `fallbacks: "default"` with beta `server-side-fallback-2026-07-01`: a declined request is retried by another Anthropic model inside the same call, so the destination is unchanged. `stop_reason` is checked first: `refusal` and `max_tokens` fail the summary, so nothing truncated is written. The attribution uses `response.model`, the model that actually answered. Errors map to one message each: refused key, busy (rate limit, overloaded, 5xx after retries), transcript too long for the model, unreachable.
- **`openai-compatible`:** `urllib`, no second SDK. `POST <base>/chat/completions` with `{"model", "messages": [one user message]}`, 900 s timeout, `Authorization: Bearer` only when that slot has a key; the reply is `choices[0].message.content`. Redirects are not followed (they would carry the key and the transcript to another host), and a loopback URL is opened with no proxy, so `HTTP_PROXY` or the system proxy can't take a private transcript off the Mac. An HTTP error reports the status and the first 300 characters of the body; a connection error names the address.
- **`mlx`:** `mlx_lm` with `SUMMARY_LOCAL_MODEL`, loaded only when needed, in the transcriber's process. No network.

**Keys** come from the environment, else the Keychain (§6), never from `config.toml` or an argument list. `clara setup` stores one with `security add-generic-password -U -s clara -a <account> -w`, `-w` last with no value, so `security` itself prompts without echo and the key never passes through Clara or the shell history.

**Attribution.** The summary starts with `# <title> — summary` and "Written by <who> from [the transcript](<call>.md).", where `<who>` comes from the provider: "<model> through the claude CLI", "<response.model> through the Anthropic API", "<model> at <host>", or "the local model <name> with MLX on this Mac". Every `local` summary, whichever provider wrote it, then carries "⚠️ Local models can miss or invent actions: check against the transcript."

**Choosing (`clara setup`, `clara_setup.py`).** `SUMMARY` defaults to `off`, and the starter template has it commented out, so a new user's first transcript never leaves the machine unless they chose that. Setup asks for the mode, then that slot's provider, model (the current one, or the key's default when it fits, offered for Enter) and base URL (re-asked until valid; a non-loopback URL is refused for the local slot). For a cloud slot that leaves the Mac it shows what is sent (the prompt and each cloud call's transcript) and where, and asks `Send every call recorded as cloud there? [y/N]`; only `y` saves. Then it offers to store a missing key. TOML has no writer in the standard library, and rewriting would drop the user's comments, so it edits lines: the first top-level `KEY = …`, else a commented `# KEY = …`, else a new line; every other line stays byte for byte. The result is parsed with `clara_config.parse()` and written atomically (temp file, `os.replace`). Refusing, Ctrl-D or no terminal change nothing and exit 1; `install.sh` runs it only in a terminal and only while `SUMMARY_CHOSEN` is false, ignoring its exit status.

- **One prompt** (`SUMMARY_PROMPT`) asks for three Markdown sections: a summary (5–8 bullets), next steps per person with timestamps (plus "Unassigned"), and references to look up. Only agreed actions count, URLs are never invented, and unclear things are flagged instead of guessed.
- **Separate file:** the transcript is never edited by this step, and the file is written atomically. `clara name` reminds you to re-run it with `--overwrite`, because a summary written before naming says "Speaker N".
- **On demand (`clara summarize`)** checks before anything runs. Without a mode it refuses when `SUMMARY` is `off` or not chosen: with `off` as the default, "use cloud when off" would quietly send a user who never chose anything to the cloud slot. It accepts only transcripts in `CALLS_DIR` (not `*.summary.md`, which used to be summarised into `*.summary.summary.md`). An existing summary is kept unless `--overwrite` is given (exit 4): a summary may already have been read or shared, and a re-run, especially a local one, isn't necessarily better. Then, for a cloud summary whose slot leaves the Mac, the **recorded mode** is looked up: the front matter, else `.raw/<stem>/summary`, else unknown. The stem is matched exactly, because a `-2` suffix may be part of a real title. Unless it is `cloud`, the transcript is sent only with `--allow-cloud` or a `y` to `<reason> Send it to <destination> anyway? [y/N]` in a terminal; otherwise it prints why ("recorded as private", "with no summary", or "Clara doesn't know how this call was recorded") and the destination, and exits 3. A local summary, and a cloud slot on this Mac, are never checked. The exit codes (1 error, 3 consent, 4 overwrite) let the menu map each to its own dialog. `summarize_call` decides one outcome and prints it either as these sentences or, with `--json`, as one JSON object (4.4.2); with `--json` it never asks the `[y/N]` question, even in a terminal, and a missing consent comes back as `consent_needed`.
- **`--background`** does all of that synchronously, then re-launches `transcribe.py --summarize <stem> <mode> --allow-cloud --detached [--overwrite]` with `start_new_session`, output appended to `process.log`, and returns 0. The child notifies "Summary written: <title>" or "Summary failed: <title> (see process.log)". Checking before forking means a refusal reaches the menu at once. The child has no shell environment, so its key comes from the Keychain.
- **One at a time.** `summarize()` holds a blocking `flock` on `.raw/.summary.lock` around the provider call, for on-demand and automatic summaries alike, so two local models are never loaded together. A run that has to wait logs "Waiting for another summary to finish". flock isn't FIFO, but only overlap matters. After taking the lock, a run without `--overwrite` checks again for a summary: two queued runs of the same call both pass the up-front check, so the second would otherwise replace the first. It then writes nothing and notifies "Summary already exists: <title>".
- **Failure** (`ProviderError`: no key, refused key, busy after retries, timeout, unreachable server, too long for the model, declined) writes no summary file; a long transcript is never cut short and retried. Automatic: logged and notified (`clara summarize` retries), and it never fails the session. On demand: "Summary failed: <why>. No summary was written." and exit 1, or the `error` outcome with `--json`.

Model choice, compared on two real calls (a 46-min bilingual stand-up and a 1:1): Opus got the owners of actions right and flagged what was unclear. Sonnet was close, but gave one action to the wrong person. Haiku dropped actions. The local Qwen3-30B-A3B missed the main topic and an action for "Me", and invented actions. It runs in 10–30 s.

---

## 6. Configuration

`${XDG_CONFIG_HOME:-~/.config}/clara/config.toml`, in TOML, with flat upper-case keys. `clara_config.py` is the only place that knows the keys, their types and defaults:

- `clara` and `clara-menu.sh` run `clara_config.py --shell` once per run and `eval` its output: one `KEY='value'` line per key, quoted with `shlex.quote`, booleans as `true`/`false`. This costs one bare Python start (~30 ms) and keeps a single table of defaults; a bash TOML parser was the alternative.
- `transcribe.py` imports it and calls `load()` at start-up, so it never depends on what `clara` exported. That also covers the runs `clara` doesn't start (the detached `--background` summary, the install warm-up).
- `install.sh` writes `clara_config.py --template` as the starter `config.toml`. A unit test parses the template back and checks it gives exactly the defaults, so the template can't drift from the table.
- It uses only the standard library (`tomllib`, Python 3.12) and never imports numpy or `transcribe.py`. `clara` runs it with the venv's Python, because macOS's own `python3` has no `tomllib`; without the venv, `clara` stops and says to run `./install.sh`.

Rules, all checked before a command does anything:

- No file: every default applies. Only `XDG_CONFIG_HOME` is read from the environment; `CALLS_DIR=… clara …` changes nothing.
- An old bash `config` with no `config.toml` beside it stops every command with a message naming both files. The old file is never opened, converted or deleted. With both present, `config.toml` is read and `config` ignored.
- Invalid TOML, an unknown key (with "did you mean" for a near miss, matched case-insensitively), a value of the wrong type, `0`/`1` for a switch, a negative `SILENCE_CHECK_SECONDS`, an unknown `SUMMARY` mode or a provider outside its slot's list all stop with `clara: <file>: <problem>` and exit 1.
- The two keys from before the summary slots, `SUMMARY_MODEL` and `LOCAL_SUMMARY_MODEL`, stop with "was renamed to" and the new name.
- `CALL_OUTPUT` (the hand-made Multi-Output Device's name) stops with "was removed: Clara now builds the call output itself; delete this line" (`REMOVED` in `clara_config.py`).
- Any key ending in `_API_KEY` or `_TOKEN` stops with a message saying keys go in the Keychain (`clara setup`) or a `CLARA_*` variable. The value is never echoed. Keys are credentials, not settings, so they never sit in a file a user might share or commit.
- A provider's base URL must be an `http` or `https` URL, and is required when that slot is `openai-compatible`. `SUMMARY_LOCAL_BASE_URL` must also be on this Mac.
- A value that is `~` or starts with `~/` gets the home folder, in the path-like keys only (`CALLS_DIR`, `VOICES_FILE`, `SUMMARY_CLAUDE_CONFIG_DIR` and the three model keys `MODEL`, `DIARIZATION_MODEL` and `SUMMARY_LOCAL_MODEL`, which accept a local folder). Nothing else is expanded: `$HOME` stays literal.

**The loopback rule.** "On this Mac" is decided by parsing the URL, never by DNS: `urlsplit(url).hostname` must be `localhost`, `127.0.0.1` or `::1`. So `localhost.example.com` and `192.168.1.5` are remote. The same function (`is_loopback`) checks the local slot, decides whether the cloud slot leaves the Mac, and limits what `clara doctor` may contact. Clara trusts a loopback server: if it forwards requests elsewhere, that is the user's own setup.

**Derived values.** `load()` adds `SUMMARY_CHOSEN`: whether `config.toml` sets `SUMMARY` at all. The default stays `off`, and the starter template has `SUMMARY` commented out, so a fresh install has not chosen; writing `SUMMARY = "off"` by hand counts as a choice. Three pure helpers answer questions about the cloud slot for the CLI, the menu, setup and the transcriber: `leaves_mac()` (false only for `openai-compatible` on a loopback URL), `destination()` (for the consent question: "Anthropic (Claude, through the claude CLI)", "Claude (the Anthropic API)" or the base URL's host) and `cloud_label()` (for the menu: "Claude", "Claude API" or the host). `--shell` prints `SUMMARY_CHOSEN` and `SUMMARY_CLOUD_LABEL` after the keys.

**Where API keys come from.** Never from `config.toml`. `clara_providers.py` reads a key from the environment, else from the login Keychain with `security find-generic-password -s clara -a <account> -w`:

| Slot and provider | Environment variable | Keychain account (service `clara`) | Needed |
|---|---|---|---|
| cloud, `anthropic` | `CLARA_ANTHROPIC_API_KEY` | `anthropic` | yes |
| cloud, `openai-compatible` | `CLARA_OPENAI_API_KEY` | `openai-compatible` | only if the server asks for one |
| local, `openai-compatible` | `CLARA_LOCAL_OPENAI_API_KEY` | `openai-compatible-local` | only if the server asks for one |

The `CLARA_` prefix means a key exported for another tool (`ANTHROPIC_API_KEY`) is never picked up by accident. Runs started from the menu have no shell environment, so the Keychain is what works there; items written by `security` are read back by `security` without a dialog.

| Key | Default | Type | Used by | Notes |
|---|---|---|---|---|
| `CALLS_DIR` | `~/Calls` | path | both | Transcripts go here, and sessions go in `.raw/` inside it |
| `MIC_DEVICE` | `default` | string | clara | audio input device name (see `clara devices`) |
| `CAPTURE` | `tap` | `tap` or `blackhole` | clara | How the call is recorded (4.1); not written into the starter config, so a rollback doesn't stop on it |
| `CAPTURE_DEVICE` | `BlackHole 2ch` | string | clara | BlackHole only |
| `SWITCH_OUTPUT` | `true` | bool | clara | BlackHole only: build Clara Call Output and switch to it while recording (4.1) |
| `SILENCE_CHECK_SECONDS` | `30` | whole number ≥ 0 | clara | Delay before warning that a track is still silent. `0` disables it |
| `MODEL` | `mlx-community/whisper-large-v3-mlx` | path | py, doctor | e.g. `…whisper-large-v3-turbo` for more speed |
| `LANGS` | `en,pt` | string | py | Allowed languages, comma-separated. Detection only chooses among these |
| `PROMPT` | empty | string | py | Whisper `initial_prompt` |
| `KEEP_AUDIO` | `false` | bool | py | `true` keeps the WAVs |
| `DIARIZE` | `true` | bool | py, doctor | Diarize the call track. `false` labels every remote speaker "Others" |
| `DIARIZATION_MODEL` | `pyannote/speaker-diarization-community-1` | path | py, doctor | pyannote pipeline. `clara doctor` checks its cache folder |
| `VOICES_FILE` | `voices.json` next to `config.toml` | path | py | Known voices. Commented out in the starter config |
| `SUMMARY` | `off` (not chosen) | `cloud`, `local` or `off` | both | Overridden per call by `clara start` flags (5.9). Commented out in the starter config; `clara setup` sets it |
| `SUMMARY_CLOUD_PROVIDER` | `claude-cli` | `claude-cli`, `anthropic` or `openai-compatible` | py, menu, doctor | Who writes `cloud` summaries (5.9) |
| `SUMMARY_CLOUD_MODEL` | `claude-opus-5-5` | string | py | The cloud slot's model; for `openai-compatible`, the server's model name |
| `SUMMARY_CLOUD_BASE_URL` | empty | string | py, menu, doctor | `openai-compatible` only (required then), e.g. `https://llm.example.com/v1` |
| `SUMMARY_CLAUDE_CONFIG_DIR` | empty | path | py, doctor | `claude-cli` only: the Claude account, passed to `claude` as `CLAUDE_CONFIG_DIR`. Empty uses `claude`'s default login. `clara doctor` checks it with `claude auth status` |
| `SUMMARY_LOCAL_PROVIDER` | `mlx` | `mlx` or `openai-compatible` | py, doctor | Who writes `local` (private) summaries |
| `SUMMARY_LOCAL_MODEL` | `mlx-community/Qwen3-30B-A3B-Instruct-2507-4bit` | path | py, doctor | The local slot's model: an MLX model (Hugging Face name or folder), or the local server's model name |
| `SUMMARY_LOCAL_BASE_URL` | empty | string | py, doctor | `openai-compatible` only (required then), and only on this Mac, e.g. `http://localhost:11434/v1` |

Tuning constants in `transcribe.py`: `MIN_VOTE_SECONDS=2`, `FULL_VOTE_SECONDS=6`, `SWITCH_COST=1.5`, `MAX_CHUNK_SECONDS=28`, `MERGE_GAP_SECONDS=1.5`, `MAX_TURN_SECONDS=60`, `MIN_PIECE_SECONDS=0.5`, `MIN_VOICE_SIMILARITY=0.7`, `BLEED_RATIO=0.15`, `MIN_AVG_LOGPROB=-1.5`, `MAX_ATTEMPTS=3`, the hallucination lists, plus the VAD parameters in `speech_chunks()`. The language and filter values were tuned on real recordings kept with `KEEP_AUDIO = true`.

---

## 7. Known limitations

- **Headphones are assumed.** Quiet bleed is skipped (5.2), but loud bleed from speakers is not deduplicated.
- **Names need one manual step per person.** Unknown voices are "Speaker N" until named with `clara name`. Recognition was checked on a few calls only (5.4), and a speaker the diarization splits in two gets the name on the closer half only.
- **People sharing your mic** (an in-person meeting) all land on "Me": only the call track is diarized. Recording the meeting on a phone and importing it (`clara import`) diarizes everyone, with no "Me".
- **Short or mid-chunk code-switching** is not handled (see 5.5).
- **Volume keys don't work** while a Multi-Output Device is the active output.
- **Bluetooth headphones** in a Multi-Output Device can drift or add latency. Clara Call Output keeps BlackHole as the clock with drift correction on the headphones.
- **Changing headset mid-call** is not followed: Clara Call Output holds the output in use at the start, so after unplugging it you hear nothing until the call ends (the recording continues).
- Call apps whose speaker setting is pinned to a specific device (not "system default") bypass BlackHole.
- **Track alignment** relies on both streams starting together in the same recorder process. There's no explicit sync correction for very long calls.
- **Tuned on a handful of calls.** The language and filter thresholds come from a few real Portuguese-heavy calls; keep `KEEP_AUDIO = true` for a while on new kinds of calls (mostly English, many speakers) to check them.

---

## 8. Extension points / roadmap ideas

Ordered roughly by value for effort:

1. **Audio fixtures:** the pure logic is unit-tested in `tests/`. Still missing: short EN, PT and mixed WAV clips with expected language tags, a test for the slug logic in `clara`, and running `transcribe.py <fixture-session>` in CI on macOS runners.
2. **More speaker names:** recurring voices are recognised (5.4). Still to do: the calendar invite's attendees in the header (candidates for unnamed speakers), and names from a Meet/Teams transcript by timestamp when one exists (Gemini's notes often have only a summary).
3. **Auto start/stop:** detect active calls (mic in use plus a known app frontmost, or app-specific signals) and run `clara start` and `clara stop` automatically. The menu bar plugin (4.4.1) already shows the recording state and starts/stops by hand.
4. **Finer code-switching:** use word-level timestamps (`word_timestamps=True`) and re-detect language on sub-segments where confidence drops, or split chunks at shorter pauses when the two languages compete closely.
5. **Loud bleed:** when speakers are used, drop "Me" segments whose text closely matches a time-overlapping "Others" segment (quiet bleed is already skipped). Diarizing the mic track too would cover in-person meetings.
6. **Structured output:** write a JSON sidecar (segments, language, confidence) next to the `.md`, for search or indexing tools.
7. **Search:** a `clara search <term>` command over `~/Calls/*.md` (ripgrep), or a small local index.
8. **Calendar titles:** fill in the title automatically from the current calendar event (EventKit via a small Swift helper).
9. **Packaging:** a Homebrew tap, or a single-binary Swift wrapper for recording (Core Audio process taps can capture app audio **without BlackHole** on macOS 14.4+, which would remove the virtual driver and Clara Call Output entirely). This is the biggest UX improvement available.

---

## 9. Suggested repo layout as it grows

```
clara/
├── bin/clara
├── src/clara/
│   ├── __main__.py      # CLI entry (replaces transcribe.py main)
│   ├── audio.py         # load_audio, silence check
│   ├── vad.py           # speech_chunks
│   ├── asr.py           # transcribe_chunk, score, language policy
│   ├── merge.py         # Line, merge
│   └── render.py        # markdown (+ json) writers
├── tests/
│   ├── fixtures/{en,pt,mixed}/
│   └── test_*.py
├── install.sh
├── pyproject.toml
├── README.md
└── ARCHITECTURE.md
```
