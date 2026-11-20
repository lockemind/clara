# Spec Delta

## ADDED Requirements

### Requirement: Summarize a call from the menu

The menu SHALL offer, in every state, a "Summarize a call" submenu with "Cloud summary (Claude)…" and "Private summary (on this Mac)…". Each SHALL open a file picker for one Markdown file starting in `CALLS_DIR`, then run `clara summarize <file> --cloud|--private --background` directly. Cancelling the picker SHALL do nothing.

Verified by: manual

#### Scenario: Private summary from the menu
- **WHEN** the user picks "Private summary (on this Mac)…" and chooses a transcript
- **THEN** the menu returns at once and a notification later says the summary was written

#### Scenario: Summarize during a call
- **WHEN** the user summarises a transcript from the menu while recording
- **THEN** the recording continues and the summary is written

### Requirement: Consent dialog for a cloud summary

When `clara summarize` exits 3, the menu SHALL show its message in a dialog with "Cancel" (the default) and "Send anyway". "Send anyway" SHALL re-run the same command with `--allow-cloud`; "Cancel" SHALL send nothing.

Verified by: manual

#### Scenario: Private call sent to the cloud by mistake
- **WHEN** the user picks "Cloud summary (Claude)…", chooses a call recorded as private, and presses Enter in the dialog
- **THEN** nothing is sent to Claude

#### Scenario: Deliberate cloud summary
- **WHEN** the user picks "Send anyway" in that dialog
- **THEN** a cloud summary is written in the background

### Requirement: Confirm before replacing a summary

When `clara summarize` exits 4, the menu SHALL show "<call> already has a summary. Replace it?" with "Cancel" (the default) and "Replace". "Replace" SHALL re-run the same command with `--overwrite`; "Cancel" SHALL change nothing. Each re-run after a dialog SHALL keep the flags added by earlier dialogs.

Verified by: manual

#### Scenario: Summary kept
- **WHEN** the user chooses a transcript that has a summary and presses Enter in the dialog
- **THEN** the existing summary is unchanged and nothing is sent

#### Scenario: Summary replaced
- **WHEN** the user picks "Replace"
- **THEN** a new summary is written in the background over the old one

#### Scenario: Replacing the summary of a private call in the cloud
- **WHEN** the user picks "Cloud summary (Claude)…" for a call recorded as private that has a summary, and picks "Replace"
- **THEN** the consent dialog follows, and only "Send anyway" sends the call, with both `--overwrite` and `--allow-cloud`

### Requirement: Summary errors are shown

When `clara summarize` exits with any status other than 0, 3 or 4, the menu SHALL show its output in an alert.

Verified by: manual

#### Scenario: Summary file picked
- **WHEN** the user chooses a `*.summary.md` file in the picker
- **THEN** an alert says to pick the transcript and nothing is summarised
