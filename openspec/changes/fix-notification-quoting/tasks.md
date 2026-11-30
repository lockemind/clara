# Tasks

## 1. Reproduce

- [x] 1.1 Add `NotifyTest` to `tests/test_transcribe.py`. It puts a fake `osascript` first on `PATH`, which records its arguments to a file, calls `transcribe.notify()` with `Summary written: 1:1 "Q4" review`, `Summary failed: notes \ (see process.log)` and `Summary written: x" & (do shell script "touch <marker>") & "`, and asserts for each that the message is passed as its own argument and appears in no `-e` script text. Run it and confirm it FAILS on today's code (the message is inside the `-e` text).
- [x] 1.2 Add a test to `NotifyTest` that loads `clara`'s `notify()` function into bash (extracted from the script by its `notify() {` line), runs it with the same fake `osascript` and the messages `… set to 'Desk "Main" Output'?` and `Recording started \`, and makes the same assertions. Run it and confirm it FAILS on today's code.

## 2. Fix

- [x] 2.1 In `transcribe.py`, make `notify()` run `osascript` with the fixed script `on run argv` / `display notification (item 1 of argv) with title "Clara"` / `end run` and the message as the following argument, still ignoring the result; verify 1.1 passes.
- [x] 2.2 In `clara`, make `notify()` do the same with `"$1"` after the `-e` lines, keeping `>/dev/null 2>&1 || true`; verify 1.2 passes and `bash -n clara` prints nothing.
- [x] 2.3 Docs: in ARCHITECTURE §2, the `osascript` row says messages are passed as arguments (`on run argv`), never pasted into the script; in CLAUDE.md "Lessons already paid for", add that text never goes into AppleScript source, only through `on run argv`, because a quote breaks it and a crafted title runs code. Verify with `grep -n "on run argv" ARCHITECTURE.md CLAUDE.md`.

## 3. Integration

- [x] 3.1 Run the unit tests with `~/.local/share/clara/venv/bin/python -m unittest discover tests`; all pass.
- [x] 3.2 Run `bash -n clara`; no output.
- [x] 3.3 Run `openspec validate --all --strict`; valid.
- [x] 3.4 Outside a call, copy `clara` and `transcribe.py` to `~/.local/share/clara/`; verify with `diff -q` against the repo.
- [x] 3.5 End-to-end with the installed copy and a temp `XDG_CONFIG_HOME` whose `clara/config.toml` sets a temp `CALLS_DIR`, `SUMMARY = "off"` and `CALL_OUTPUT = "Desk \"Main\" Output"` (a device that doesn't exist):
  - with the real `osascript`, `transcribe.notify()` returns exit 0 for each message in 1.1, with `subprocess.run` wrapped to report it, and the marker file from the code-shaped title is not created;
  - `clara start --no-summary test` prints the "couldn't switch output" warning and sends its notification; `clara stop` ends the recording; the system output is the headset afterwards.
- [x] 3.6 Manual check (you): during 3.5, the notifications appear in Notification Centre, reading `Summary written: 1:1 "Q4" review`, `Summary failed: notes \ (see process.log)`, the code-shaped title shown as plain text, and `Couldn't switch output to 'Desk "Main" Output' — the other side may not be recorded`.
