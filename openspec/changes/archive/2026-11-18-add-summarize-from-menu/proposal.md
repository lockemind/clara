# Proposal

## Why

Most transcripts have no summary: calls recorded with `--no-summary`, failed summaries, and calls whose speakers were named afterwards. `clara summarize` can catch up, but only from a terminal, and it defaults to `SUMMARY` (cloud), so a private call is one mistyped command away from Claude. It also silently replaces an existing summary, which may be one you've already relied on. A menu item would make both slips one click away, so the checks come first.

## What Changes

- New menu item **Summarize a call ▸ Cloud summary (Claude)… / Private summary (on this Mac)…**, shown in every state. It opens a file picker in `CALLS_DIR` and summarises in the background, with a notification when done or an alert on failure.
- **Privacy check before a cloud summary.** If the call was recorded `local`, `off`, or its mode can't be found:
  - in a terminal, `clara summarize` asks `Send it to Claude anyway? [y/N]`;
  - without a terminal it refuses with exit status 3, which the menu turns into a dialog where Cancel is the default.
  - `--allow-cloud` gives consent up front. Private summaries are never checked.
- **BREAKING: an existing summary is kept unless `--overwrite` is given.** Without it, `clara summarize` refuses with exit status 4, even in a terminal. The menu asks "Replace it?" (Cancel default) and re-runs with the flag. The `clara name` reminder now shows `--overwrite`.
- **`clara summarize --background`** does every check synchronously, then writes the summary in a detached process.
- **One summary at a time.** Manual and automatic summaries queue behind each other.
- **Wrong files are rejected.** `*.summary.md` and paths outside `CALLS_DIR` exit 1 (today a summary file gets summarised).
- **New transcripts get front matter** `summary: cloud|local|off`, so the check works after `.raw/` is gone. Summaries ignore it.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `summary`: privacy check, `--allow-cloud`, `--overwrite`, `--background`, wrong-file rejection, one at a time, front matter ignored.
- `transcript-output`: front matter with the summary mode.
- `menu-bar`: the Summarize submenu, picker, consent and replace dialogs, alerts.
- `known-voices`: the `clara name` reminder includes `--overwrite`.

## Impact

- `transcribe.py`: writing front matter and the helper to split it off, the recorded-mode lookup, the overwrite and consent checks, the background re-launch, the summary lock, and unit tests.
- `clara`: `summarize` passes the new flags through; usage text; the `clara name` hint.
- `clara-menu.sh`: the submenu, picker and dialogs.
- No new dependencies.
- Docs: README, ARCHITECTURE (§4.4, §4.4.1, §5.7, §5.9), HOW-IT-WORKS, the initiatives index.
- Existing transcripts aren't rewritten. Without front matter or a raw folder, a call counts as unknown, so a cloud summary asks first.

## Out of scope

- Backfilling front matter into existing transcripts.
- Offering to re-summarise right after `clara name` (follow-up).
- Showing running or queued summaries in the menu's status lines.
- Front matter fields beyond `summary`.
