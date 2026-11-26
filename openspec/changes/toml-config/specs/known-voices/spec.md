# Spec Delta

## MODIFIED Requirements

### Requirement: Each call's voices are kept with its transcript

After writing a transcript, the system SHALL save one voice embedding per separated speaker on the call track or an imported mixed recording in `<CALLS_DIR>/.speakers/<transcript stem>.json`, keyed by the label used in the transcript. The file SHALL survive the audio being deleted.

Verified by: none

#### Scenario: Audio not kept
- **WHEN** `KEEP_AUDIO` is `false` and a call with two remote speakers is processed
- **THEN** `.speakers/<call>.json` holds two voices even after the session folder is deleted

#### Scenario: Naming yourself in an imported recording
- **WHEN** the user asks a question in an imported talk and names that speaker with `clara name`
- **THEN** their voice is added to the library like any other speaker's
