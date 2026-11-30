# Investigation

## Hypotheses

**Lessons already paid for:** none apply. All four are about capturing audio (avfoundation dropping samples, call apps gating silence, Whisper hallucinating on noise, the Multi-Output Device clock). This bug is in sending a notification after the files are written; no audio, transcript or summary is involved.

### H1: The message is pasted into the AppleScript source, so its characters are read as code
- **Test:** the report's reproduction. Both `notify()` functions (`clara:24`, `transcribe.py:139`) build the script text by putting the message between `"…"`: `display notification "<msg>" with title "Clara"`. Send messages with a `"`, with a trailing `\`, and with `x" & (do shell script "touch <marker>") & "`.
- **Result:** a `"` ends the AppleScript string early, and a trailing `\` escapes the closing quote, so both are syntax errors (exit 1, error -2740). The crafted title turns into the expression `"…x" & (do shell script "…") & ""`, which AppleScript runs: the marker file was created.
- **Verdict:** confirmed.

### H2: The failures are invisible because both callers discard `osascript`'s result
- **Test:** read the callers. `clara` runs `osascript … >/dev/null 2>&1 || true`; `transcribe.notify()` uses `capture_output=True` and never checks `returncode`.
- **Result:** yes in both. The discarding is deliberate (a notification must never fail a recording or a transcription) and stays; it's why the bug was never noticed.
- **Verdict:** confirmed. Not a cause; explains the silence.

### H3: Passing the message as an argument (`on run argv`) fixes every case
- **Test:** in a scratch script, not a tracked file, send each message as `osascript -e 'on run argv' -e 'display notification (item 1 of argv) with title "Clara"' -e 'end run' "<msg>"`. Use the three failing messages, the code-running title, Portuguese text with an em dash (`Reunião de equipa — ação`), a message with a newline, and a 2,000-character message. Send them from Python (`subprocess.run` with a list) and from bash (`"$1"`).
- **Result:** exit 0 for every message from both languages. The quote, backslash and code-running title were shown as plain text, and the marker file was not created.
- **Verdict:** confirmed. This is the fix.

### H4: Escaping `\` and `"` before pasting would also fix it
- **Test:** the same messages, with `\` doubled and `"` escaped before pasting into the same script text.
- **Result:** exit 0 for all, no marker.
- **Verdict:** confirmed, and rejected as the fix (see Fix).

### H5: The menu's other `osascript` calls have the same problem
- **Test:** read every `osascript` call in `clara-menu.sh`.
- **Result:** the alert (`fail`), the confirm dialog and the transcript picker already pass their text with `on run a` / `item 1 of a`. The title dialog and the audio file picker contain only fixed text.
- **Verdict:** ruled out. The menu is not affected, and is the pattern to copy.

### H6 (apply): The fix holds with the real `osascript`, in both places
- **Test:** task 3.5, with the installed copy and a temp config. Call `transcribe.notify()` with the three messages from 1.1, with `subprocess.run` wrapped to report the exit status. Then run `clara start --no-summary test` with `CALL_OUTPUT = "Desk \"Main\" Output"`, a device that doesn't exist, so the "couldn't switch output" notification is sent, and `clara stop`.
- **Result:** exit 0 for every message. The code-shaped title's marker file was not created. The recording started with the switch warning, stopped cleanly, and was transcribed with no errors, and the output went back to the headset.
- **Verdict:** confirmed.

## Root Cause

`notify()` in `clara` (line 24) and `notify()` in `transcribe.py` (line 139) build AppleScript source text by inserting the message between double quotes. AppleScript then parses the message as part of the script:
- a `"` or a trailing `\` makes the script invalid, so the notification is not shown;
- a crafted title closes the string and adds its own expression, which runs, including `do shell script`.

Both callers discard `osascript`'s result, so the failure is silent.

The text that reaches these functions includes call titles. An imported recording's title is its file name, so text from outside Clara reaches `transcribe.notify()` through the three background-summary notifications (written, failed, already exists).

## Fix

Pass the message to `osascript` as an argument, never as script text, in both functions. The script is fixed text: `on run argv` / `display notification (item 1 of argv) with title "Clara"` / `end run`, with the message as the argument that follows. In Python, that's one more item in the `subprocess.run` list; in bash, a quoted `"$1"` after the `-e` lines. Both keep discarding failures, so a notification still never fails a recording or a transcription.

Rejected:
- **Escaping `\` and `"`** (H4). It works today, but it's a rule to keep right in two languages, with different quoting in each. It also relies on these two characters being the only special ones in an AppleScript string literal. With an argument there's nothing to escape and nothing to get wrong.
- **Removing quotes from titles**, at `clara start`, import, or when notifying. That changes what the user typed or what a file is called, and it fixes only titles, not `CALL_OUTPUT`.
- **A notification library** (`pync`, `terminal-notifier`). A new dependency for a one-line fix, and `osascript` is already used.

- **Leaves the Mac:** nothing new.
- **Docs:** ARCHITECTURE §2 (the `osascript` row in the tools table says how messages are passed); CLAUDE.md, a new lesson: text never goes into AppleScript source, only through `on run argv`, because the menu, the CLI and the transcriber all call `osascript`, and the next caller would plausibly paste again. README and HOW-IT-WORKS don't describe how notifications are sent, so they don't change.

## Spec Impact

(b) Spec silent. `summary` gets an ADDED requirement: the background-summary notifications show the call title exactly as written, whatever it contains, and a title is never run. Its scenarios: a title with double quotes, one ending in a backslash, and one shaped like AppleScript code, each with its exact notification text and nothing run.

The existing requirements already expect the notification to be shown, but nothing says text from a title is never interpreted. That's the property a future change could break, and the one the reproduce check guards. The `CALL_OUTPUT` notifications in `recording` are fixed by the same code change, and need no new requirement: their text comes from the user's own config.

## Affected Data

None. Transcripts and summaries were written correctly whatever the title; only the notification was lost, and notifications aren't stored.

Whether any past background summary ran code from a title can't be told from Clara's files: the command's effects would be outside them. A title can do that only if it contains a double quote. `~/Calls` was not read for this investigation. To check, list the transcripts whose first heading contains a `"`.
