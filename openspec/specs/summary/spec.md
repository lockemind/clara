# summary

## Purpose

Write a short summary next to each transcript (what happened, next steps per person, references to look up), either through Claude in the cloud or with a local model, without ever changing the transcript.

## Requirements

### Requirement: Summary mode is fixed at the start of the call

The system SHALL read the summary mode (`cloud`, `local` or `off`) from the session's `summary` file, written by `clara start` from `SUMMARY` (default `cloud`) or `--cloud`, `--private` (local) or `--no-summary` (off). A session retried later SHALL keep that mode.

Verified by: manual

#### Scenario: Private call retried later
- **WHEN** a call was started with `--private`, failed to transcribe, and is retried after `SUMMARY` changed to `cloud`
- **THEN** its summary is written with the local model

### Requirement: Summaries only for calls with speech

The system SHALL write a summary automatically only when the mode is `cloud` or `local` and the transcript has at least one line of speech.

Verified by: none

#### Scenario: No speech
- **WHEN** a transcript contains `_No speech detected._`
- **THEN** no summary is written

### Requirement: A separate summary file

The system SHALL write `<call>.summary.md` next to the transcript, atomically, starting with `# <title> — summary` and a line naming the model that wrote it and linking the transcript. The transcript SHALL NOT be modified. A re-run SHALL replace the summary only when overwriting is allowed.

Verified by: unit, `SummarizeTest.test_writes_a_separate_file_and_leaves_the_transcript_alone`, `test_a_rerun_with_overwrite_replaces_the_summary`

#### Scenario: Cloud summary
- **WHEN** the call "stand-up" is summarised in cloud mode
- **THEN** `call.summary.md` starts with `# stand-up — summary` and "Written by <SUMMARY_MODEL> from [the transcript](call.md)."

### Requirement: Summary content

The system SHALL ask for three Markdown sections in English: Summary (5–8 bullets), Next steps (per person, "Me" for the user, with timestamps, plus Unassigned), and References (no invented URLs). The model SHALL receive the transcript without its front matter, and the summary's title SHALL come from the transcript's `# <title>` line, not from the front matter.

Verified by: unit, `SummarizeTest`

#### Scenario: Prompt sent to the model
- **WHEN** any summary is written
- **THEN** the model receives the fixed summary prompt followed by the whole transcript except its front matter

#### Scenario: Transcript with front matter
- **WHEN** the transcript starts with front matter followed by `# stand-up`
- **THEN** the summary starts with `# stand-up — summary`, and the prompt contains no `summary:` line

### Requirement: Cloud summaries run Claude bare

In `cloud` mode the system SHALL run `claude -p --model SUMMARY_MODEL` with no tools, no setting sources, a strict empty MCP config and no session persistence, from `CALLS_DIR`. When `SUMMARY_CLAUDE_CONFIG_DIR` is set it SHALL be used as `CLAUDE_CONFIG_DIR`; otherwise the inherited one applies.

Verified by: unit, `SummarizeTest.test_claude_runs_with_the_configured_account`

#### Scenario: Work account
- **WHEN** `SUMMARY_CLAUDE_CONFIG_DIR = "~/.claude-work"`
- **THEN** claude runs with `CLAUDE_CONFIG_DIR` set to that folder

### Requirement: Local summaries stay on the Mac and say so

In `local` mode the system SHALL use `LOCAL_SUMMARY_MODEL` through MLX, send nothing off the Mac, and start the summary with a warning to check it against the transcript.

Verified by: unit, `SummarizeTest.test_private_uses_the_local_model_and_says_so`

#### Scenario: Private call
- **WHEN** a call is summarised in local mode
- **THEN** Claude is not called and the summary contains "⚠️ Local models can miss or invent actions"

### Requirement: A failed summary never costs the transcript

If the automatic summary fails, the system SHALL log it, notify "Summary failed (retry with: clara summarize <call>)", and still count the session as transcribed.

Verified by: none

#### Scenario: claude not logged in
- **WHEN** claude exits with an error
- **THEN** the transcript exists, the session is not marked failed, and a notification gives the retry command

### Requirement: Summarising on demand

`clara summarize CALL [--private|--cloud] [--allow-cloud] [--overwrite] [--background]` SHALL (re)write the summary for an existing transcript, using `SUMMARY` by default, or `cloud` when `SUMMARY` is `off`. An existing summary SHALL be replaced only as described in "An existing summary is kept unless overwriting is asked for". It SHALL exit 1 when the transcript doesn't exist.

Verified by: none

#### Scenario: Call recorded with --no-summary
- **WHEN** `SUMMARY=off` and the user runs `clara summarize 2026-10-23_1431_stand-up --allow-cloud`
- **THEN** a cloud summary is written

#### Scenario: Summary already exists
- **WHEN** the call already has a summary and the user runs `clara summarize <call>` without `--overwrite`
- **THEN** the old summary is kept and the command exits 4

### Requirement: An existing summary is kept unless overwriting is asked for

When `<call>.summary.md` exists and `--overwrite` isn't given, `clara summarize` SHALL print that the call already has a summary, write nothing, send nothing, and exit 4, also when stdin is a terminal. This check SHALL come after the file checks and before the consent check.

Verified by: unit

#### Scenario: Summary exists, no flag
- **WHEN** `<call>.summary.md` exists and the user runs `clara summarize <call> --private`
- **THEN** the command exits 4, no model runs, and the summary file is unchanged

#### Scenario: Summary exists, overwrite given
- **WHEN** `<call>.summary.md` exists and the user runs `clara summarize <call> --private --overwrite`
- **THEN** the summary is replaced

#### Scenario: No summary yet
- **WHEN** the call has no summary
- **THEN** it is written without `--overwrite`

#### Scenario: Existing summary of a private call sent to the cloud
- **WHEN** a call recorded `local` has a summary and `clara summarize <call> --cloud` runs without a terminal
- **THEN** it exits 4, not 3: the overwrite check comes first

### Requirement: The recorded summary mode is looked up

For an on-demand summary, the system SHALL take the call's recorded summary mode from the transcript's front matter, otherwise from the raw session's `summary` file with the same name, and otherwise treat it as unknown.

Verified by: unit

#### Scenario: Old transcript with its raw folder
- **WHEN** a transcript has no front matter and `.raw/<call>/summary` says `local`
- **THEN** the recorded mode is `local`

#### Scenario: Old transcript without its raw folder
- **WHEN** a transcript has no front matter and no raw session folder
- **THEN** the recorded mode is unknown

### Requirement: Consent before a cloud summary of a non-cloud call

When an on-demand summary is `cloud` and the recorded mode is `local`, `off` or unknown, the system SHALL NOT send the transcript unless consent is given: `--allow-cloud`, or `y` to a `Send it to Claude anyway? [y/N]` question asked when stdin is a terminal and `--json` is not given. Without a terminal it SHALL print why and exit 3; with `--json` it SHALL report the JSON consent outcome and exit 3. A `local` summary SHALL never be checked.

Verified by: unit

#### Scenario: Private call in a terminal
- **WHEN** the user runs `clara summarize <call> --cloud` on a call recorded `local` and answers with Enter
- **THEN** nothing is sent to Claude and the command exits non-zero

#### Scenario: Private call without a terminal
- **WHEN** `clara summarize <call> --cloud` runs with no terminal on a call recorded `local`
- **THEN** it prints that the call was recorded as private, sends nothing, and exits 3

#### Scenario: Private call with --json in a terminal
- **WHEN** the user runs `clara summarize <call> --cloud --json` from a terminal on a call recorded `local`
- **THEN** no question is asked, nothing is sent, and it exits 3 with the JSON consent outcome

#### Scenario: Consent given up front
- **WHEN** the user runs `clara summarize <call> --cloud --allow-cloud` on a call recorded `local`
- **THEN** a cloud summary is written without a question

#### Scenario: Cloud call
- **WHEN** the call was recorded `cloud`
- **THEN** a cloud summary is written without a question

#### Scenario: Private summary of a cloud call
- **WHEN** the user runs `clara summarize <call> --private` on a call recorded `cloud`
- **THEN** a local summary is written without a question

### Requirement: Only transcripts are summarised

`clara summarize` SHALL exit 1 with a message, sending nothing, when CALL names a summary file (`*.summary.md`) or a path outside `CALLS_DIR`.

Verified by: unit

#### Scenario: Summary file picked
- **WHEN** the user runs `clara summarize 2026-10-23_1431_stand-up.summary.md`
- **THEN** it exits 1 saying to pick the transcript, and no `.summary.summary.md` is written

#### Scenario: File from another folder
- **WHEN** CALL is a path to a `.md` file outside `CALLS_DIR`
- **THEN** it exits 1 saying only transcripts in `CALLS_DIR` can be summarised

### Requirement: Summarising in the background

With `--background`, `clara summarize` SHALL do every check (transcript exists, right file, existing summary, consent) before returning, then write the summary in a detached process, log to the transcriber log, and notify "Summary written: <title>" or "Summary failed: <title> (see process.log)".

Verified by: manual

#### Scenario: Background summary
- **WHEN** `clara summarize <call> --private --background` runs
- **THEN** it returns at once with exit 0, and a notification later says the summary was written

#### Scenario: Refused before going to the background
- **WHEN** `clara summarize <call> --cloud --background` runs without a terminal on a call recorded `local`
- **THEN** it exits 3 at once and no background process starts

#### Scenario: Same call queued twice
- **WHEN** two background summaries of the same call without a summary are started without `--overwrite`, and the first is written while the second waits its turn
- **THEN** the second writes nothing and notifies "Summary already exists: <title>"

### Requirement: One summary at a time

The system SHALL write at most one summary at a time, whether started on demand or after transcription. A summary started while another is being written SHALL wait for it and then run.

Verified by: manual

#### Scenario: Two summaries started together
- **WHEN** two private summaries are started from the menu a few seconds apart
- **THEN** the second starts only after the first is written, and both summaries are written

### Requirement: Summarize outcome as JSON

`clara summarize CALL … --json` SHALL print exactly one JSON object followed by a newline on standard output, and nothing else there. It SHALL have `schema`, `outcome` and `mode`, plus `call` (the transcript name) once CALL names a transcript. The exit statuses SHALL be the same as without `--json`. Without `--json`, the output SHALL be the same text as before.

Verified by: unit

#### Scenario: Private summary written
- **WHEN** the user runs `clara summarize 2026-11-26_1430_weekly-sync --private --json` and the summary is written
- **THEN** it prints `{"schema": 1, "outcome": "written", "mode": "local", "call": "2026-11-26_1430_weekly-sync", "summary": "<CALLS_DIR>/2026-11-26_1430_weekly-sync.summary.md"}` and exits 0

### Requirement: One outcome per result

`outcome` SHALL be one of: `written` (exit 0, with `summary`, the summary's path), `started` (exit 0, the summary is being written in the background), `exists` (exit 4, a summary exists and `--overwrite` was not given), `consent_needed` (exit 3, with `reason` and `recorded_mode`), or `error` (exit 1, with `message`).

Verified by: unit

#### Scenario: Background summary started
- **WHEN** `clara summarize <call> --private --background --json` passes every check
- **THEN** it prints `"outcome": "started"` and exits 0 at once

#### Scenario: Summary already exists
- **WHEN** the call has a summary and `--overwrite` is not given
- **THEN** it prints `"outcome": "exists"`, writes nothing, sends nothing, and exits 4

#### Scenario: Not a transcript
- **WHEN** CALL names `2026-11-26_1430_weekly-sync.summary.md`
- **THEN** it prints `"outcome": "error"` with a `message` saying to pick the transcript, and exits 1

#### Scenario: The model fails in the foreground
- **WHEN** the summary model fails while `clara summarize <call> --private --json` runs without `--background`
- **THEN** it prints `"outcome": "error"` with the failure in `message`, no traceback on standard output, and exits 1

### Requirement: JSON consent outcome

With `--json`, a cloud summary of a call recorded `local`, `off` or unknown, without `--allow-cloud`, SHALL send nothing, ask no question even when stdin is a terminal, and print `"outcome": "consent_needed"` with `reason` (the sentence the text output prints first) and `recorded_mode` (`local`, `off` or `null`), and exit 3.

Verified by: unit

#### Scenario: Consent refused (not given) for a private call
- **WHEN** the user runs `clara summarize <call> --cloud --json` on a call recorded `local`, from a terminal
- **THEN** no question is asked, nothing is sent to Claude, it prints `{"schema": 1, "outcome": "consent_needed", "mode": "cloud", "call": "<call>", "reason": "This call was recorded as private.", "recorded_mode": "local"}`, and exits 3

#### Scenario: Consent refused for an unknown recording
- **WHEN** the user runs `clara summarize <call> --cloud --json` on a transcript with no recorded mode
- **THEN** nothing is sent, `reason` is "Clara doesn't know how this call was recorded.", `recorded_mode` is `null`, and it exits 3

#### Scenario: Consent given
- **WHEN** the user runs `clara summarize <call> --cloud --allow-cloud --json` on a call recorded `local`
- **THEN** the transcript is sent for a cloud summary, it prints `"outcome": "written"`, and exits 0

### Requirement: Notifications show the title as written

The notifications of a background summary ("Summary written: <title>", "Summary failed: <title> (see process.log)", "Summary already exists: <title>") SHALL be shown with the title exactly as it appears in the transcript, whatever characters it contains. No part of a title SHALL ever be run as a command or script.

Verified by: unit, `NotifyTest`; manual (fix-notification-quoting, task 3.6)

#### Scenario: Title with double quotes
- **WHEN** the call titled `1:1 "Q4" review` is summarised with `--background`
- **THEN** a notification reads `Summary written: 1:1 "Q4" review`

#### Scenario: Title ending in a backslash
- **WHEN** the call titled `notes \` is summarised with `--background` and the summary fails
- **THEN** a notification reads `Summary failed: notes \ (see process.log)`

#### Scenario: Title shaped like a script
- **WHEN** an imported recording named `x" & (do shell script "touch /tmp/marker") & ".m4a` is transcribed and then summarised from the menu
- **THEN** the notification shows that name as text after "Summary written: ", and `/tmp/marker` is not created
