# Spec Delta

## MODIFIED Requirements

### Requirement: Each call's voices are kept with its transcript

After writing a transcript, the system SHALL save one voice embedding per separated speaker on the call track or an imported mixed recording in `<CALLS_DIR>/.speakers/<transcript stem>.json`, keyed by the label used in the transcript. The file SHALL survive the audio being deleted.

Verified by: none

#### Scenario: Audio not kept
- **WHEN** `KEEP_AUDIO=0` and a call with two remote speakers is processed
- **THEN** `.speakers/<call>.json` holds two voices even after the session folder is deleted

#### Scenario: Naming yourself in an imported recording
- **WHEN** the user asks a question in an imported talk and names that speaker with `clara name`
- **THEN** their voice is added to the library like any other speaker's

### Requirement: Known voices are recognised

For each separated speaker on the call track or an imported mixed recording, the system SHALL score every known person by the best cosine similarity to any of their samples. Pairs SHALL be taken best first, and a pair scoring 0.7 or more SHALL give the speaker that name. Each name SHALL go to at most one speaker per call.

Verified by: unit, `RecognizeTest`

#### Scenario: Close voice
- **WHEN** a speaker's voice scores 0.99 against Ana's sample
- **THEN** the speaker is labelled "Ana"

#### Scenario: Unknown voice
- **WHEN** a speaker scores below 0.7 against everyone
- **THEN** they stay "Speaker N"

#### Scenario: Two speakers close to one person
- **WHEN** two speakers both score above 0.7 against Ana
- **THEN** only the closer one is labelled "Ana"
