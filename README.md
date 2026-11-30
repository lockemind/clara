# Clara — local call transcripts (EN/PT)

Clara records your mic and the call audio as two separate tracks. After the call, it transcribes them **on your Mac**, using Whisper large-v3 on the Apple Silicon GPU. It works out which language each speaker is using, so switching between English and Portuguese mid-call works, and it tells the remote speakers apart. The result is one Markdown file per call in `~/Calls`, and the audio is deleted afterwards. A summary with next steps per person and references to look up is written next to it, by Claude or, for private calls, by a model on the Mac ([Summaries](#summaries)).

New here? [HOW-IT-WORKS.md](HOW-IT-WORKS.md) explains the whole system in plain terms.

```
**[03:12] Me** (pt): Então, sobre o deploy de amanhã…
**[03:18] Speaker 1** (en): Yes, we're fine to go ahead after the review.
**[03:24] Speaker 2** (en): I'll send the notes afterwards.
```

## 1. Install

```bash
cd clara && chmod +x install.sh clara && ./install.sh
```

The installer sets up ffmpeg, BlackHole (a virtual audio driver), SwitchAudioSource, and a Python environment with `sounddevice`, `mlx-whisper`, `silero-vad` and `pyannote.audio`. It also downloads the models once (see [Telling speakers apart](#telling-speakers-apart) for the one that needs a Hugging Face login). Apart from that one download, nothing uses the network. Installing BlackHole asks for your password, and you may need to log out and back in before it shows up. It writes a starter `~/.config/clara/config.toml` with every setting at its default (see [Config](#config)).

## 2. One-time audio setup

The other side's voice has to reach BlackHole while you still hear it. To set that up:

1. Open **Audio MIDI Setup**, click **+**, and choose **Create Multi-Output Device**.
2. Tick your headphones **first**, then **BlackHole 2ch**. Set **BlackHole 2ch** as the clock (**Primary Device**) and enable **Drift Correction** on the headphones.
3. Rename the device to **Calls Output**.
4. In Zoom, Teams, Meet, or Slack, set the speaker to **"Same as system"** (or the system default).

`clara start` switches the system output to *Calls Output* and `clara stop` switches it back, so you don't need to do this by hand. While the Multi-Output Device is active, the volume keys don't work. Adjust the volume inside the call app instead.

**Use headphones.** With speakers, your mic also picks up the other side, and their words would show up twice.

The first recording triggers a macOS microphone permission prompt for whichever app runs `clara`, such as Terminal or Raycast. Allow it.

## 3. Use

```bash
clara start "Client sync"   # begin recording
clara stop                  # stop; transcription runs in the background, notification when done
clara status                # recording? anything pending? (--json for scripts)
clara process               # run/retry transcription in the foreground
clara import FILE_OR_FOLDER # transcribe recordings made elsewhere (see below)
clara summarize CALL        # write a call's summary (--overwrite to replace one)
clara devices               # list audio device names (for the config)
clara doctor                # check the setup: tools, audio devices, model
```

Run `clara doctor` after the audio setup, and whenever a transcript is missing the other side. While recording, you get a notification if no call audio has been captured after 30 s, which usually means the system output isn't *Calls Output*.

### From the menu bar

With [SwiftBar](https://swiftbar.app) installed, Clara gets a menu bar item: `◯` when idle, a red `● 12m34s` while recording. **Start** opens a submenu with the summary modes: **Cloud summary**, **Private summary** (`--private`) and **No summary** (`--no-summary`), with your config's `SUMMARY` marked as the default. Each asks for the call title, which can be left empty. **Stop recording** is the same as `clara stop`. Under the menu, `clara status`'s warnings and the transcription queue are listed.

```bash
brew install --cask swiftbar   # without admin rights: add --appdir ~/Applications
./install.sh                   # links the plugin into SwiftBar's plugin folder
```

The menu starts the recorder through launchd rather than as a child of SwiftBar, which can't get microphone access: started from SwiftBar, both tracks record as silence.

To start and stop from a hotkey instead, bind `clara start` and `clara stop` to **Raycast** script commands or a **Shortcuts** "Run Shell Script" action.

### Scripting

`clara status --json` prints the same status as one JSON object: the state, the current session, warnings with stable codes, the transcription queue, and the calls folder. The fields and the rule for changing them are in [ARCHITECTURE.md §4.4.2](ARCHITECTURE.md). The plain text output is meant for people and may be reworded.

### Importing recordings

Recordings made elsewhere, such as talks recorded on your phone, get the same transcript, speaker labels and summary:

```bash
clara import ~/Documents/"Voice Recorder"          # every audio file in the folder (not subfolders)
clara import --private "Voice 261110_100416.m4a"   # --private, --cloud, --no-summary as on clara start
```

- **The originals are copied, never moved or changed.** The copy is deleted after transcription unless `KEEP_AUDIO = true`.
- A file already imported is skipped (recognised by its content, so renaming or moving it doesn't matter). Importing a folder again only picks up the new recordings.
- The start time comes from a `YYMMDD_HHMMSS` stamp in the file name (as phone recorders write it), otherwise from the file's metadata. The title is the file name.
- Everyone is on one track, so there is no "Me": speakers are **Speaker 1**, **Speaker 2**…, or names Clara knows.
- Nothing is transcribed while a call is recording: an import during a call waits until `clara stop`, and a long batch pauses before its next recording when a call starts.

From the menu bar, **Import recordings…** opens a file picker (several files at once) and does the same.

## Telling speakers apart

Everyone on the call track is labelled **Speaker 1**, **Speaker 2**… in order of first appearance. With only one remote person it stays **Others**. This uses the pyannote `speaker-diarization-community-1` model, which runs on the Mac like Whisper. It is free but gated, so it needs a one-time download with a Hugging Face account:

1. Sign in at huggingface.co, open [pyannote/speaker-diarization-community-1](https://huggingface.co/pyannote/speaker-diarization-community-1) and accept the terms.
2. Log in on the Mac: `~/.local/share/clara/venv/bin/hf auth login` (a browser sign-in, or a **Read** token from huggingface.co/settings/tokens).
3. Download the model: `~/.local/share/clara/venv/bin/python ~/.local/share/clara/transcribe.py --warmup`.

After that it runs offline, like the rest. Without the model, transcripts are still written, with every remote speaker as "Others" and a warning at the top. `DIARIZE = false` in the config turns it off.

Your own track is always **Me**.

### Names

Name a speaker once and Clara recognises their voice in later calls:

```bash
clara name 2026-10-22_1432_standup "Speaker 2" "Tokyo"
```

This renames Speaker 2 in that transcript and saves their voice to `~/.config/clara/voices.json`. In the next calls, a remote speaker whose voice is close enough to a saved one gets that name; anyone else stays "Speaker N". A transcript with unnamed speakers has the `clara name` command for it at the top. `clara voices` lists who Clara knows.

Each name you give adds a sample, so naming the same person in a couple of calls (different mics, rooms) makes recognition more reliable. If someone is named wrongly, rename them with `clara name <call> "Wrong Name" "Right Name"`; to forget a voice, delete its entry from `voices.json`.

## Summaries

After each transcript, Clara writes `~/Calls/<call>.summary.md` next to it. It has three sections: a short summary, next steps per person ("Me" is you) with timestamps, and references worth looking up (books, films, sites, products, talks). The transcript itself is never changed.

**Cloud summaries send the transcript text off the Mac.** The default, `SUMMARY = "cloud"`, sends it to Anthropic: Claude (`SUMMARY_MODEL`, default `claude-opus-5-5`) writes the summary through the `claude` CLI, with no tools and without your Claude Code settings. Audio never leaves the Mac.

Which Claude account pays for it is set by `SUMMARY_CLAUDE_CONFIG_DIR`, a Claude Code config folder. With separate work and personal logins (`CLAUDE_CONFIG_DIR="$HOME/.claude-work" claude`, often behind an alias), set the same folder in the config, because Clara doesn't see shell aliases:

```toml
SUMMARY_CLAUDE_CONFIG_DIR = "~/.claude-work"
```

Left empty, Clara uses `claude`'s default login. `clara doctor` shows which account summaries will use, or fails if it isn't logged in.

Choose per call:

```bash
clara start "Client sync"                # the config default (SUMMARY)
clara start --private "1:1 with Ana"     # local model: nothing leaves the Mac
clara start --no-summary "Interview"     # no summary
clara start --cloud "Stand-up"           # Claude, when the default is local or off
```

Write a summary later, for an older call or one recorded with `--no-summary`, or rewrite one after naming speakers:

```bash
clara summarize 2026-10-23_1431_stand-up --private                # local model
clara summarize 2026-10-23_1431_stand-up --cloud --allow-cloud    # Claude, for a call not recorded with a cloud summary
clara summarize 2026-10-23_1431_stand-up --private --overwrite    # replace the existing summary
```

Without a flag it uses `SUMMARY`, or cloud when `SUMMARY` is `off`. Two checks protect you from slips:

- **An existing summary is kept** unless you add `--overwrite` (the command exits 4 otherwise).
- **A call recorded as private or with no summary isn't sent to Claude by accident.** Each new transcript starts with front matter recording how it was recorded (`summary: local`). A cloud summary of a call recorded `local` or `off`, or one Clara can't tell (older transcripts whose `.raw/` folder is gone), asks `Send it to Claude anyway? [y/N]` in a terminal, and refuses without one (exit 3). `--allow-cloud` says yes up front. Private summaries are never checked.

`--background` runs the checks, returns, and notifies when the summary is written. Summaries run one at a time: a second one waits for the first, including the automatic one after a call.

From the menu bar, **Summarize a call ▸ Cloud summary (Claude)… / Private summary (on this Mac)…** opens a file picker in `~/Calls` and summarises in the background. If the call already has a summary it asks "Replace it?", and before sending a private call to Claude it asks again; Cancel is the default in both.

The local model (`LOCAL_SUMMARY_MODEL`, Qwen3-30B-A3B 4-bit, ~17 GB, runs on the GPU) needs a one-time download:

```bash
~/.local/share/clara/venv/bin/hf download mlx-community/Qwen3-30B-A3B-Instruct-2507-4bit
```

It is fast, but in tests it missed actions and invented some, so private summaries say so at the top. Check them against the transcript. A summary that fails is logged and notified; the transcript is kept either way.

## Config

Settings live in `~/.config/clara/config.toml` (or `$XDG_CONFIG_HOME/clara/config.toml`), in [TOML](https://toml.io). The installer writes one that lists every key at its default; delete a line to go back to the default. For example:

```toml
CALLS_DIR = "~/Calls"
MIC_DEVICE = "Jabra Evolve2 65"
PROMPT = "Acme, Kubernetes, onboarding portal"
KEEP_AUDIO = true
SUMMARY = "local"
```

- **`PROMPT`**: names and jargon that Whisper tends to misspell. Keep it short. It doesn't affect which language is chosen, but a long prompt can pull the wording towards itself.
- **`MIC_DEVICE`**: set this if you use a specific headset mic rather than the system default.
- **`KEEP_AUDIO = true`**: keeps the WAV files instead of deleting them.
- **`SILENCE_CHECK_SECONDS`**: how long to wait before warning that a track is still silent: no call audio, or a mic that delivers nothing (default `30`, `0` turns it off).
- **`DIARIZE = false`**: don't tell the remote speakers apart (everyone is "Others"). `DIARIZATION_MODEL` picks the speaker model.
- **`SUMMARY`**: `cloud` (default), `local` or `off`; see [Summaries](#summaries). `SUMMARY_MODEL` and `LOCAL_SUMMARY_MODEL` pick the models, and `SUMMARY_CLAUDE_CONFIG_DIR` the Claude account.

The rules: strings go in quotes; `SWITCH_OUTPUT`, `KEEP_AUDIO` and `DIARIZE` are `true` or `false` (not `1`/`0`); a path may start with `~` for your home folder, but `$HOME` and other variables are not expanded. A key Clara doesn't know, a wrong type or a file that isn't valid TOML stops every `clara` command with a message naming the file and the problem, so a typo is never silently ignored. Environment variables don't override the file.

**Upgrading from the bash config.** Clara used to read `~/.config/clara/config` as bash. That file is no longer read: until `config.toml` exists, `clara` stops and says so. Nothing is converted for you, and the old file is left alone. Write each setting you changed into `config.toml`: quote the strings, turn `1`/`0` into `true`/`false`, and `$HOME/…` into `~/…`.

## How it works

1. **Record:** `record.py` records `me.wav` and `others.wav` as mono files under `~/Calls/.raw/<session>/`.
2. **Split:** Silero VAD splits each track at pauses, into chunks of 28 s or less. On the call track, pyannote finds who spoke when, and chunks are also cut where the speaker changes. Mic chunks that are much quieter than the call audio at the same moment are leaked call audio and are skipped.
3. **Detect and transcribe:** Whisper scores the language of every chunk. The language is then chosen per speaker over the whole call: a chunk's vote grows with its length and switching language has a cost, so a one-second "ok" can't flip a Portuguese conversation into English, while one clear English sentence of about 5 s or more does switch. Likely hallucinations (subtitle credits, a "Thank you." over silence, low-confidence text, "Mm-hmm") are dropped and listed in the log.
4. **Merge:** each speaker's lines are joined into turns, and the turns are ordered by when they start. Someone else's short "ok" no longer cuts your sentence in two.
5. **Clean up:** the session folder is deleted once the transcript is written. If transcription fails, the audio is kept and retried on the next run, up to 3 times. After that, `clara process` retries it. The log is at `~/Calls/.raw/process.log`.
6. **Summarize:** unless the call was started with `--no-summary` (or `SUMMARY` is `off`), Claude or the local model writes `<call>.summary.md` from the transcript.

## Tests

The unit tests cover the merge, language-choice, hallucination and retry logic. They need no audio or model:

```bash
~/.local/share/clara/venv/bin/python -m unittest discover tests
```

Speed: an hour-long call typically takes a few minutes on an M-series Mac. If that's too slow, set `MODEL="mlx-community/whisper-large-v3-turbo"`.

> Recording people without their consent can be illegal in Portugal and elsewhere, so tell participants at the start of the call.
