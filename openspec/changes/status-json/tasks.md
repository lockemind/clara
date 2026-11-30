# Tasks

## 1. Pin the current text output

- [x] 1.1 Before changing `clara`, add golden tests that build session folders in a temp `CALLS_DIR` (idle; recording; recording with `others.wav` silent; with `me.wav` silent; with both; interrupted; 2 pending; 1 failed) and capture today's `clara status` text for each through a temp app folder; verify the tests pass against the unchanged bash `cmd_status`.

## 2. Status module

- [x] 2.1 Add `clara_status.py` (stdlib only, imports `clara_config`) that builds the status object: `state`, `session` (name, title, summary, `started` as ISO 8601 with offset, `elapsed_seconds`), `pending`, `failed`, `config` (`calls_dir`, `summary`), `schema: 1`; verify with unit tests for each state in the recording spec, including `null` values and the "Custom calls folder" scenario.
- [x] 2.2 Add the silence warnings (`no_call_audio`, `mic_silent`) with the same zero-bytes-after-the-header rule as `track_silent` in `clara`, only while recording; verify with unit tests on WAV files of zeros and of non-zero samples, and the "Idle with no warnings" scenario.
- [x] 2.3 Render the text output from the object; verify the golden tests from 1.1 pass byte for byte against the module.
- [x] 2.4 Add `--json` output and the error object for a `ConfigError` (`{"schema": 1, "error": …}`, exit 1); verify with tests that standard output parses as exactly one JSON object for every state, and the "Invalid config" scenario.
- [x] 2.5 Verify the "Reading status changes nothing" requirement: a test snapshots the temp `CALLS_DIR` tree (names, sizes, mtimes) before and after both outputs, with and without `.lock`, and finds no difference; another checks that importing `clara_status` loads neither numpy nor `transcribe`.

## 3. Transcription flag

- [x] 3.1 In `transcribe.py`, write the run's pid into `.raw/.lock` once the lock is held (truncate, write, flush); verify with a unit test that a run holding the lock leaves its pid in the file.
- [x] 3.2 In `clara_status.py`, set `transcribing` from that pid (missing file, empty file, garbage or dead pid → `false`); verify with unit tests for each case and the "A run is transcribing one of two sessions" scenario, using the test's own pid as the live one.

## 4. CLI status

- [x] 4.1 In `clara`, route `status` (with optional `--json`) to `clara_status.py` without the `--shell` config step, keeping the "not installed" hint; verify with `bash -n clara` and the golden tests run through `clara status`.
- [x] 4.2 Remove the bash `cmd_status`; keep `current_session`, `is_running` and `track_silent` for `start`, `stop` and the silence watcher; verify with `grep -n cmd_status clara` (none) and `bash -n clara`.
- [x] 4.3 Document `clara status --json` in README (command list) and in a new ARCHITECTURE subsection under §4.4 holding the status field table, the warning codes and the versioning rule; verify every field in the module's output appears in the table.

## 5. Summarize outcomes

- [x] 5.1 Refactor `summarize_call` and `cloud_consent` in `transcribe.py` to return an outcome (`written`, `started`, `exists`, `consent_needed`, `error`, with the spec's fields), and print today's sentences from it when `--json` is not given; verify the existing summarize tests pass unchanged.
- [x] 5.2 Add `--json`: one JSON object on standard output, progress lines on standard error, no `input()` call, and a foreground model failure as `error` instead of a traceback; verify with a unit test per outcome in the summary spec, with the model stubbed.
- [x] 5.3 Add the consent tests the privacy rule requires: consent refused (`--cloud --json`, recorded `local`, stdin a terminal) → no question, the stubbed cloud call never runs, exit 3 with the exact object in the spec; unknown recording → `reason` "Clara doesn't know how this call was recorded.", `recorded_mode` `null`, exit 3; consent given (`--allow-cloud`) → the stubbed cloud call runs once, `written`, exit 0. Verify the three tests pass.
- [x] 5.4 Document the summarize outcomes in the ARCHITECTURE subsection from 4.3 and in §5.9, marking `message` and `reason` as display text; verify every outcome and field in the spec is listed.

## 6. CLI summarize and errors

- [x] 6.1 In `clara`, accept `--json` on `summarize` and pass it to `transcribe.py`; verify with `bash -n clara` and an e2e run of `clara summarize <missing> --json` → `outcome: error`, exit 1.
- [x] 6.2 Add `--json` to `clara_config.py --shell` so a `ConfigError` prints the error object, and make `clara` pass it when the arguments contain `--json`; verify with a test that runs `clara summarize x --json` and `clara status --json` with `KEEP_AUDIO = 1` → one error object each, exit 1.
- [x] 6.3 With `--json`, report an unknown option through `"$PY" -c` and `json.dumps` instead of `die`; verify `clara summarize x --bogus --json` prints one error object and exits 1, and that without `--json` the message is unchanged.

## 7. Integration

- [x] 7.1 Run the unit tests with `~/.local/share/clara/venv/bin/python -m unittest discover tests`; all pass.
- [x] 7.2 Run `bash -n` on `clara`, `clara-menu.sh` and `install.sh`; no output.
- [x] 7.3 Run `openspec validate --all --strict`; valid.
- [x] 7.4 Add `clara_status.py` to the files `install.sh` copies and to the copy command in CLAUDE.md; verify with `grep -n clara_status install.sh CLAUDE.md`.
- [x] 7.5 Outside a call, and only after `toml-config` is installed, copy `clara`, `clara_status.py`, `clara_config.py` and `transcribe.py` to `~/.local/share/clara/`.
- [x] 7.6 End-to-end with a temp `XDG_CONFIG_HOME` whose `clara/config.toml` sets a temp `CALLS_DIR` and `SUMMARY = "off"`:
  - `clara status` → "Not recording.";
  - `clara status --json` → one object, `"state": "idle"`, `config.calls_dir` is the temp folder;
  - `clara start --no-summary test`, then `clara status --json` → `"state": "recording"` with a growing `elapsed_seconds`;
  - play a 10 s 1 kHz tone, then `clara stop` → while transcribing, `clara status --json` shows `"transcribing": true`, and `false` once the transcript appears;
  - switch the system output back to the headset.
- [x] 7.7 Manual menu check (the SwiftBar plugin still reads the text output):
  - Idle → the menu bar shows `◯`.
  - Start ▸ "No summary…" with title "status test" → a red `● 0m0Xs` that counts up.
  - Stop recording → back to `◯`, with "1 recording(s) waiting for / in transcription" under it until the transcript is written.
  - Summarize a call ▸ "Cloud summary (Claude)…", pick a transcript recorded with `--private`, Cancel the dialog → no summary file appears.

## Workflow follow-up

- Verify the change, then archive it so the deltas update `openspec/specs/`.
- Add a row for this change to `docs/initiatives/README.md` linking to its design.md when archiving.
