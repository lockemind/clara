# Clara — local call transcripts (EN/PT)

Clara records your mic and the call audio as two separate tracks. After the call, it transcribes them **on your Mac**, using Whisper large-v3 on the Apple Silicon GPU. It works out which language each speaker is using, so switching between English and Portuguese mid-call works, and it tells the remote speakers apart. The result is one Markdown file per call in `~/Calls`, and the audio is deleted afterwards. If you choose, a summary with next steps per person and references to look up is written next to it: privately on the Mac, or by a cloud model you pick ([Summaries](#summaries), and [What leaves your Mac](#what-leaves-your-mac)).

New here? [HOW-IT-WORKS.md](HOW-IT-WORKS.md) explains the whole system in plain terms.

```
**[03:12] Me** (pt): Então, sobre o deploy de amanhã…
**[03:18] Speaker 1** (en): Yes, we're fine to go ahead after the review.
**[03:24] Speaker 2** (en): I'll send the notes afterwards.
```

## What you need

- **A Mac with Apple Silicon** (M1 or later) on **macOS 14 Sonoma** or later.
- **[Homebrew](https://brew.sh)**, and the Xcode Command Line Tools (`xcode-select --install`; Homebrew asks for them): Clara builds a small audio helper from source.
- **About 5 GB of disk**: the Python environment (1.8 GB) and the Whisper model (about 3 GB download), both once. Private summaries with the default local model need about 17 GB more, only if you choose them.
- **Headphones.** With speakers, your mic also picks up the other side, and their words show up twice.
- **Optional: a free [Hugging Face](https://huggingface.co) account**, to tell the remote speakers apart ([below](#telling-speakers-apart)). Without it, everyone on the other side is "Others".
- **English and European Portuguese** work out of the box, including switching mid-call. Other languages: see [Languages](#languages).

**Privacy at a glance.** Recording, transcription and speaker recognition run on your Mac and never use the network; audio and voice fingerprints never leave it. Only a **cloud summary**, if you choose one, sends the call's transcript text, and only to the provider you picked. Nothing is sent until you choose. Details: [What leaves your Mac](#what-leaves-your-mac).

## 1. Install

```bash
brew tap lockemind/clara https://github.com/lockemind/clara
brew trust lockemind/clara          # Homebrew loads formulae from a tap only once you trust it
brew install clara
clara setup
```

On macOS older than 14.2, also install BlackHole, the virtual audio device Clara captures the call through there: `brew install --cask blackhole-2ch` (it asks for your password; log out and back in if it doesn't show up).

`clara setup` prepares everything besides the code, each step only when it is missing: the Python environment in `~/.local/share/clara` (every package at the exact version in `requirements.lock`, checked by hash), a starter `~/.config/clara/config.toml` with every setting at its default ([Config](#config)), the Whisper model, and the menu bar item if [SwiftBar](#from-the-menu-bar) is installed. Then it asks how you want summaries written; until you choose, calls get no summary. Run it again any time: it repairs whatever went missing and lets you change the summary.

To upgrade: `brew upgrade clara`, then `clara setup`. `clara --version` says what is installed.

**From source** (to work on Clara): `git clone https://github.com/lockemind/clara && cd clara && ./install.sh`. It installs the Homebrew packages, copies the app to `~/.local/share/clara`, and runs the same setup. After editing, `./install.sh --update` installs your changes in a few seconds, and `clara --version` names the commit.

## 2. One-time audio setup

On macOS 14.2 and later there is nothing to set up. Clara records the other side with a **process tap**: it hears whatever your Mac plays, before it reaches your headphones, so any headset works, the system output is never changed, and switching headsets mid-call doesn't stop the recording. It records every app's sound, so a notification or music playing during the call lands in the recording too.

The first recording triggers two macOS prompts for whichever app runs `clara` (Clara's menu bar app, or Terminal or Raycast): the **microphone**, and **recording system audio**. Allow both, ideally with a short test recording before your first real call, since the first seconds go by while macOS asks. If the call audio stays silent, check System Settings → Privacy & Security → Screen & System Audio Recording.

**Through BlackHole instead** (`CAPTURE = "blackhole"`, and automatically on macOS older than 14.2): the other side's voice has to reach BlackHole while you still hear it. In Zoom, Teams, Meet, or Slack, set the speaker to **"Same as system"**. `clara start` builds an output called **Clara Call Output** from whatever you are listening on plus BlackHole, and switches the system output to it; `clara stop` switches back and deletes it. While it is the output, the volume keys don't work: adjust the volume inside the call app instead. If the output you are using already reaches BlackHole (a Multi-Output Device you built yourself), Clara records through it and changes nothing. To route audio yourself, set `SWITCH_OUTPUT = false`.

## 3. Use

```bash
clara start "Client sync"   # begin recording
clara stop                  # stop; transcription runs in the background, notification when done
clara status                # recording? anything pending? (--json for scripts)
clara process               # run/retry transcription in the foreground
clara import FILE_OR_FOLDER # transcribe recordings made elsewhere (see below)
clara summarize CALL        # write a call's summary (--private or --cloud; --overwrite to replace one)
clara setup                 # prepare or repair what Clara needs, then choose the summary after each call
clara devices               # list audio input names, exactly as MIC_DEVICE (and CAPTURE_DEVICE) take them
clara doctor                # check the setup: tools, audio devices, models, summary providers
clara --version             # which version is installed, and from which commit
```

Run `clara doctor` after the audio setup, and whenever a transcript is missing the other side. While recording, you get a notification if no call audio has been captured after 30 s, which usually means the call app's speaker isn't set to the system default.

### From the menu bar

`clara setup` installs **Clara.app** in `~/Applications` and opens it: a menu bar item showing `◯` when idle, a red `● 12m34s` while recording, and `⚠` if a recording ended unexpectedly. **Start** opens a submenu with the summary modes: **Cloud summary (…)**, named after your cloud provider (`--cloud`), **Private summary** (`--private`) and **No summary** (`--no-summary`), with your config's `SUMMARY` marked as the default. Each asks for the call title, which can be left empty. **Stop recording** is the same as `clara stop`. The menu also lists `clara status`'s warnings and the transcription queue, and has **Start at login** (on until you untick it) and the installed version.

Two one-time prompts:

- **The first time setup signs the app**, macOS asks for your login password to use the "Clara Local Signing" certificate that setup created for you. Type it and choose **Always Allow**. The app is signed with your own certificate so that it keeps its microphone permission when Clara is upgraded; an app built from source without one would ask again after every upgrade.
- **The first recording you start from the app** asks for microphone access for "Clara". Allow it.

The SwiftBar plugin still works if you use [SwiftBar](https://swiftbar.app) (`clara setup` links it into SwiftBar's plugin folder); it starts the recorder through launchd, since SwiftBar can't get microphone access. It will be removed now that the app does the same.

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
3. Run `clara setup` again: it downloads the speaker model (about 60 MB).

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

After each transcript, Clara can write `~/Calls/<call>.summary.md` next to it. It has three sections: a short summary, next steps per person ("Me" is you) with timestamps, and references worth looking up (books, films, sites, products, talks). The transcript itself is never changed.

**Nothing is summarised until you choose.** `clara setup` asks; run it again any time:

```
$ clara setup
After each call, write a summary:
  1) local  private: written on this Mac, nothing is sent
  2) cloud  the transcript is sent to a provider you choose
  3) off    no summary (clara summarize can still write one later)
```

It then asks who writes that kind of summary, the model and, for a server, its address, and sets just those lines in `config.toml`. Until `SUMMARY` is set, `clara start` and `clara import` remind you: "Summaries are off until you choose: run clara setup."

There are two kinds, and each has its own provider:

| Mode | Flag | Providers (`SUMMARY_CLOUD_PROVIDER` / `SUMMARY_LOCAL_PROVIDER`) |
|---|---|---|
| `local`: private | `--private` | `mlx` (default): a model Clara runs itself on the GPU. `openai-compatible`: a server **on this Mac**, such as Ollama or LM Studio |
| `cloud` | `--cloud` | `claude-cli` (default): Claude through the `claude` CLI and your Claude Code login. `anthropic`: the Anthropic API with an API key. `openai-compatible`: any server at a base URL you give |

A private summary can only reach this Mac: `SUMMARY_LOCAL_BASE_URL` must be on `localhost`, `127.0.0.1` or `::1`, and anything else stops Clara with a message before anything is sent. A cloud provider set to one of those addresses counts as local too, and is never asked about. Clara trusts a server on those addresses: if it passes requests on to somewhere else, they leave the Mac.

Choose per call:

```bash
clara start "Client sync"                # the config default (SUMMARY)
clara start --private "1:1 with Ana"     # private: nothing leaves the Mac
clara start --no-summary "Interview"     # no summary
clara start --cloud "Stand-up"           # the cloud provider, when the default is local or off
```

Write a summary later, for an older call or one recorded with `--no-summary`, or rewrite one after naming speakers:

```bash
clara summarize 2026-10-23_1431_stand-up --private                # private
clara summarize 2026-10-23_1431_stand-up --cloud --allow-cloud    # cloud, for a call not recorded with a cloud summary
clara summarize 2026-10-23_1431_stand-up --private --overwrite    # replace the existing summary
```

Without a flag it uses `SUMMARY`; when that is `off` or not chosen it asks you to add `--private` or `--cloud`, and sends nothing. Two checks protect you from slips:

- **An existing summary is kept** unless you add `--overwrite` (the command exits 4 otherwise).
- **A call recorded as private or with no summary isn't sent to the cloud by accident.** Each new transcript starts with front matter recording how it was recorded (`summary: local`). A cloud summary of a call recorded `local` or `off`, or one Clara can't tell (older transcripts whose `.raw/` folder is gone), asks `Send it to <where> anyway? [y/N]` in a terminal, naming the provider (for example "Claude (the Anthropic API)" or `llm.example.com`), and refuses without one (exit 3). `--allow-cloud` says yes up front. Private summaries are never checked.

`--background` runs the checks, returns, and notifies when the summary is written. Summaries run one at a time: a second one waits for the first, including the automatic one after a call.

From the menu bar, **Summarize a call ▸ Cloud summary (…)… / Private summary (on this Mac)…** opens a file picker in `~/Calls` and summarises in the background. If the call already has a summary it asks "Replace it?", and before sending a private call to the cloud it asks again; Cancel is the default in both.

The top of each summary says who wrote it, e.g. "Written by claude-opus-5-5 through the Anthropic API" or "Written by qwen3 at 127.0.0.1". A summary that fails (no key, the server down, the transcript too long for the model) writes nothing: it is logged and notified, the transcript is kept, and `clara summarize` retries it.

### Providers

**`claude-cli`** runs `claude -p` with `SUMMARY_CLOUD_MODEL` (default `claude-opus-5-5`), with no tools and without your Claude Code settings. Which Claude account it uses is set by `SUMMARY_CLAUDE_CONFIG_DIR`, a Claude Code config folder. With separate work and personal logins (`CLAUDE_CONFIG_DIR="$HOME/.claude-work" claude`, often behind an alias), set the same folder in the config, because Clara doesn't see shell aliases:

```toml
SUMMARY_CLAUDE_CONFIG_DIR = "~/.claude-work"
```

Left empty, Clara uses `claude`'s default login. `clara doctor` shows which account summaries will use.

**`anthropic`** calls the Anthropic API directly with Clara's own key, and ignores `ANTHROPIC_API_KEY`, `ANTHROPIC_BASE_URL` and other tools' logins. **`openai-compatible`** sends one chat completion to `<base URL>/chat/completions`, e.g.:

```toml
SUMMARY = "local"
SUMMARY_LOCAL_PROVIDER = "openai-compatible"
SUMMARY_LOCAL_BASE_URL = "http://localhost:11434/v1"
SUMMARY_LOCAL_MODEL = "qwen3:30b"
```

**API keys never go in `config.toml`** (a key there is an error). Clara reads each from an environment variable, else from the macOS Keychain, where `clara setup` offers to store it (typed into the system's `security` tool, never echoed or written to a file):

| Provider | Variable | Keychain item (service `clara`, account) |
|---|---|---|
| `anthropic` | `CLARA_ANTHROPIC_API_KEY` | `anthropic` |
| cloud `openai-compatible` (optional) | `CLARA_OPENAI_API_KEY` | `openai-compatible` |
| local `openai-compatible` (optional) | `CLARA_LOCAL_OPENAI_API_KEY` | `openai-compatible-local` |

Summaries started from the menu bar don't see your shell's variables, so use the Keychain for those.

**`mlx`**, the default private provider, runs `SUMMARY_LOCAL_MODEL` (Qwen3-30B-A3B 4-bit, ~17 GB, on the GPU), which needs a one-time download:

```bash
~/.local/share/clara/venv/bin/hf download mlx-community/Qwen3-30B-A3B-Instruct-2507-4bit
```

It is fast, but in tests it missed actions and invented some, so private summaries, whichever local provider wrote them, say so at the top. Check them against the transcript.

### What leaves your Mac

Recording, transcription and speaker recognition never use the network. Audio and voice fingerprints never leave the Mac.

Only a **cloud** summary sends anything, and only to the cloud provider you chose: Anthropic for `claude-cli` and `anthropic`, or the base URL's server for `openai-compatible`. It sends the fixed summary prompt and the call's transcript text, without its front matter, and nothing else. An API key goes only to its own provider.

A call is sent only if it was recorded as cloud (`SUMMARY = "cloud"`, which `clara setup` sets only after showing this and asking, or `--cloud`), or you said yes for that call (`--allow-cloud`, or `y` / **Send anyway**). With no choice made, nothing is sent. `clara doctor` contacts nothing off the Mac either.

## Languages

`LANGS` lists the languages Clara chooses from, comma-separated (default `"en,pt"`). Whisper scores every chunk only against these, and picks one per speaker over the whole call. For a call in one language, `LANGS = "en"` skips the choice; for others, use their codes, e.g. `LANGS = "en,es"` (Whisper knows about 100).

English and European Portuguese are what Clara is tuned for. In other languages transcription works, but two parts were written for these two: the filter that drops text Whisper invents over silence (it knows phrases like "Thanks for watching" and "Obrigado por assistir"), and the summary prompt, which says speech may be in English and European Portuguese. Expect a few more stray lines and check summaries more closely.

## Config

Settings live in `~/.config/clara/config.toml` (or `$XDG_CONFIG_HOME/clara/config.toml`), in [TOML](https://toml.io). `clara setup` writes one that lists every key at its default; delete a line to go back to the default. For example:

```toml
CALLS_DIR = "~/Calls"
MIC_DEVICE = "Jabra Evolve2 65"
PROMPT = "Acme, Kubernetes, onboarding portal"
KEEP_AUDIO = true
SUMMARY = "local"
```

- **`LANGS`**: the languages to choose from ([Languages](#languages)).
- **`PROMPT`**: names and jargon that Whisper tends to misspell. Keep it short. It doesn't affect which language is chosen, but a long prompt can pull the wording towards itself.
- **`MIC_DEVICE`**: set this if you use a specific headset mic rather than the system default.
- **`CAPTURE`**: how the other side is recorded: `"tap"` (the default; macOS 14.2 and later) or `"blackhole"` ([audio setup](#2-one-time-audio-setup)). `CAPTURE_DEVICE` and `SWITCH_OUTPUT` apply only to BlackHole.
- **`KEEP_AUDIO = true`**: keeps the WAV files instead of deleting them.
- **`SILENCE_CHECK_SECONDS`**: how long to wait before warning that a track is still silent: no call audio, or a mic that delivers nothing (default `30`, `0` turns it off).
- **`DIARIZE = false`**: don't tell the remote speakers apart (everyone is "Others"). `DIARIZATION_MODEL` picks the speaker model.
- **`SUMMARY`**: `cloud`, `local` or `off`; not set until you choose (`clara setup`), which means `off`. See [Summaries](#summaries). Each mode that writes a summary has a provider, model and base URL: `SUMMARY_CLOUD_PROVIDER`, `SUMMARY_CLOUD_MODEL`, `SUMMARY_CLOUD_BASE_URL` and `SUMMARY_LOCAL_PROVIDER`, `SUMMARY_LOCAL_MODEL`, `SUMMARY_LOCAL_BASE_URL`; `SUMMARY_CLAUDE_CONFIG_DIR` picks the Claude account for `claude-cli`. Older configs that set `SUMMARY_MODEL` or `LOCAL_SUMMARY_MODEL` stop with the new name to use.

The rules: strings go in quotes; `SWITCH_OUTPUT`, `KEEP_AUDIO` and `DIARIZE` are `true` or `false` (not `1`/`0`); a path may start with `~` for your home folder, but `$HOME` and other variables are not expanded. A key Clara doesn't know, a wrong type or a file that isn't valid TOML stops every `clara` command with a message naming the file and the problem, so a typo is never silently ignored. Environment variables don't override the file.

## How it works

1. **Record:** `record.py` records `me.wav` and `others.wav` as mono files under `~/Calls/.raw/<session>/`.
2. **Split:** Silero VAD splits each track at pauses, into chunks of 28 s or less. On the call track, pyannote finds who spoke when, and chunks are also cut where the speaker changes. Mic chunks that are much quieter than the call audio at the same moment are leaked call audio and are skipped.
3. **Detect and transcribe:** Whisper scores the language of every chunk. The language is then chosen per speaker over the whole call: a chunk's vote grows with its length and switching language has a cost, so a one-second "ok" can't flip a Portuguese conversation into English, while one clear English sentence of about 5 s or more does switch. Likely hallucinations (subtitle credits, a "Thank you." over silence, low-confidence text, "Mm-hmm") are dropped and listed in the log.
4. **Merge:** each speaker's lines are joined into turns, and the turns are ordered by when they start. Someone else's short "ok" no longer cuts your sentence in two.
5. **Clean up:** the session folder is deleted once the transcript is written. If transcription fails, the audio is kept and retried on the next run, up to 3 times. After that, `clara process` retries it. The log is at `~/Calls/.raw/process.log`.
6. **Summarize:** for a call recorded `cloud` or `local`, that mode's provider writes `<call>.summary.md` from the transcript.

Speed: an hour-long call typically takes a few minutes on an M-series Mac. If that's too slow, set `MODEL = "mlx-community/whisper-large-v3-turbo"`.

## Uninstall

```bash
brew uninstall clara                # or, from source: rm ~/.local/bin/clara
rm -rf ~/.local/share/clara         # the Python environment (and, from source, the app)
```

That leaves your transcripts in `~/Calls`, your settings and known voices in `~/.config/clara`, the models in `~/.cache/huggingface`, and API keys in the Keychain (service `clara`): delete those too if you want them gone. BlackHole, if you installed it, stays until `brew uninstall --cask blackhole-2ch`.

## Development

The unit tests cover the merge, language-choice, hallucination and retry logic, the config, the status and the providers. They need no audio or model:

```bash
~/.local/share/clara/venv/bin/python -m unittest discover tests
```

[ARCHITECTURE.md](ARCHITECTURE.md) explains how and why; `openspec/specs/` says what Clara must do.

> Recording people without their consent can be illegal in Portugal and elsewhere, so tell participants at the start of the call.
