# Tasks

## 1. Front matter in transcripts

- [x] 1.1 Add `split_front_matter(text)` to `transcribe.py` (plain `key: value` lines between `---` fences; `({}, text)` when absent); verify with new unit tests for present, absent and malformed (no closing fence → treated as absent).
- [x] 1.2 In `process_session()`, prepend `---`, `summary: <mode>`, `---` after the naming hint is inserted (read `mode` before the transcript is written); verify with a unit test that the written file starts with the front matter followed by `# <title>`, and that the naming hint still follows the header line.
- [x] 1.3 Make `summarize()` send `SUMMARY_PROMPT + body` and take the title from the body; extend `SummarizeTest` to check that a transcript with front matter gets `# <title> — summary` and that the prompt has no `summary:` line.
- [x] 1.4 Update ARCHITECTURE §5.7 (layout example), README and HOW-IT-WORKS where they show the transcript's top; verify the examples match a freshly written transcript.

## 2. Checks in the CLI

- [x] 2.1 Add `recorded_mode(transcript)`: front matter → `.raw/<stem>/summary` → `None` (unknown); verify with unit tests for each source and for a `-2` stem with no front matter (unknown).
- [x] 2.2 Reject `*.summary.md` and paths outside `CALLS_DIR` in `summarize_call()` (exit 1, message); verify with unit tests, including that a bare call name still resolves.
- [x] 2.3 Add the overwrite check after the file checks: an existing `<call>.summary.md` without `--overwrite` prints that a summary exists and exits 4, also on a TTY. Verify with unit tests for exists/no flag (exit 4, file unchanged, model stubs not called), exists/`--overwrite` (replaced; rename `test_a_rerun_replaces_the_summary` to `test_a_rerun_with_overwrite_replaces_the_summary`), and no summary (written).
- [x] 2.4 Add the consent check after the overwrite check: cloud + recorded `local`/`off`/unknown needs `--allow-cloud` or `y` on a TTY; otherwise print the mode-specific message and exit 3; `local` mode never checks. Verify with unit tests covering each recorded mode × {flag, TTY yes, TTY no, no TTY}, with `ask_claude` stubbed to assert it isn't called on refusal, plus one test that a private call with an existing summary and no flags exits 4, not 3.
- [x] 2.5 Pass `--allow-cloud`, `--overwrite` and `--background` through `cmd_summarize` in `clara` to `transcribe.py`; update the usage text; verify with `bash -n clara` and `clara summarize` with no args printing the new usage.
- [x] 2.6 Change the `clara name` hint in `clara` to `clara summarize <call> --overwrite`; verify by naming a speaker in a test `CALLS_DIR` call that has a summary and checking the printed hint.
- [x] 2.7 Update ARCHITECTURE §4.4 and §5.9, README (Summaries, including the examples at lines 152–153) and HOW-IT-WORKS ("writes or rewrites") for the checks, `--allow-cloud` and `--overwrite`; verify the documented commands match `clara summarize`'s usage.

## 3. Background run and queue

- [x] 3.1 Add `--background`: after the checks, re-launch `transcribe.py --summarize` detached (`start_new_session`, output to `process.log`) with consent already recorded and `--overwrite` only if given, return 0; the child notifies "Summary written: <title>" / "Summary failed: <title> (see process.log)". Verify with a unit test that the re-launch gets the right arguments (Popen stubbed) and isn't started on exit 3 or 4.
- [x] 3.2 Wrap the model call in `summarize()` with a blocking `flock` on `RAW_DIR/.summary.lock`, logging "Waiting for another summary to finish" when busy; verify with a unit test that holds the lock in another process and checks the second summary waits.
- [x] 3.3 After taking the lock, re-check for an existing summary when `--overwrite` wasn't given, and notify "Summary already exists: <title>" without writing; verify with a unit test that creates the summary while the lock is held and checks the waiting run leaves it unchanged.
- [x] 3.4 Document `--background`, the one-at-a-time rule and the re-check in ARCHITECTURE §4.4/§5.9; verify against the code.

## 4. Menu bar

- [x] 4.1 Add "Summarize a call ▸ Cloud summary (Claude)… / Private summary (on this Mac)…" to `clara-menu.sh` in every state, with a `summarize` action: Markdown file picker starting in `CALLS_DIR`, then `clara summarize <file> <flag> --background`; Cancel does nothing. Verify with `bash -n clara-menu.sh` and by running the plugin with no args to see the new items.
- [x] 4.2 Handle exit statuses in a loop that keeps added flags: 4 → "<call> already has a summary. Replace it?" ("Cancel" default, "Replace" adds `--overwrite`); 3 → the CLI's message ("Cancel" default, "Send anyway" adds `--allow-cloud`); any other non-zero → alert with the output. Verify with `bash -n clara-menu.sh`.
- [x] 4.3 Verify the dialogs manually on a test `CALLS_DIR`:
  - an existing summary, then Enter → the summary is unchanged;
  - "Replace" → a new summary;
  - a `summary: local` call with no summary, Cloud, then Enter → nothing is sent;
  - "Send anyway" → a summary is written;
  - a `summary: local` call with a summary, Cloud, then "Replace" → the consent dialog follows;
  - a `.summary.md` → an alert.
- [x] 4.4 Update ARCHITECTURE §4.4.1, README and HOW-IT-WORKS for the new menu item and its two dialogs; verify the described menu matches the plugin output.

## 5. Integration

- [x] 5.1 Run the full unit suite (`~/.local/share/clara/venv/bin/python -m unittest discover tests`) and `openspec validate --all --strict`; both pass.
- [x] 5.2 Copy `clara clara-menu.sh transcribe.py` to `~/.local/share/clara/` and run an end-to-end check with a temp `XDG_CONFIG_HOME`/`CALLS_DIR`: a short test recording gets front matter; two private summaries of different calls started from the menu run one after the other and both notify.
- [x] 5.3 Add a row for this change to `docs/initiatives/README.md` linking to its `design.md`, and record follow-ups (re-summarise after `clara name`; summaries in the menu's status lines).

## Workflow follow-up

- Verify the change, then archive it so the deltas update `openspec/specs/`.
