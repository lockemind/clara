# Design

## Context

See proposal.md, "Why". Current state:

- `clara` sets 15 defaults in bash, then `source`s `${XDG_CONFIG_HOME:-~/.config}/clara/config`. A typo in a key name just creates an unused shell variable.
- Python gets settings only through `export` lists in `start_processing`, `cmd_process`, `cmd_import`, `cmd_name`, `cmd_summarize` and `cmd_voices`, each a different subset. `transcribe.py:32-50` repeats every default with `os.environ.get`. `DIARIZATION_MODEL` is read only from the environment, so the config cannot set it.
- `clara-menu.sh:98` repeats `CALLS_DIR` and `SUMMARY` defaults and `source`s the config again.
- `install.sh` writes a bash starter config that lacks `LOCAL_SUMMARY_MODEL` and `DIARIZATION_MODEL`.
- `clara doctor` looks for a fixed `models--pyannote--speaker-diarization-community-1` folder.
- `record.py` gets the two device names as arguments from `clara start`.
- The installed venv runs Python 3.12.15, so `tomllib` is available. macOS's own `python3` is older and lacks it.
- The unit tests import `transcribe` and patch module attributes such as `tr.CALLS_DIR` and `tr.KEEP_AUDIO`.

The decisions agreed with the owner are in the proposal ("Decisions for the design") and are not repeated here: flat upper-case keys, shell-quoted assignments evaluated once per run, no environment overrides except `XDG_CONFIG_HOME`, TOML booleans for the three switches.

## Goals / Non-Goals

**Goals:**
- One table holds every key, its type, its default and its comment. The CLI, the transcriber, the menu and the starter config are all derived from it.
- Every config mistake is reported before Clara records, processes or changes anything.
- The owner's installed copy keeps working until they choose to update it.

**Non-Goals:**
- Converting the old bash config. The owner rewrites it by hand (Morning checklist below).
- Reshaping the summary keys or changing the `SUMMARY` default (`summary-providers`).
- Machine-readable status (`status-json`).
- Changing how `record.py` gets its devices.

## Decisions

**1. A stdlib-only module, `clara_config.py`, beside the other installed files.**
It holds `KEYS`, one entry per key: kind (`str`, `path`, `bool`, `int`, or a tuple of allowed strings), default and a one-line comment. `load()` returns a dict of final values or raises `ConfigError` with the `<file>: <problem>` text. It imports only `difflib`, `json`, `os`, `shlex`, `sys`, `tomllib` and `pathlib`, never numpy or `transcribe`, so the CLI pays for a bare Python start only. The name is prefixed because a plain `config.py` could shadow or be shadowed by a package of the same name in the venv. Alternatives: the table inside `transcribe.py` (importing it pulls numpy, ~150 ms per command and every 5 s from the menu); a JSON schema file (one more file to keep in step with the code).

**2. Bash gets values from `clara_config.py --shell`, evaluated once per run.**
It prints one `KEY=<shlex.quote(value)>` line per key. Booleans are printed as `true`/`false` and the shell tests `== true`. `clara` runs it after parsing the command name and before dispatching, so `clara` with no command or an unknown one prints the usage without touching the config. A failure prints the module's message and exits 1. `clara` no longer exports anything for the transcriber. Alternatives (agreed against in the proposal): a bash TOML parser; Python called once per key.

**3. The interpreter is the venv's Python.**
`clara` already runs `"$APP_DIR/venv/bin/python"` for everything in Python, and only that one is known to be 3.12. If it is missing, `clara` stops with "Clara is not installed in `<APP_DIR>` — run ./install.sh". So `clara doctor` cannot report a missing venv as a ✗ line any more, because it cannot read the config without one; it stops with that message instead. Alternative: fall back to the system `python3` (3.9 on macOS, no `tomllib`).

**4. The transcriber reads the config itself at import.**
`transcribe.py` calls `clara_config.load()` once and keeps its module-level names (`CALLS_DIR`, `KEEP_AUDIO`, `LANGS`…), so the code that uses them and the tests that patch them do not change. On a `ConfigError` it exits 1 with the same `clara: …` message. This covers the runs `clara` does not start: the detached `--background` summary child and `install.sh --warmup`. `HF_HUB_OFFLINE` and `CLAUDE_CONFIG_DIR` are still passed through the environment because they are read by libraries and by `claude`, not by Clara.

**5. The menu evaluates the same output.**
`clara-menu.sh` runs `clara_config.py --shell` from `${CLARA_APP_DIR:-~/.local/share/clara}`. If it fails, the menu shows `⚠` and the error under it, and no actions: "Stop and transcribe" (the fallback for an unknown status) would be wrong there, since `clara stop` would fail the same way. The menu-bar spec is unchanged; this is the error case it did not cover.

The menu also runs `clara` from that same app folder instead of the hard-coded `~/.local/bin/clara` (a link to it), and passes `CLARA_APP_DIR` to its launchd job when set. Without this, a menu run against a test app folder would call the installed `clara`, which reads the real `~/Calls`. In a normal install both paths are the same file.

**6. Validation by kind.**
- Unknown key: error, with the closest known key from `difflib.get_close_matches` when there is one. A TOML table (`[summary]`) is an unknown key too.
- `bool`: only `true`/`false`. `0`/`1` (or anything else) gets "must be true or false".
- `int` (`SILENCE_CHECK_SECONDS`): a whole number `>= 0`. TOML booleans are rejected even though Python's `bool` is an `int`.
- `str`/`path`: TOML strings only. `LANGS` stays the comma-separated string `"en,pt"`, so its value and docs keep their shape; an array would be more TOML-like but is a second spelling of the same thing.
- `SUMMARY`: one of `cloud`, `local`, `off`. Today a typo there is written into the session and later treated as cloud by `clara summarize`; the proposal's rule "stop on a config mistake" covers it. The allowed values live in the table, so `summary-providers` changes them in one place.

**7. The old file is detected, never touched.**
`load()` checks for `config.toml` first. Only if it is missing and `config` exists does it raise the "no longer read" error naming both paths. It only calls `exists()` on the old file: it never opens it.

**8. `~` expansion on path-like keys only.**
`CALLS_DIR`, `VOICES_FILE`, `SUMMARY_CLAUDE_CONFIG_DIR`, and the three model keys, which accept a local folder (doctor already checks `-d "$MODEL"`). A value equal to `~` or starting with `~/` gets the home folder. `~user` forms are not expanded: the spec says "a leading `~`", and the other user's home is never what a single-user tool means. Empty stays empty (`SUMMARY_CLAUDE_CONFIG_DIR` uses that for "claude's default").

**9. `VOICES_FILE` stays a key.**
Its default is `voices.json` beside `config.toml`, computed from `XDG_CONFIG_HOME`. The bash config could already set it (it was assigned before `source`), and `known-voices` speaks of it "default `~/.config/clara/voices.json`". Dropping it would be a key change the proposal says does not happen. The starter config lists it commented out, because its default depends on the config folder.

**10. The starter config is printed by the module.**
`clara_config.py --template` writes every key with its default and comment, as TOML. `install.sh` writes it to `config.toml` when neither file exists. A unit test parses the template back and checks it gives exactly the defaults, so the template cannot drift from the table again. `install.sh` does this after creating the venv (it needs the venv's Python), which is already the order today.

**11. `clara doctor` checks `DIARIZATION_MODEL` the same way as `MODEL`.**
A local folder, or `models--<org>--<name>/snapshots` in the Hugging Face cache. The ✓/✗ line names the model.

**12. Tests never see the real config.**
Both test modules set `XDG_CONFIG_HOME` to a temp folder before importing `transcribe` or `clara_config`, so a test run never looks in `~/.config/clara`. Config tests pass an explicit config folder to `load()`. The shell output is tested by evaluating it in a real `bash` and reading the values back, including quotes, spaces and a newline in `PROMPT`.

## Risks / Trade-offs

- [The owner updates the installed copy before writing `config.toml`] → Every command stops with the "no longer read" message, including `clara stop` during a call. The Morning checklist writes `config.toml` first and copies outside a call; the message says exactly what to do.
- [A stricter config breaks on values the bash config tolerated] → Intended (proposal). The messages name the file, key and expected type.
- [~20 ms more per command and per menu refresh] → Measured; see Findings. Accepted in the proposal.
- [`clara doctor` without a venv now stops instead of listing ✗ lines] → The message says to run `./install.sh`, which is the fix the ✗ line suggested anyway.
- [`$HOME` in a value is now literal] → Spec scenario; README shows `~`. The likely victim is `SUMMARY_CLAUDE_CONFIG_DIR`, and `clara doctor` then reports the account as not logged in.

## Migration Plan

1. Write `~/.config/clara/config.toml` by hand from the old `config` (Morning checklist). Keep the old file: the current installed copy keeps reading it, and the new code ignores it once `config.toml` exists.
2. Outside a call, copy `clara clara-menu.sh record.py transcribe.py clara_config.py` into `~/.local/share/clara/` (or run `./install.sh`, which also writes no starter config because `config.toml` now exists).
3. Run `clara doctor` and `clara status`.

**Existing data.** Transcripts in `~/Calls` are not read or changed by this change. Pending sessions in `~/Calls/.raw` keep their per-session `summary` mode and are processed by the new code with the settings from `config.toml`. If the new code runs before `config.toml` exists, nothing is processed: the sessions stay pending (no attempt is counted, because the transcriber stops before taking the lock) and are picked up by the next `clara process` or `clara stop` once the config is fixed.

**Rollback.** Copy the previous files back (`git show 2da370e:clara` etc., the commit this change starts from) and delete `clara_config.py` from the installed folder. The old code reads the bash `config`, which this change never touched, and ignores `config.toml`. Transcripts written meanwhile are ordinary transcripts, identical in format. Pending sessions are picked up by the old code as before. Settings changed only in `config.toml` after the switch must be copied back into `config` by hand.

## Findings & wrong turns

Written during the overnight apply, with no owner available. Every judgement call is listed so it can be reversed in review.

**Measurements**
- `clara_config.py --shell` takes about 30 ms wall time per call with the venv's Python (6 runs, all 0.03 s), against ~60–110 ms for `import numpy` alone. The proposal's 20 ms was close; the difference is the `tomllib`/`shlex`/`difflib` imports.
- Unit tests: 92 before, 120 after (26 in `tests/test_clara_config.py`, 2 new in `tests/test_transcribe.py`).

**Surprises**
- Importing `transcribe` now reads `config.toml`, so the existing test module would have read the real `~/.config/clara` (and, finding only the old bash `config` there, stopped with the migration error). Both test modules now point `XDG_CONFIG_HOME` at a temp folder before importing. I checked with a wrapper that records every `open()` and `Path.exists()` under `~/.config/clara` during the whole suite: none. Running the suite with `HOME` pointed elsewhere was the first idea, but the sandbox refused to change `HOME`.
- `difflib.get_close_matches` is case-sensitive, so `calls_dir` got no suggestion. The lookup now upper-cases the unknown key first. Lower-case keys are a likely mistake from people used to idiomatic TOML.
- In bash, an apostrophe inside `"${var:-…}"` opened a quote and broke the menu script (`bash -n` caught it). The fallback text now avoids the apostrophe.
- The bash config could already set `VOICES_FILE` (it was assigned before `source`), which is why it stays a key (decision 9).
- `clara doctor` used to be able to report a missing venv as a ✗ line. It now stops earlier, because reading the config needs the venv (decision 3).

**Judgement calls made without the owner**
1. Module name `clara_config.py`, not `config.py` (decision 1).
2. `VOICES_FILE` accepted as a key, default beside `config.toml`, commented out in the starter config (decision 9).
3. `SUMMARY` validated against `cloud`/`local`/`off`; the proposal only named unknown keys and invalid TOML. It is the same rule applied to a value, and a typo there used to reach `clara summarize` as an unknown mode (decision 6).
4. `SILENCE_CHECK_SECONDS` must be a whole number ≥ 0; `-5` used to mean "off" by accident.
5. `LANGS` stays a comma-separated string; a TOML array is not accepted (decision 6).
6. `~` is expanded in the three model keys as well as the three folder keys, because they accept a local folder and bash used to expand `~` there. `~user` is not expanded (decision 8).
7. Every command except the usage reads the config, including `clara devices`, which does not need it. One rule is easier to state than a list of exceptions.
8. When the config is broken, the menu shows `⚠` with the error and no actions (decision 5).
9. The menu runs `clara` from the app folder rather than `~/.local/bin/clara`, and passes `CLARA_APP_DIR` to launchd. Same file in a normal install; needed to test the menu without the installed copy. Because the launchd start is the path where microphone access is delicate, the manual menu check (task 4.3) records once from the menu.
10. `install.sh` writes no starter `config.toml` and skips the model warm-up when only the old `config` exists: a starter file would silently replace the owner's settings with defaults, and the warm-up would fail on the missing config anyway.
11. Other specs still write switches as `KEEP_AUDIO=1`, `DIARIZE=0` (`processing`, `diarization`, `known-voices`, `transcription`, `audio-import`). The proposal lists only `configuration`, `installation` and `audio-setup` as modified, so those are left; they still read correctly as on/off. Resolved on 2026-11-26 after review: they were added to this change as wording-only MODIFIED deltas, together with the `summary` scenario that set `SUMMARY_CLAUDE_CONFIG_DIR="$HOME/.claude-work"`, which was no longer true once `$HOME` stopped being expanded. The repo docs (README, ARCHITECTURE, CLAUDE.md) were converted to the TOML spelling.
12. `menu-bar` is not modified as a capability (as the proposal says), although decision 5 adds a visible error state. It is the error case of "marks the config's `SUMMARY`", not a new feature.

**Not done overnight** (hard limits for this run): copying into `~/.local/share/clara/`, running `install.sh`, any recording, playing audio, `SwitchAudioSource`, and the menu in SwiftBar. The end-to-end check ran the worktree's files from a temp app folder (symlinks, the installed venv used read-only) with a temp `XDG_CONFIG_HOME` and `CALLS_DIR`; `doctor` ran with `SWITCH_OUTPUT = false` so it would not call `SwitchAudioSource`.

## Morning checklist

The commands assume this branch is merged into `~/lab/clara`. Before that, use the worktree instead: `~/lab/clara/.claude/worktrees/agent-a226062808cc88262`.

1. **Write `~/.config/clara/config.toml` by hand** from `~/.config/clara/config`. Keep the old file; the current installed copy still reads it until step 2. Only the keys you changed need to be written; delete the rest (a missing key is its default). Alternatively start from the full template and edit it:
   ```bash
   ~/.local/share/clara/venv/bin/python ~/lab/clara/clara_config.py --template > ~/.config/clara/config.toml
   ```
   Translate each key you set:
   - Strings, quoted: `CALLS_DIR`, `MIC_DEVICE`, `CAPTURE_DEVICE`, `CALL_OUTPUT`, `MODEL`, `LANGS`, `PROMPT`, `SUMMARY`, `SUMMARY_MODEL`, `SUMMARY_CLAUDE_CONFIG_DIR`, `LOCAL_SUMMARY_MODEL`, `DIARIZATION_MODEL`, `VOICES_FILE`. Write `KEY = "value"`.
   - `$HOME/…` becomes `~/…` (most likely in `CALLS_DIR` and `SUMMARY_CLAUDE_CONFIG_DIR`). Any other `$VAR` must be written out in full.
   - Switches: `SWITCH_OUTPUT`, `KEEP_AUDIO`, `DIARIZE`: `1` → `true`, `0` → `false`.
   - Number, unquoted: `SILENCE_CHECK_SECONDS = 30`.
   - `SUMMARY` must be `"cloud"`, `"local"` or `"off"`.
   - If you exported `DIARIZATION_MODEL` in a shell profile, move it into the file: the environment is ignored now.
2. **Check it with the repo's code before installing it** (reads only the config):
   ```bash
   cd ~/lab/clara && ~/.local/share/clara/venv/bin/python clara_config.py --shell
   ```
   It prints every value, or `clara: <file>: <problem>` to fix.
3. **Copy into the installed copy, outside a call:**
   ```bash
   cd ~/lab/clara && cp clara clara-menu.sh record.py transcribe.py clara_config.py ~/.local/share/clara/
   clara status && clara doctor
   ```
   `doctor` now names the speaker model (`✓ speaker model pyannote/speaker-diarization-community-1`).
4. **Recording check** (task 6.6), with a temp config so `~/Calls` is untouched:
   ```bash
   T=$(mktemp -d); mkdir -p "$T/clara" "$T/calls"
   sed -e '/^CALLS_DIR/d' -e '/^SUMMARY /d' ~/.config/clara/config.toml > "$T/clara/config.toml"
   printf 'CALLS_DIR = "%s"\nSUMMARY = "off"\n' "$T/calls" >> "$T/clara/config.toml"
   XDG_CONFIG_HOME=$T clara start --no-summary test
   ffmpeg -loglevel error -f lavfi -i "sine=f=1000:d=10" "$T/tone.wav" && afplay "$T/tone.wav"
   XDG_CONFIG_HOME=$T clara stop
   ```
   → a transcript appears in `$T/calls` once transcription finishes, and the system output is back on the headset (if not: `SwitchAudioSource -t output -s "<headset>"`).
5. **Menu check** (task 4.3): the steps in tasks.md, including one recording started from the menu.
6. **Rollback**, if needed: `git -C ~/lab/clara show 2da370e:clara > ~/.local/share/clara/clara` (same for `clara-menu.sh`, `transcribe.py`), then `rm ~/.local/share/clara/clara_config.py`. The old `config` was never touched.

Archived on 2026-11-30, after the owner's menu recording with the installed copy (tasks 4.3, 6.5, 6.6). Syncing the deltas left the configuration spec's "Transcription keys and defaults" at 511 characters, over strict validation's 500 limit, because it lists every summary key too. The owner chose to archive with that warning; `summary-providers` moves the summary keys into their own requirement, which clears it.
