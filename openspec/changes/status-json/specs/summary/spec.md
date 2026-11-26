# Spec Delta

## ADDED Requirements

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

## MODIFIED Requirements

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
