# Bug Report

## Symptom

**Stage:** notifications, from `summarize` (`transcribe.py`) and from `record` (`clara`).

A macOS notification whose text contains a double quote (`"`), or ends with a backslash (`\`), is never shown. Nothing reports the failure: the transcriber ignores `osascript`'s result, and `clara` sends it to `/dev/null` with `|| true`.

A title can also make the notification run code. A title such as `x" & (do shell script "…") & "` runs the shell command inside it when a notification carrying that title is sent.

The text that reaches a notification:

| Notification | Comes from | Who controls it |
|---|---|---|
| "Summary written: <title>", "Summary failed: <title> (see process.log)", "Summary already exists: <title>" | The transcript's `# <title>` line, sent when a summary is written in the background (`clara summarize --background`, which every "Summarize a call" menu item uses) | Whoever typed the call title at `clara start` or in the menu's title dialog. For an imported recording, the **file's name**, which can come from anyone (a shared folder, a download, a phone transfer) |
| "No call audio captured yet — is the output set to '<CALL_OUTPUT>'?", "Couldn't switch output to '<CALL_OUTPUT>' …" | `CALL_OUTPUT` in `config.toml` | The user |

The other notifications carry fixed text, a count, or a session or file name made only of `a-z`, `0-9` and `-`, so they never contain these characters.

**How often:** never reported from real use; found by reading the code (`clara:24`, `transcribe.py:139`), then reproduced below. Whether any existing title contains a double quote is unknown: `~/Calls` was not read.

## Reproduction

Ran on 2026-11-30, with the installed copy and an empty temp config (`XDG_CONFIG_HOME` pointing at a temp folder whose `config.toml` sets a temp `CALLS_DIR` and `SUMMARY = "off"`). No audio is needed: the bug is in sending the notification.

1. **Transcriber.** Call the real `transcribe.notify()` with `subprocess.run` wrapped to report `osascript`'s exit status:
   - `Summary written: Weekly sync` → exit 0, notification shown.
   - `Summary written: 1:1 "Q4" review` → exit 1, `syntax error: A identifier can't go after this """. (-2740)`, nothing shown.
   - `Summary written: notes \` → exit 1, same error, nothing shown.
2. **CLI.** Run `clara`'s `osascript` line as written in `notify()`, without its `>/dev/null 2>&1 || true`:
   - `… set to 'Calls Output'?` → exit 0.
   - `… set to 'Desk "Main" Output'?` → exit 1, same syntax error.
   - `Recording started \` → exit 1, same syntax error.
3. **Code runs.** Call `transcribe.notify("Summary written: " + title)` with `title = x" & (do shell script "touch <scratch>/notify-marker") & "` → the marker file is created.

**Unrun:** the full path through the app, which is importing a file with such a name, then picking its transcript in the menu's "Summarize a call". It needs a summary model to run, but the "Summary failed: <title>" notification would carry the title even if the model is missing. The steps above call the same function that path ends in.

## Expected vs Actual

**Expected:**
- `summary`, "Summarising in the background": `clara summarize --background` SHALL notify "Summary written: <title>" or "Summary failed: <title> (see process.log)", and "Summary already exists: <title>" when another run wrote it first.
- `recording`, "Silence is reported during the call": notify asking whether the output is set to `CALL_OUTPUT`.

These hold for any title or device name. The specs say nothing about running code from a title, and no requirement allows it.

**Actual:**
- With a `"` or a trailing `\` in the title or in `CALL_OUTPUT`, no notification is shown, silently.
- With a crafted title, the notification runs the shell command in it, as the user.

## Severity

Neither audio nor transcripts are lost or wrong: the transcript and summary files are written correctly, and only the notification goes missing.

The code execution is the serious part. An imported recording whose file name is crafted runs a shell command, with the user's permissions, when its transcript is summarised from the menu. That's a local security bug, not a lost-notification annoyance.
