# Design

## Context

See proposal.md for why. Current state:

- `clara summarize CALL [--private|--cloud]` calls `transcribe.py --summarize CALL MODE`. That runs `summarize_call()` in the foreground, and a cloud summary can take minutes. The mode defaults to `SUMMARY`, or `cloud` when that is `off`. Nothing compares it with how the call was recorded.
- `summarize_call()` keeps only `Path(call).name`. So `X.summary.md` is accepted as a transcript and summarised into `X.summary.summary.md`, and a file from another folder silently resolves to the same name in `CALLS_DIR`.
- `summarize()` sends `SUMMARY_PROMPT + text` (the whole file), takes the title from the file's first line, and silently replaces an existing `<call>.summary.md`. `clara name` suggests re-running `clara summarize` to rewrite it.
- The recorded mode exists only in `.raw/<session>/summary`. That folder is deleted after transcription unless `KEEP_AUDIO=1`. On the author's machine a few transcripts already have no raw folder.
- The transcript is assembled in `process_session()` as a list of lines. The naming hint is inserted at a fixed index (`md[4:4]`), so adding lines at the top shifts it.
- The menu (`clara-menu.sh`) already runs `clara import` directly and shows its output in an alert on failure. `clara import` sends its own notification, so the terminal and the menu behave the same.

## Goals / Non-Goals

**Goals:**
- The privacy rule lives in one place (`transcribe.py`) and is unit-tested. Both the menu and the terminal go through it.
- The menu never blocks on a model.

**Non-Goals:**
- Backfilling front matter into existing transcripts.
- Showing running or queued summaries in the menu's status lines.
- Offering a re-summarise after `clara name` (follow-up).
- More front matter fields (date, duration, languages). Add them when something reads them.

## Decisions

**1. The recorded mode goes in front matter, not in the visible header line.**
Front matter is the standard place for metadata in Markdown. Obsidian and VS Code show it as properties, and the check reads a stable key instead of parsing a sentence meant for people. The value uses the internal vocabulary (`local`, not `private`), so the front matter and `.raw/<call>/summary` mean the same thing. Clara writes plain `key: value` lines and parses them by hand, with no YAML dependency, which follows the stdlib-first convention. Alternatives: a `· summary: private` suffix on the header line (fragile to parse, and it mixes the record with display), or only reading the raw folder (fails with `KEEP_AUDIO=0`).

**2. One helper splits front matter from the body.**
`split_front_matter(text) -> (dict, body)`. It returns `({}, text)` when the file doesn't start with `---\n`. `summarize()` sends `SUMMARY_PROMPT + body` and takes the title from the body's first line. Without this, the summary title would become `# --- — summary`. `clara name` replaces the speaker tag across the whole text, which never touches the front matter, so it needs no change. In `process_session()`, the front matter is prepended after the naming hint is inserted, so `md[4:4]` keeps its meaning.

**3. The recorded-mode lookup: front matter, then `.raw/<stem>/summary`, then unknown.**
The lookup uses the exact stem only. A re-processed `<session>-2.md` with no front matter is treated as unknown rather than guessing that `-2` is a suffix, because some real titles end in `-2`. Unknown errs toward asking, which is the safe direction.

**4. The check lives in `transcribe.py` and signals refusal with exit status 3.**
Exit 3 is distinct from 1 (errors). The menu needs no logic of its own: on 3 it shows the CLI's printed message in a dialog and re-runs with `--allow-cloud`. On a terminal (`sys.stdin.isatty()`) it asks `[y/N]`, and anything but `y`/`yes` declines (exit 3). Messages by mode:
- `local`: "This call was recorded as private."
- `off`: "This call was recorded with no summary."
- unknown: "Clara doesn't know how this call was recorded."
Each is followed by "Send it to Claude anyway?".
Alternatives: an explicit `--cloud` counting as consent (no protection against the wrong file), or the menu reading the front matter itself (the rule in two places, Bash and Python). `--force` and `--yes` were rejected as names: `--force` is vague and could later cover unrelated checks, and `--yes` implies a question the non-interactive path never asks.

**5. An existing summary is refused with exit status 4 unless `--overwrite` is given, even in a terminal.**
A summary may already have been read, shared or relied on, and the replacement isn't guaranteed to be better (a local model can be worse). An accidental overwrite can't be undone, while adding the flag is cheap. Unlike consent, there's no `[y/N]` question in a terminal: the refusal names the flag. Exit 4 is distinct from 1 (errors) and 3 (consent), so the menu can map each status to its own dialog. The check order is file checks → existing summary → consent. You're asked about the cheaper question first, and cancelling the Replace dialog means you never see the privacy dialog. When the dialogs chain, the menu re-runs with every flag added so far (`--overwrite`, then `--allow-cloud`). The `clara name` hint gains `--overwrite`, because that is the command you'd want there. The automatic summary after transcription never hits this: a transcript is always newly written (re-processing gets a new `-N` name), so it has no summary yet. Alternatives:
- keep a `.summary.bak` and overwrite freely (silent, and it doubles the files);
- ask `[y/N]` in a terminal like consent (rejected: the requirement is a refusal);
- one combined dialog for both questions (it hides which risk you're accepting).

**6. `--background` re-launches `transcribe.py` detached after the checks.**
`summarize_call()` validates the file, the existing summary and the consent first. With `--background`, it then starts itself again with `subprocess.Popen(..., start_new_session=True)`, passing the explicit mode, an internal "consent already given" flag, and `--overwrite` only if it was given, with output appended to `process.log`, and returns 0. The child notifies on success or failure. Doing the checks before forking means a refusal comes back synchronously to the menu, which keeps decisions 4 and 5 simple. After taking the summary lock (decision 7), the child checks again for an existing summary unless `--overwrite` was given. Without that, two queued runs of the same call would both pass the up-front check, and the second would silently replace the first. Alternatives: the menu `nohup`s the command itself (then a refusal arrives after the menu has moved on), or `clara` forks (then the check would have to run twice or move into Bash).

**7. Summaries are queued with a blocking file lock.**
`summarize()` takes `fcntl.flock(RAW_DIR/.summary.lock, LOCK_EX)` (blocking) around the model call. That covers on-demand summaries and the automatic one after transcription, so two local models are never loaded together. flock isn't strictly FIFO, but with a single user starting a few summaries, order doesn't matter, only that they don't overlap. When the lock is busy, the waiting run logs "Waiting for another summary to finish". Alternatives: refuse the second summary (the user asked to queue), or a queue directory (more machinery for no gain).

**8. Wrong files are rejected in the CLI, not filtered in the picker.**
AppleScript's `choose file of type` can't tell `x.md` from `x.summary.md`, so the CLI rejects both summary files and paths that don't resolve inside `CALLS_DIR`, and the menu shows the message (exit 1 → alert). A bare call name (no `/`) still resolves in `CALLS_DIR` as today.

**9. The menu item is shown in every state and runs directly, not through launchd.**
Like Import: summarising needs no microphone. A cloud summary only uses the network, and a private one waits on the summary lock. Transcription already waits for the call to end, so a summary can't slow a live recording. The picker uses `choose file of type {"net.daringfireball.markdown", "public.plain-text"} default location (POSIX file CALLS_DIR)`.

## Risks / Trade-offs

- [Old transcripts with no raw folder always ask before a cloud summary] → Intended. It's one dialog per such call, and backfilling was declined.
- [A detached background run that dies (out of memory with the local model) leaves no summary and no notification] → It logs to `process.log` first. The same risk already exists for automatic summaries.
- [The `[y/N]` question blocks a script that runs `clara summarize --cloud` with a terminal attached] → Scripts pass `--allow-cloud`, and with no terminal it never blocks.
- [**BREAKING:** scripts or habits that run `clara summarize <call>` to rewrite a summary now get exit 4] → The message names `--overwrite`. The `clara name` hint and the docs show it.
- [A user who means to replace a summary gets one extra step every time] → Intended. It's one dialog in the menu and one flag in the terminal.
- [Front matter shows as raw `---` lines in a plain text viewer] → Three short lines, and most Markdown tools hide or render them.
- [A summary waiting on the lock while a transcription runs its automatic summary] → It just waits, which is the point of the lock.

## Migration Plan

Deploy with `cp clara clara-menu.sh transcribe.py ~/.local/share/clara/` (or `./install.sh`). Existing transcripts are unchanged, and only new ones get front matter. Roll back by copying the previous files. Transcripts written in the meantime keep their front matter; the old `summarize()` would then send it and title the summary `---`, so re-summarising them after a rollback needs the front matter removed by hand.

## Implementation notes

- `summarize_call()` takes the up-front checks in the order of decision 5 (file → existing summary → consent), and only then forks. The `--background` child gets `--allow-cloud` (consent already given) and an internal `--detached` flag that turns printing into logging and adds the notifications.
- A re-check that finds a summary after the lock exits 4 in the foreground too, so a terminal run that lost the race says so instead of claiming to have written it.
- For exit 3 the CLI prints two lines: the reason with "Send it to Claude anyway?", then "Nothing was sent. To send it, add --allow-cloud." The menu shows only the first line, so the dialog has no terminal advice in it.
- Paths are accepted only when their parent resolves to `CALLS_DIR` itself, so files in `.raw/` or other subfolders are rejected too.
- First draft of `split_front_matter()` worked on string offsets and had to special-case a closing fence at end of file; a line-based version is shorter and handles that case.
- End-to-end on a temp `CALLS_DIR`: a `--no-summary` recording got `summary: off`; two private `--background` summaries started 3 s apart ran one after the other (the second logged "Waiting for another summary to finish"); the same call queued twice wrote once and the second run left it unchanged.

## Follow-ups

- Offer to re-summarise right after `clara name`.
- Show running or queued summaries in the menu's status lines.
