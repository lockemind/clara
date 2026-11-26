# Proposal

## Why

Clara's config is a bash file that only bash can read. Python sees a setting only if `clara` exports it, and the export list is written three times (`clara:82`, `:186`, `:248`), with a second table of defaults in `transcribe.py:32-50` and a third in `clara-menu.sh:98`. The lists have already drifted: `DIARIZATION_MODEL` is in none of them, so it cannot be set in the config at all.

The config format becomes a compatibility promise the day Clara is published. Today it has one user, so this is the cheapest moment to replace it. The machine-readable status contract and the summary providers planned next both need settings that any program can read, not only bash.

## What Changes

- **BREAKING** The config file becomes `${XDG_CONFIG_HOME:-~/.config}/clara/config.toml`, read as TOML. The bash-sourced `config` file is no longer read.
- One definition of every key and its default, in a small Python module that uses only the standard library. The recorder CLI, the transcriber and the menu all get their settings from it. The three export lists and the two extra default tables go away.
- `DIARIZATION_MODEL` becomes an ordinary config key. `clara doctor` checks the cache of the configured diarization model, not a fixed pyannote folder.
- A bash `config` with no `config.toml` beside it stops `clara` with a message that names both files and says how to move the settings over. Nothing is converted automatically, and the old file is never modified or deleted.
- A config that is not valid TOML, or that sets a key Clara does not know, stops `clara` with a message naming the file and the problem. Today a mistyped key is silently ignored.
- Path values accept a leading `~`. Shell variables such as `$HOME` are no longer expanded, because TOML has none.
- `install.sh` writes a starter `config.toml` that lists every key, including `LOCAL_SUMMARY_MODEL` and `DIARIZATION_MODEL`, which the current template lacks. It installs the new module with the other files.

Nothing new leaves the Mac. This change does not touch what is sent for a cloud summary or when; the `SUMMARY` default stays `cloud` here and is revisited with the summary providers.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `configuration`: the file is TOML at a new path, not bash; settings reach every component from one definition, not through exported environment variables; `DIARIZATION_MODEL` is a config key; new behaviour for an old bash config, invalid TOML and unknown keys; the rule for `~` in paths.
- `installation`: the starter config is `config.toml` with every key; the config module is among the installed files.
- `audio-setup`: `clara doctor` checks the speaker model named by `DIARIZATION_MODEL`.
- `processing`, `diarization`, `known-voices`, `transcription`, `audio-import`: switches are written as TOML booleans (`KEEP_AUDIO` is `true`) instead of `KEEP_AUDIO=1`. Wording only; the behaviour is the same.
- `summary`: the account example uses `~/.claude-work`, since `$HOME` is no longer expanded.

`menu-bar` keeps its requirements: it still marks the config's `SUMMARY` as the default and opens `CALLS_DIR`. Only how it reads them changes.

## Impact

- **Code:** `clara` (defaults block, the three export lists, `doctor`), `clara-menu.sh` (its own defaults and `source`), `transcribe.py` (the `os.environ` block at the top), `install.sh` (starter config, file list), a new config module, and `tests/` (several tests set `CALLS_DIR` and related values by patching module attributes; new tests for parsing, defaults, unknown keys and `~`).
- **Config keys:** one key is new to the config file, `DIARIZATION_MODEL`, default `pyannote/speaker-diarization-community-1` (today environment-only, same default). No other key or default changes.
- **Existing data:** transcripts in `~/Calls` and pending sessions in `~/Calls/.raw` are not touched. The owner's current `~/.config/clara/config` must be rewritten by hand as `config.toml` before the installed copy is updated. `voices.json` stays where it is.
- **Docs:** `README.md` (Install, Config, the `SUMMARY_CLAUDE_CONFIG_DIR` example that uses `$HOME`), `ARCHITECTURE.md` (§2 Components file tree, §4.4.1 Menu bar, §6 Configuration), `HOW-IT-WORKS.md` (only if it names the config file), `CLAUDE.md` (Layout, the copy command, the test-recording recipe, Data on the user's machine), and `openspec/config.yaml` (the context line and the tasks rule that name the installed files and the temp-config recipe).
- **Dependencies:** none. `tomllib` ships with the Python 3.12 the venv already uses.

## Decisions for the design

Agreed with the owner on 2026-11-20:

- **Key names.** Keep today's flat upper-case names (`CALLS_DIR`, `SUMMARY_MODEL`). Ten specs and all three docs refer to them, and the summary keys are reshaped by the `summary-providers` change anyway. Lower-case keys in tables were the alternative: more idiomatic TOML, and a much wider edit.
- **How bash gets its values.** The module prints shell-quoted assignments that `clara` evaluates once per run. This keeps one table of defaults at the cost of one Python start per command (about 20 ms measured).
- **Environment overrides.** An environment variable no longer overrides a config value. The exception is `XDG_CONFIG_HOME`, which chooses the config folder and which the test recipe depends on.
- **Booleans.** `KEEP_AUDIO`, `DIARIZE` and `SWITCH_OUTPUT` become TOML `true`/`false`. A `0` or `1` in their place is an error that says to use `true` or `false`.
