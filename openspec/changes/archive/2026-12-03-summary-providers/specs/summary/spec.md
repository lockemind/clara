# Spec Delta

## MODIFIED Requirements

### Requirement: Summary mode is fixed at the start of the call

The system SHALL read the summary mode (`cloud`, `local` or `off`) from the session's `summary` file, written by `clara start` from `SUMMARY` (default `off`) or `--cloud`, `--private` (local) or `--no-summary` (off). A session retried later SHALL keep that mode.

Verified by: manual

#### Scenario: Private call retried later
- **WHEN** a call was started with `--private`, failed to transcribe, and is retried after `SUMMARY` changed to `cloud`
- **THEN** its summary is written by the local slot's provider

#### Scenario: Nothing chosen yet
- **WHEN** `config.toml` does not set `SUMMARY` and a call is started without a flag
- **THEN** the session's mode is `off` and no summary is written

### Requirement: A separate summary file

The system SHALL write `<call>.summary.md` next to the transcript, atomically, starting with `# <title> — summary` and a line naming the model and provider that wrote it and linking the transcript. The transcript SHALL NOT be modified. A re-run SHALL replace the summary only when overwriting is allowed.

Verified by: unit, `SummarizeTest.test_writes_a_separate_file_and_leaves_the_transcript_alone`, `test_a_rerun_with_overwrite_replaces_the_summary`

#### Scenario: Cloud summary
- **WHEN** the call "stand-up" is summarised in cloud mode with `SUMMARY_CLOUD_PROVIDER = "claude-cli"`
- **THEN** `call.summary.md` starts with `# stand-up — summary` and "Written by <SUMMARY_CLOUD_MODEL> through the claude CLI from [the transcript](call.md)."

#### Scenario: Cloud summary through the Anthropic API
- **WHEN** the call is summarised with `SUMMARY_CLOUD_PROVIDER = "anthropic"`
- **THEN** the line reads "Written by <the model that answered> through the Anthropic API from [the transcript](call.md)."

#### Scenario: OpenAI-compatible endpoint
- **WHEN** the call is summarised by an `openai-compatible` provider at `https://llm.example.com/v1` with model `m1`
- **THEN** the line reads "Written by m1 at llm.example.com from [the transcript](call.md)."

#### Scenario: Local summary with MLX
- **WHEN** the call is summarised with `SUMMARY_LOCAL_PROVIDER = "mlx"`
- **THEN** the line reads "Written by the local model <model name> with MLX on this Mac from [the transcript](call.md)."

### Requirement: Local summaries stay on the Mac and say so

In `local` mode the system SHALL use the local slot's provider, send nothing off the Mac, and start the summary with a warning to check it against the transcript, whichever local provider wrote it.

Verified by: unit, `SummarizeTest.test_private_uses_the_local_model_and_says_so`

#### Scenario: Private call
- **WHEN** a call is summarised in local mode
- **THEN** the cloud slot's provider is not called and the summary contains "⚠️ Local models can miss or invent actions"

#### Scenario: Private call on a local server
- **WHEN** a call is summarised in local mode with `SUMMARY_LOCAL_PROVIDER = "openai-compatible"`
- **THEN** the request goes only to the loopback base URL and the summary carries the same warning

### Requirement: Summarising on demand

`clara summarize CALL` SHALL (re)write the summary of an existing transcript, in the mode `--private` or `--cloud` gives, else `SUMMARY`. With neither flag and `SUMMARY` `off` or not set, it SHALL print "Choose a summary: add --private (on this Mac) or --cloud." and exit 1, sending nothing. It SHALL exit 1 when the transcript doesn't exist, and replace an existing summary only as "An existing summary is kept unless overwriting is asked for" allows.

Verified by: unit

#### Scenario: Call recorded with --no-summary
- **WHEN** `SUMMARY = "off"` and the user runs `clara summarize 2026-10-23_1431_stand-up --cloud --allow-cloud`
- **THEN** a cloud summary is written

#### Scenario: No mode chosen anywhere
- **WHEN** `SUMMARY = "off"` and the user runs `clara summarize 2026-10-23_1431_stand-up`
- **THEN** it prints "Choose a summary: add --private (on this Mac) or --cloud.", sends nothing, and exits 1

#### Scenario: Summary already exists
- **WHEN** the call already has a summary and the user runs `clara summarize <call>` without `--overwrite`
- **THEN** the old summary is kept and the command exits 4

### Requirement: Consent before a cloud summary of a non-cloud call

When an on-demand summary is `cloud`, the cloud slot leaves the Mac, and the recorded mode is `local`, `off` or unknown, the system SHALL NOT send the transcript without consent: `--allow-cloud`, or `y` to `Send it to <destination> anyway? [y/N]`, asked only when stdin is a terminal and `--json` is not given. Otherwise it SHALL exit 3, printing why, or with `--json` reporting the JSON consent outcome. A `local` summary, and a cloud slot on this Mac, SHALL never be checked.

Verified by: unit

#### Scenario: Private call in a terminal
- **WHEN** the user runs `clara summarize <call> --cloud` with the cloud slot on the Anthropic API, on a call recorded `local`, and answers with Enter
- **THEN** the question read "This call was recorded as private. Send it to Claude (the Anthropic API) anyway? [y/N]", nothing is sent, and the command exits non-zero

#### Scenario: Private call without a terminal
- **WHEN** `clara summarize <call> --cloud` runs with no terminal on a call recorded `local`, the cloud slot on `https://llm.example.com/v1`
- **THEN** it prints "This call was recorded as private. Send it to llm.example.com anyway?" and "Nothing was sent. To send it, add --allow-cloud.", sends nothing, and exits 3

#### Scenario: Private call with --json in a terminal
- **WHEN** the user runs `clara summarize <call> --cloud --json` from a terminal on a call recorded `local`
- **THEN** no question is asked, nothing is sent, and it exits 3 with the JSON consent outcome

#### Scenario: Consent given up front
- **WHEN** the user runs `clara summarize <call> --cloud --allow-cloud` on a call recorded `local`
- **THEN** a cloud summary is written without a question

#### Scenario: Cloud slot on this Mac
- **WHEN** the cloud slot is `openai-compatible` at `http://localhost:8080/v1` and the user runs `clara summarize <call> --cloud` on a call recorded `local`, without a terminal
- **THEN** no question is asked and the summary is written

#### Scenario: Cloud call
- **WHEN** the call was recorded `cloud`
- **THEN** a cloud summary is written without a question

#### Scenario: Private summary of a cloud call
- **WHEN** the user runs `clara summarize <call> --private` on a call recorded `cloud`
- **THEN** a local summary is written without a question

### Requirement: A failed summary never costs the transcript

If the automatic summary fails, the system SHALL log why, notify "Summary failed (retry with: clara summarize <call>)", write no summary file, and still count the session as transcribed.

Verified by: unit for no summary file, `SummarizeTest.test_a_failed_provider_writes_nothing`; the log and notification of the automatic run: none

#### Scenario: claude not logged in
- **WHEN** the cloud slot is `claude-cli` and claude exits with an error
- **THEN** the transcript exists, the session is not marked failed, and a notification gives the retry command

#### Scenario: Provider call fails
- **WHEN** the slot's provider fails (for example the Anthropic key is missing, or the local server is down)
- **THEN** the transcript exists, the session is not marked failed, no `<call>.summary.md` is written, and a notification gives the retry command

## REMOVED Requirements

### Requirement: Cloud summaries run Claude bare
**Reason**: How each provider is called now lives in the `summary-providers` capability; the `claude` CLI is one of three cloud providers.
**Migration**: Same behaviour with `SUMMARY_CLOUD_PROVIDER = "claude-cli"` (the default) and `SUMMARY_CLOUD_MODEL` in place of `SUMMARY_MODEL`. See `summary-providers`, "The claude CLI runs bare".
