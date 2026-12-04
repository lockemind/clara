# Spec Delta

## MODIFIED Requirements

### Requirement: Status as JSON

`clara status --json` SHALL print exactly one JSON object followed by a newline on standard output, and nothing else there, and exit 0. Its fields SHALL be `schema`, `state`, `session`, `warnings`, `pending`, `failed`, `transcribing`, `config` and `version` (the line `clara --version` prints, or `null` when no version was recorded). Without `--json`, `clara status` SHALL print the same text as before.

Verified by: unit

#### Scenario: Idle
- **WHEN** nothing is recording, nothing is pending and the user runs `clara status --json`
- **THEN** it prints one object with `"state": "idle"`, `"session": null`, `"warnings": []`, `"pending": 0`, `"failed": 0`, and exits 0

#### Scenario: Text output unchanged
- **WHEN** the user runs `clara status` without `--json` while idle
- **THEN** it prints "Not recording." as before

#### Scenario: Version
- **WHEN** the install recorded `clara 0.1.0 (a1b2c3d, installed 2026-12-04)`
- **THEN** `version` is `"clara 0.1.0 (a1b2c3d, installed 2026-12-04)"`; with no recorded version it is `null`
