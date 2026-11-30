# Tasks

## 1. Config module

- [x] 1.1 Add `clara_config.py` with the `KEYS` table (kind, default, comment for every key in the configuration spec, plus `VOICES_FILE`), `config_dir()` from `XDG_CONFIG_HOME`, and `load()` returning the final values; verify with new tests in `tests/test_clara_config.py` that no file gives exactly the spec defaults and that a file's keys override them (`ConfigFileTest`).
- [x] 1.2 Add validation to `load()`: invalid TOML, unknown key (with a close-match suggestion), wrong type, `0`/`1` for a switch, negative `SILENCE_CHECK_SECONDS`, unknown `SUMMARY`; each raises `ConfigError` with the spec's `<file>: <problem>` text; verify with `ConfigErrorTest`, one test per spec scenario, asserting the exact messages.
- [x] 1.3 Detect a bash `config` with no `config.toml` and raise the "no longer read" error naming both files, without opening the old file; verify with a test that the error names both paths and the old file's bytes and mtime are unchanged, and one that `config.toml` wins when both exist.
- [x] 1.4 Expand a leading `~` on the path keys only; verify with a test that `~` and `~/x` expand, and `$HOME/x`, `a/~/b` and `~user/x` do not.
- [x] 1.5 Add `--shell` (shell-quoted `KEY=value` lines, booleans as `true`/`false`) and `--template` (the starter `config.toml`), and exit 1 with `clara: <message>` on a `ConfigError`; verify with tests that evaluate `--shell` in bash and read back values with quotes, spaces and a newline, that the template parses to exactly the defaults (`TemplateTest`), that an environment variable such as `CALLS_DIR` does not change the output, and that importing the module loads neither numpy nor `transcribe`.
- [x] 1.6 Measure the cost of `clara_config.py --shell` (cold and warm) and record it in design.md, Findings.

## 2. Transcriber

- [x] 2.1 Replace the `os.environ` block in `transcribe.py` with values from `clara_config.load()`, keeping the module-level names; exit 1 with the `clara: …` message on a `ConfigError`; verify with a `TranscriberConfigTest` that runs `transcribe.py --voices` in a subprocess with a temp `XDG_CONFIG_HOME` whose `config.toml` sets `VOICES_FILE`/`CALLS_DIR`, and one with an unknown key that exits 1 with the message.
- [x] 2.2 Make `tests/test_transcribe.py` set `XDG_CONFIG_HOME` to a temp folder before importing `transcribe`; verify the full suite passes and that no test reads `~/.config/clara` (run it under a wrapper that records every `open()` and `Path.exists()` under that folder: none).

## 3. CLI

- [x] 3.1 In `clara`, replace the defaults block and `source` with an `eval` of `clara_config.py --shell` that runs only for known commands; stop with an install hint if the venv's Python is missing; verify with `bash -n clara` and the end-to-end checks in 6.4.
- [x] 3.2 Remove the `export` lists from `start_processing`, `cmd_process`, `cmd_import`, `cmd_name`, `cmd_summarize` and `cmd_voices`, and change the switch tests to `== true`; verify with `grep -n export clara` (only `HF_HUB_OFFLINE`/`CLAUDE_CONFIG_DIR` style one-shot variables remain) and `bash -n clara`.
- [x] 3.3 Make `clara doctor` check the model named by `DIARIZATION_MODEL` (local folder or Hugging Face cache) and name it in the ✓/✗ line; verify by running doctor with a temp config naming a model that is not downloaded → a ✗ line with that name.
- [x] 3.4 Update ARCHITECTURE §4.4 (doctor row) and §6 (the config file, the key table with TOML types, how each component reads it, the error rules, `~`); verify every key in `KEYS` appears in the §6 table with the same default.

## 4. Menu bar

- [x] 4.1 In `clara-menu.sh`, replace the defaults and `source` with an `eval` of `clara_config.py --shell`; on failure print `⚠`, `---` and the error, with no actions; verify with `bash -n clara-menu.sh`, and by running it with a temp `XDG_CONFIG_HOME`: a valid config gives the normal idle menu with the config's `SUMMARY` marked "— default", an invalid one gives `⚠` and the message.
- [x] 4.2 Update ARCHITECTURE §4.4.1 for how the menu reads the config and its error state; verify against the script.
- [x] 4.3 Manual menu check. Done 2026-11-30: the owner started and stopped a recording from the menu with the installed copy, and both tracks were recorded (the microphone grant holds through the new launchd path). The default marker and the `⚠` error state were checked by running the menu script against a temp config (overnight run, and again before install). "Open Calls folder" was not clicked. The planned steps were:
  - With `SUMMARY = "local"` in `config.toml`, open the menu → Start ▸ "Private summary (on this Mac)… — default".
  - "Open Calls folder" → Finder opens `CALLS_DIR` from `config.toml`.
  - Put `KEEP_AUDIO = 1` in `config.toml`, wait 5 s → the menu shows `⚠` and the message about `true` or `false`; fix it → the normal menu returns.
  - Start ▸ "No summary…" with title "menu test", speak a few words and play a tone, then Stop recording → the transcript has non-empty "Me" and "Others" lines (the launchd job now runs `~/.local/share/clara/clara` instead of the `~/.local/bin/clara` link to it, so check microphone access still holds).

## 5. Installer and docs

- [x] 5.1 In `install.sh`, copy `clara_config.py` with the other files; write `config.toml` from `clara_config.py --template` only when neither `config.toml` nor `config` exists; when only `config` exists, print that the settings must be moved by hand and skip the warmup; verify with `bash -n install.sh` and by reading the branch logic (install.sh is not run overnight).
- [x] 5.2 Update README (Install, Config with a TOML example, `~` instead of `$HOME` in the `SUMMARY_CLAUDE_CONFIG_DIR` example, an "Upgrading from the bash config" note), ARCHITECTURE §2 (file tree and installed layout), HOW-IT-WORKS if it names the config file, CLAUDE.md (Layout, copy command, test-recording recipe, data section) and openspec/config.yaml (context line and tasks rule); verify with `grep -rn "clara/config\b\|config (bash\|bash-sourced" README.md ARCHITECTURE.md HOW-IT-WORKS.md CLAUDE.md openspec/config.yaml` finding no stale mention.
- [x] 5.3 Fill in design.md "Findings & wrong turns" and the "Morning checklist" (rewrite the config by hand, copy into the installed copy, manual recording and menu checks).

## 6. Integration

- [x] 6.1 Run the unit tests with `~/.local/share/clara/venv/bin/python -m unittest discover tests`; all pass.
- [x] 6.2 Run `bash -n` on `clara`, `clara-menu.sh` and `install.sh`; no output.
- [x] 6.3 Run `openspec validate --all --strict`; valid.
- [x] 6.4 End-to-end against the worktree's files: a temp app folder with symlinks to `clara`, `clara-menu.sh`, `record.py`, `transcribe.py`, `clara_config.py` and `venv` → the installed venv, run with `CLARA_APP_DIR` and a temp `XDG_CONFIG_HOME` whose `config.toml` sets a temp `CALLS_DIR` and `SUMMARY = "off"`:
  - `clara status` → "Not recording.";
  - `clara voices` → "No known voices yet…";
  - `clara process` → exits 0 with nothing pending;
  - `clara doctor` → no crash, the speaker line names the configured `DIARIZATION_MODEL`;
  - `clara` and `clara strat` → usage, exit 1, also with a broken config;
  - no config at all → defaults apply (`CALLS_DIR` is `~/Calls`, checked with `clara_config.py --shell`, not by running a command that writes there);
  - invalid TOML, an unknown key, `KEEP_AUDIO = 1`, a bash `config` alone → `clara status` prints the spec's message and exits 1, and the bash `config` is unchanged;
  - `CALLS_DIR = "~/…"` → `--shell` prints the home folder.
- [x] 6.5 Copy `clara clara-menu.sh record.py transcribe.py clara_config.py` to `~/.local/share/clara/` after writing `~/.config/clara/config.toml`, outside a call Done 2026-11-30: install backed up to `~/.local/share/clara-backup-2026-11-30/`, `config.toml` converted from the bash config and validated before the copy, `clara doctor` all ✓.
- [x] 6.6 End-to-end recording with the installed copy and the CLAUDE.md temp-config recipe (`config.toml` with a temp `CALLS_DIR` and `SUMMARY = "off"`): `clara start --no-summary test`, play a 10 s 1 kHz tone, `clara stop` → a transcript appears in the temp `CALLS_DIR`, and the system output is back on the headset. Done 2026-11-30 as a real recording with the installed copy, started from the menu (see 4.3) rather than the temp-config recipe: transcript written with both tracks.

## Workflow follow-up

- Verify the change, then archive it so the deltas update `openspec/specs/` (not done overnight).
- Add a row for this change to `docs/initiatives/README.md` linking to its design.md when archiving.
