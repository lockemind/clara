# Path to a public Clara

**Status:** open (phase 0 done; phase 1 done 2026-11-30: `toml-config`, `status-json` and the notification-quoting bugfix installed and archived; phase 2 done 2026-12-03: `summary-providers` installed and archived, with `SUMMARY` off until `clara setup` and four providers; 2026-12-04: `auto-call-output` installed and archived, so the manual Multi-Output Device step and `switchaudio-osx` are gone; phases 3 to 5 not started; 2026-12-04: `lockemind/clara` public, `v0.1.0` tagged, formula checksum filled and checked by installing from GitHub through a local tap)

## Problem

Clara works on one machine, for one person. We want to publish it for other developers on macOS, and on the way remove the parts that only work because of how this machine is set up: the copy-into-`~/.local/share` install, the hand-built audio routing, the SwiftBar plugin that parses CLI prose, and a summary step that knows only two backends.

## Decisions

Taken on 2026-11-20.

| Topic | Decision |
|---|---|
| Audience | Developers comfortable with a terminal and Homebrew. No support for non-technical users. |
| History | The public repo starts from one clean commit under a personal identity. This repo is that clean start: one commit, no remote yet. The full history is not in it, so every commit made here from now on is public history. |
| Config format | TOML replaces the bash-sourced config file, with Python owning the defaults. The existing config format breaks, on purpose, while there is only one user. |
| Internal docs | Publish `docs/initiatives/` and `openspec/changes/archive/`, scrubbed. |
| Licence | MIT (matches every Python dependency). Confirmed by the owner on 2026-12-04. |
| Install | A Homebrew tap replaces `install.sh` copying files. |
| Switchable models | The summary step only. Transcription and diarization stay local (Whisper on MLX, pyannote). |
| Summary backends | Four, all in the first public version: OpenAI-compatible endpoint, Anthropic API, `claude` CLI, in-process MLX. |
| Privacy default | Neither local nor cloud is privileged: first-run setup asks. |
| Menu bar | A native Swift menu-bar app replaces SwiftBar. It is a shell over the CLI and holds no rules of its own. |
| App distribution | Built from source by the tap. No Developer ID, no notarization. |
| Capture | Replace BlackHole with Core Audio process taps, after the app ships and after a spike. |

## Findings

Three explorations ran: a release-readiness audit of the tree and full history, a map of dependencies and model seams, and web research on native capture, app architecture and distribution.

### What blocks publishing

- A work email is the author and committer of all 60 commits of the original history, and the nine oldest carry an employer name in the author field. Only a history rewrite or a fresh history fixes this. Fixed here by the fresh start: this repo's single commit uses a GitHub noreply address.
- `install.sh:47` writes an example `PROMPT` containing an employer name and what looks like a client and project name into every new user's config. `clara:30` already has a neutral example.
- `docs/initiatives/2026-10-27-garbled-call-track.md` (lines 7, 35, 36) names a colleague, a real session name and a personal to-do.
- There is no LICENSE.
- Smaller personal details: the owner's first name and a description of personal recordings in the audio-import change (`proposal.md:5`, `tasks.md:26`, `design.md`), a count of local transcripts in the summarize-from-menu `design.md:10`, and headset and laptop model names in the garbled-track initiative.
- No credentials were found in the tree or in history. No absolute `/Users/...` paths, no transcript text, no audio or binaries in history.

Not checked, and only the owner can: whether the example names in tests and docs ("Ana", "Rui") are real colleagues, and whether the employer has a claim on a side project built under a work identity. **Settle the second before publishing.**

### What a stranger would trip over

- `README.md:16` says `cd clara` with no clone step, and has an "Upgrading from `call-transcripts`" section that applies to one machine.
- `README.md:47` and `ARCHITECTURE.md:363` put drift correction on BlackHole. The measured, correct setup is BlackHole as clock with drift correction on the headset.
- Requirements are not stated up front: Apple Silicon, Homebrew, about 3 GB for Whisper and about 17 GB for the local summary model, a Hugging Face account for the gated pyannote model.
- `SUMMARY="cloud"` is the default, so a new user's transcripts leave the machine unless they change it.
- `LANGS="en,pt"` is the default, and the hallucination word lists and summary prompt assume English and Portuguese.
- Tests are documented as running only from the installed venv.

### Hacks and fragile spots

- **Install.** `install.sh` copies four files with no version marker. The venv is created only if missing and the config template is written once, so it already lacks `LOCAL_SUMMARY_MODEL` and `DIARIZATION_MODEL`.
- **Config.** The config file is sourced by bash. Python sees only exported keys, and the export list is repeated at `clara:82`, `:186` and `:248`. `clara-menu.sh:98-99` sources it again with its own copy of the defaults.
- **`DIARIZATION_MODEL`.** It is in none of the export lists, so setting it in the config does nothing. This is specified, not a bug: `openspec/specs/configuration/spec.md:41` and `ARCHITECTURE.md:345` both say "environment only". Changing it means modifying that requirement.
- **Bug.** `doctor` checks a hard-coded pyannote cache path (`clara:290`), whatever the diarization model is.
- **Status is prose.** `clara-menu.sh` decides its state by matching the wording of `clara status`. There is no machine-readable status, session state or transcription progress.
- **Process management.** `nohup … &`, a pid file checked with `kill -0`, a fixed `sleep 1.5` start check, and `is_running` implemented twice (bash and Python).
- **Mic permission.** The menu starts the recorder through a temporary launchd job (`clara-menu.sh:18-48`) so the microphone grant attaches to the right process.
- **Notifications.** Messages are interpolated into AppleScript (`clara:46`, `transcribe.py:134`). A double quote in a call title probably breaks it (inferred, not run).
- **Audio routing.** BlackHole plus a Multi-Output Device built by hand in Audio MIDI Setup, with the system output switched by name on start and restored on stop. `clara devices` lists avfoundation names while `record.py` opens PortAudio names. *Fixed 2026-12-04 (`fix-device-names`): both list and check through `record.py`.*
- **Duplicated rules.** The session slug rule (`clara:109`, `transcribe.py:811-813`) and the `~/Calls` default (three places).

### Summary seam

`summarize` (`transcribe.py:670-689`) dispatches to `ask_claude` (a `claude -p` subprocess) or `ask_local` (mlx-lm). Swapping the backend is easy: both are prompt in, Markdown out.

The harder part is that the mode value is also the consent value. `cloud` means "Claude via the CLI" in the consent text (`transcribe.py:703-707`, `:731`), the menu labels (`clara-menu.sh:116`, `:129`), the transcript front matter, the `doctor` checks and the exit-code-3 flow. Adding providers means separating *where it runs* (what consent is about) from *which provider runs it*.

### Native app

A native app must replicate: the state icon with elapsed time and status warnings, the Start submenu with summary modes and a title prompt, stop, import with a file picker, summarize with the exit-code 3 (consent) and 4 (overwrite) retry flow, and opening the calls folder.

- Comparable open-source recorders are SwiftUI menu-bar agents. `MenuBarExtra` is the default choice; its known limits are no programmatic open/close and a blocking `.menu` style.
- An app with its own `NSMicrophoneUsageDescription` may make the launchd workaround unnecessary, but only if the app is the responsible process for the recorder. Not verified.
- Bundling Python into a signed app is a known notarization problem. Keeping the pipeline out of process avoids it, and building from source avoids Gatekeeper altogether.
- A locally built app is ad hoc signed. An Apple support engineer confirms on the developer forums that ad hoc signed code has no stable identity, so the system cannot tell a rebuilt app from a new one and asks again (said for Screen Recording; microphone and System Audio Recording use the same mechanism, inferred). Expect a new prompt, or a silent denial, after every upgrade. One blog post reports that a self-signed certificate keeps grants across rebuilds; unverified.

### Native capture

- Core Audio process taps (`AudioHardwareCreateProcessTap`) capture system or per-process audio with no virtual driver. Sources disagree on the floor: macOS 14.2 or 14.4. Plan for 14.4.
- The only permission is System Audio Recording (`NSAudioCaptureUsageDescription`), not Screen Recording. ScreenCaptureKit needs Screen Recording, which re-prompts on recent macOS, so taps are the better fit.
- A missing or denied permission fails silently: every call succeeds and the buffers are zeros. Clara's existing silence check becomes more important, not less.
- Reported pitfalls: the tap must be rebuilt when the default device changes, Bluetooth headsets switching profile, and browser calls producing audio from helper processes (so capture all output, not one PID).
- For a CLI, the permission attaches to the terminal that launched it.
- Mic and tap can share one aggregate device and one clock. No measured comparison against the current two-stream PortAudio recorder was found.
- Reference implementations: AudioCap (sample), AudioTee (CLI that streams PCM).

Apple's documentation pages could not be read by the research tooling, so the Apple API details above come from project READMEs and forum posts. Re-check them before building.

### Distribution

- A Homebrew formula builds from source, so it is never quarantined and needs no signing.
- The official cask repository now requires signed, notarized apps. An own tap has no such rule.
- Homebrew 6.0 (June 2026) asks users to trust a third-party tap explicitly before it runs. One more line in the install steps.
- Dependency licences do not block publishing. BlackHole (GPL-3.0) and ffmpeg are installed by the user, not shipped. The pyannote model is gated per user and believed to be CC-BY-4.0; confirm on its model page.

### Packaging spikes (desk research, 2026-11-26)

Two phase 3 assumptions were checked by reading docs and existing formulae, and by looking at this Mac's toolchain. Nothing was built.

**A Python venv from a tap.** An own tap may run `pip`: Homebrew's packaging rules are written for homebrew-core and leave other trade-offs to third-party taps. A strict formula is still a poor fit:
- It needs every package as a checksummed `resource`, built from source, so torch and MLX would mean a long build or a hand-kept list of wheels tied to one macOS.
- Each upgrade reinstalls into a new versioned folder, so the whole venv (1.7 GB today, torch 582 MB of it) downloads again every time.
- `requirements.txt` pins only top-level packages. torch and torchaudio come in unpinned through pyannote and silero-vad, so any packaging needs a full lock file first.
- The ML formulae that exist (`openai-whisper`, `mlx`, `mlx-lm`) are in homebrew-core and build on core's own `pytorch` and current Python, not 3.12. No tap was found that installs an ML stack from PyPI.

Recommended shape: the formula installs the scripts, builds the `clara-audio` helper with `swiftc`, and declares ffmpeg and Python (`switchaudio-osx` was dropped by `auto-call-output`), and a `clara setup` command builds the venv with `uv` from a lock file. Upgrades are fast and the venv is rebuilt only when the lock changes. Open points:
- `brew uninstall` does not remove a venv that lives outside the formula's folder.
- `brew audit --strict` may object to building the venv during install.
- Not confirmed whether the post-install sandbox allows network access.

`clara setup` is also where `summary-providers` puts the first-run question, so the two fit together.

**The Swift app without Xcode.** Yes, for an app made only of code. The Command Line Tools here have Swift 6.4 and the macOS 26 SDK with SwiftUI and AppKit. `actool` and `ibtool` are missing, so there can be no asset catalogs or storyboards.

The recipe:
1. `swift build -c release`.
2. Assemble `Clara.app/Contents/{MacOS,Resources}` by hand.
3. Write an `Info.plist` with `LSUIElement` and the usage descriptions.
4. Use an `.icns` icon.
5. Run `codesign -s -`.

Several open-source menu-bar apps build this way. homebrew-core's Swift formulae declare `depends_on xcode: :build`; that is core's convention, not something a tap needs (inferred). No formula was found that builds a SwiftUI `.app`, and a formula would need a caveat to link the app into `/Applications`.

The real cost is permissions: see *Native app* above. Grants reset on each upgrade unless the app is signed with a stable identity.

### Wrong turns

- The first instinct for "configurable cloud and local models" was a provider interface across transcription, diarization and summary. The seam map argued against it: language identification uses mlx-whisper internals and shares the ASR model, the hallucination filter depends on Whisper-only fields, and `voices.json` stores embeddings with no model id. Scope was cut to the summary step, where the interface is a string in and a string out.
- `DIARIZATION_MODEL` not reaching Python was first filed as a `bugfix`. The configuration spec requires exactly that behaviour, so a reproduce check has nothing to fail against. It also would have added a key to three export lists that the config change deletes. It moved into the config change.
- "Replace SwiftBar with a native app" first read as a rewrite of the recorder too. Kept as a shell over the CLI; native capture is a separate, later phase behind a spike.

## Plan

Each phase that changes behaviour is one or more OpenSpec changes. Phases 1 to 3 can be released on their own; 4 and 5 build on the status contract from phase 1.

### Phase 0: clean-up in this repo (no behaviour change), done 2026-11-20

- Replace the `PROMPT` example in `install.sh:47`.
- Scrub the garbled-track initiative and the audio-import and summarize-from-menu archives: names, session names, device models, personal recordings.
- Generalise the machine-specific parts of `CLAUDE.md`. `openspec/config.yaml` and the custom schemas were left as they are: their privacy rules apply to any user.
- Fix the drift-correction wording in `README.md` and `ARCHITECTURE.md`.
- Add `LICENSE`.

### Phase 1: foundations (OpenSpec changes)

In this order, because the status contract and the providers both sit on the config.

- `spec-driven`: one definition of config, in TOML. Python owns the defaults and the CLI and the menu read them from one place, so the three export lists and the second default table go away. `DIARIZATION_MODEL` becomes an ordinary key, and `doctor` checks the configured model's cache path. To settle in the design: what happens to an existing bash config, how the bash CLI gets its values, and the rule for `~` and `$HOME` in paths.
- `spec-driven`: a machine-readable contract, `clara status --json` (state, session, elapsed, warnings, pending and failed counts) and JSON for the summarize outcomes that today are exit codes plus a first line of text. It also carries what a menu needs from the config (the calls folder, the default summary mode), since a native app cannot read the config the way the SwiftBar plugin sources it today.
- `bugfix`: notification quoting, after reproducing it. Reproduced on 2026-11-30, and worse than a missing notification: a crafted title (an imported file's name) ran shell commands. Fixed by passing notification text to `osascript` as an argument.

### Phase 2: summary providers (OpenSpec change, `spec-driven`)

- A provider setting separate from the consent setting. Each provider declares whether it is local or cloud; an OpenAI-compatible endpoint on localhost counts as local, anything else as cloud.
- Four providers: OpenAI-compatible HTTP (base URL, model, key), Anthropic API, `claude` CLI, in-process MLX.
- HTTP clients on the standard library where practical, to avoid new pinned dependencies.
- API keys read from the environment or the macOS Keychain, never from the sourced config file.
- Front matter and the model attribution line record provider and model, so an existing transcript still says where its summary came from.
- First-run setup asks for the provider instead of defaulting to cloud. `doctor` checks the chosen provider.
- The per-call local-only choice and the consent flow keep working unchanged for whichever provider is cloud.

### Between phases 2 and 3: the call output (OpenSpec change `auto-call-output`), done 2026-12-04

- Clara builds "Clara Call Output" itself at each start from the output in use plus BlackHole, with the measured clock settings, and deletes it at stop. No Audio MIDI Setup step, and any headset works.
- A Swift helper (`clara-audio`) holds the Core Audio code and is built from source by `install.sh` with the Command Line Tools' `swiftc`, which the tap will need too. `switchaudio-osx` is no longer a dependency; `CALL_OUTPUT` was removed.
- Open: a real call app on a Bluetooth headset (the call mode was tested with a recording, not a call).

### Phase 3: packaging and going public

- A Homebrew tap with a formula: declared dependencies, a versioned release, a venv built at install time. `install.sh` goes away or becomes a thin developer bootstrap.
  *Decided 2026-12-04:* two changes. First `clara setup` prepares the environment (venv from the lock with pip, models, menu plugin, starter config) with the code apart from it, and `install.sh` stays as the developer install calling the same steps. Then the formula, kept in this repo (`Formula/clara.rb`, one repo `lockemind/clara`): users run `brew tap lockemind/clara https://github.com/lockemind/clara`, `brew install clara`, `clara setup`. It is tested with a local tap on this Mac against a temp home folder; nothing is pushed without the owner's go-ahead. *Done 2026-12-04 (`setup-environment`, `homebrew-formula`): the formula installs and passes `brew test` and `brew audit --strict` from a local tap; its checksum is filled at the first release, which needs the owner's permission to tag and push.*
- A version in the CLI (`clara --version`), so "which code is running" has an answer. *Done 2026-12-04 (`add-version`): `VERSION` holds the release number, which the formula can read; `./install.sh --update` replaces copying files by hand.*
- README rewritten for a stranger: requirements and download sizes first, the Hugging Face gate, how to change languages, what leaves the machine and when. *Done 2026-12-04: "What you need" (Apple Silicon, macOS 14, Homebrew, about 5 GB, headphones, optional Hugging Face account, languages) and "Privacy at a glance" first; Homebrew install with `clara setup`; a Languages section; Uninstall; the one-machine upgrade notes removed. The Homebrew steps work once the first release is tagged.*
- `CONTRIBUTING.md`, and CI on a macOS arm64 runner: `bash -n`, `openspec validate --all --strict`, unit tests from a fresh clone. *Done 2026-12-04: `CONTRIBUTING.md` and `.github/workflows/ci.yml` (macos-15: lock install, unit tests, `bash -n`, helper build, `openspec validate` with `@fission-ai/openspec@2.1.0`, `brew style`). Every step passed from a fresh clone locally; the workflow itself first runs when the repo is pushed.* *Changed the same day, by the owner's choice: the full macOS run is too heavy for every push, so `scripts/check.sh` runs before each push (versioned `.githooks/`, switched on by `install.sh`) and CI runs only for `v*` tags or by hand.*
- A final scan of the tree and of every commit, then this repo is pushed to a new public remote.

### Phase 4: native menu-bar app (OpenSpec change, `spec-driven`)

- A SwiftUI `MenuBarExtra` app in the same repo, built by the tap, that calls `clara` and reads the JSON from phase 1.
- Feature parity with `clara-menu.sh` first; the SwiftBar plugin is removed once the app matches it.
- Early check: can the app start the recorder with the microphone grant attached to the app, so the launchd workaround can go? If not, the workaround moves into the app.

*Phase 4, 2026-12-05 (`menu-bar-app`): `Clara.app` matches the SwiftBar menu plus start at login and the version; `clara setup` signs it with a per-user certificate so upgrades keep the microphone permission; the recorder is its child, so the launchd workaround is gone for the app. Left: the owner's checks, `brew upgrade` at the next release, then removing the SwiftBar plugin.*

### Phase 5: native capture (initiative first, then an OpenSpec change)

- Spike: a small Swift helper that records mic and system audio through a process tap into the existing session layout (`me.wav`, `others.wav`, `done`).
- Measure it with the existing method: a 1 kHz tone, track lengths compared, gaps inside speech. Test on the wired headset, on Bluetooth, and across a device change mid-call.
- If it holds, it becomes the default recorder on macOS 14.4 and later. BlackHole stays as a fallback for at least one release.

*Spike, 2026-12-05 ([process-tap spike](2026-12-05-process-tap-spike.md)): the tap held on every test (headset, AirPods in call mode, call audio only): tone 10.00 s, no cuts, no lost samples, equal track lengths. It survives an output change mid-call; the ~1 s silence at the switch is macOS re-routing the player, which the listener hears too. The API exists from macOS 14.2. Next: the OpenSpec change; a real call through the tap is the owner's check.*

*Phase 5, 2026-12-07 (`native-capture`): the tap is the default capture on macOS 14.2+ (`CAPTURE = "tap"`), recorded by `clara-audio record` on the mic's clock; BlackHole stays as `CAPTURE = "blackhole"` and is installed only before 14.2. Left: the owner's real call through the tap, the system-audio prompt from Clara.app, and that the grant survives the next release's upgrade.*

### After the first release: a vocabulary Clara learns (OpenSpec changes; decided 2026-12-04)

`PROMPT` (names and jargon passed to Whisper as its `initial_prompt`) is written by hand today. The owner wants Clara to improve it from the calls. In order, each its own change:

1. **The summary suggests.** A "Possibly misheard" section lists candidates with timestamps (`"cube nettis" → Kubernetes [12:04]`); nothing changes on its own.
2. **The user approves** with one command (`clara vocab add …`, later a menu item) into a learned vocabulary file beside `voices.json`, separate from the hand-written `PROMPT`.
3. **Clara builds Whisper's prompt** from `PROMPT` plus the learned words, ranked by frequency and recency and capped to what Whisper reads (about 220 tokens), since a long prompt pulls the wording and feeds hallucinations on silence.
4. **Automatic acceptance, maybe**, only after suggestions are measured on local calls (a `tuning` change).

Why not automatic from the start: a wrong correction would repeat in every call, the local summary model is known to invent things, and Clara doesn't rewrite `config.toml` behind the user's back. Suggestions come only when a summary is written; a cloud summary sends nothing beyond what it already sends.

## Verification

Phase 0: a search of every tracked file for the employer, client, project and colleague names, the real session name, the owner's first name, device brands, the real recording's file name and absolute home paths finds only the copyright line in `LICENSE`. That search also turned up the real recording's file name in a unit test, which the audit had missed; it now uses an invented one. Unit tests and `openspec validate --all --strict` pass. Each later phase verifies through its own OpenSpec change. Phase 3 has one extra gate: a search of every commit in this repo, content and author fields, for the names and identities listed under *What blocks publishing*.

Phase 3 gate, 2026-12-04 (53 commits, every tracked file and every added line in history): authors and committers are all the owner's GitHub no-reply address; no employer name; the owner's name only in `LICENSE`; emails only `me@example.com` in tests; no home-folder or temp paths; no hardware IDs; the only key-like string is the fake one in a test. Device names from the owner's setup (two `DELL U2518D` monitors, `Realtek USB2.0 Audio`, `Insta360 Link`, `AirPods Pro`, `Microsoft Teams Audio`, the hand-made `Calls Output Realtek`) are in specs, tests and archived changes, added after phase 0's scrub; the owner chose to keep them as realistic examples and not to rewrite history. The client, project and colleague names from phase 0 were not searched for by name, since that list is not kept in the repo; the owner can run `git log --all -p | grep -i <name>` with it.

First full CI runs on a clean Mac, 2026-12-04: the first failed 23 command-line tests in `test_clara_status.py`, which since `setup-environment` had quietly used the owner's installed venv in `~/.local/share/clara` (fixed in `5f50f0f`; `scripts/check.sh` now runs the unit tests with an empty `HOME`, so such a dependency fails before a push). The second passed every step in 2 min 26 s, the lock's 122 packages installing in 1 min 19 s. The release `v0.1.0` is unaffected: only the test file was wrong.

`v0.2.0`, 2026-12-07: the menu bar app and native capture. The formula installed from a local tap before the tag (`brew test` passed, no other package changed); CI passed on the tag in 2 min 29 s; the tag's archive, downloaded twice, matched `git archive` of the tag (sha256 `5210ed6b…`).

## Follow-ups

- ~~Owner: check the employer's position on publishing this before phase 3.~~ Settled 2026-12-04: the owner's own work.
- ~~Owner: confirm MIT, and confirm the example names in tests and docs are invented.~~ Settled 2026-12-04: MIT stays; "Ana" and "Rui" are invented.
- ~~Decide the public repository name.~~ Settled 2026-12-04: `github.com/lockemind/clara`. Nothing is pushed there without the owner's explicit permission for that push.
- Decide whether to publish only after phase 2. The config format, the JSON contract, the `SUMMARY` values and flags, and the transcript front matter are free to break now and become compatibility promises once published; phases 1 and 2 settle them.
- ~~Check that a tap can build the venv and that the Swift app builds without Xcode.~~ Done as desk research; see *Packaging spikes*. Both hold, with the `clara setup` shape for the venv.
- ~~Before phase 3: produce a full lock file (torch and torchaudio are unpinned today)~~ Done 2026-12-04 (`lock-dependencies`): `requirements.lock`, hash-checked, made by `scripts/lock.sh` with `uv`. Still to do: try `brew install` of a draft formula plus `clara setup` on a clean user account.
- ~~Before phase 4: decide how the app keeps its microphone grant across upgrades~~ Done 2026-12-04 ([mic-permission-signing](2026-12-04-mic-permission-signing.md)): ad hoc rebuilds lose it; a self-signed certificate keeps it; a child recorder gets the app's grant, so the launchd workaround can go.
- Decide whether English and Portuguese stay the default languages or setup asks.
- Not planned, noted for later: `voices.json` should record which model made each embedding, or a future diarization model change silently invalidates the library.
- Not planned: switchable transcription or diarization. Revisit only with a concrete need, since the two-track design keeps diarization local whatever the ASR provider.
