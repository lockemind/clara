# Spec Delta

## MODIFIED Requirements

### Requirement: Originals are never changed

The system SHALL copy each imported file into a new session folder under `<CALLS_DIR>/.raw/` as the session's mixed recording, keeping its format. It SHALL NOT move, modify or delete the original. A session SHALL become pending only after the copy is complete.

Verified by: unit

#### Scenario: Audio not kept
- **WHEN** `KEEP_AUDIO` is `false` and an imported recording has been transcribed
- **THEN** the session's copy is gone and the original file is unchanged
