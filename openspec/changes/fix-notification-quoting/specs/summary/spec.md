# Spec Delta

## ADDED Requirements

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
