# known-voices

## Purpose

Remember remote speakers' voices once the user names them, and put their names on them automatically in later calls.

## Requirements

### Requirement: Each call's voices are kept with its transcript

After writing a transcript, the system SHALL save one voice embedding per separated speaker on the call track or an imported mixed recording in `<CALLS_DIR>/.speakers/<transcript stem>.json`, keyed by the label used in the transcript. The file SHALL survive the audio being deleted.

Verified by: none

#### Scenario: Audio not kept
- **WHEN** `KEEP_AUDIO` is `false` and a call with two remote speakers is processed
- **THEN** `.speakers/<call>.json` holds two voices even after the session folder is deleted

#### Scenario: Naming yourself in an imported recording
- **WHEN** the user asks a question in an imported talk and names that speaker with `clara name`
- **THEN** their voice is added to the library like any other speaker's

### Requirement: Naming a speaker

`clara name CALL WHO NAME` SHALL replace `WHO` with `NAME` on every turn of that transcript, move the call's saved voice from `WHO` to `NAME`, and add it to the voice library (`VOICES_FILE`, default `~/.config/clara/voices.json`) as a sample for `NAME`. `CALL` MAY include the `.md` suffix.

Verified by: unit, `NameSpeakerTest.test_renames_the_speaker_and_remembers_the_voice`

#### Scenario: Name a speaker
- **WHEN** the user runs `clara name 2026-10-22_1432_standup "Speaker 2" "Ana"`
- **THEN** every "Speaker 2" turn reads "Ana" and voices.json gains a sample for Ana

### Requirement: Naming is idempotent

Naming the same speaker of the same call again SHALL NOT add a duplicate sample. Naming a speaker with the name they already have (`WHO` equal to `NAME`) SHALL save their voice.

Verified by: unit, `NameSpeakerTest.test_naming_again_does_not_duplicate_the_sample`

#### Scenario: Name twice
- **WHEN** the user names "Speaker 2" as "Ana", then runs `clara name CALL "Ana" "Ana"`
- **THEN** Ana has one sample from that call

### Requirement: Naming errors change nothing

`clara name` SHALL exit 1 without changing anything when the transcript doesn't exist or `WHO` doesn't appear in it. When the call has no saved voice for `WHO`, it SHALL still rename and say the voice won't be recognised.

Verified by: unit, `NameSpeakerTest.test_an_unknown_label_changes_nothing`

#### Scenario: Unknown label
- **WHEN** the user names "Speaker 9" in a call that has only two speakers
- **THEN** the command exits 1 and neither the transcript nor voices.json changes

### Requirement: Naming reminds about the summary

When the call already has a summary, `clara name` SHALL say that the summary still uses the old name and show the `clara summarize` command to rewrite it, including `--overwrite`.

Verified by: none

#### Scenario: Summary exists
- **WHEN** a speaker is named in a call with `<call>.summary.md`
- **THEN** the output suggests `clara summarize <call> --overwrite`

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

### Requirement: Listing known voices

`clara voices` SHALL list each known name with its number of samples, or explain how to name a speaker when there are none. An unreadable voices file SHALL count as empty.

Verified by: none

#### Scenario: Empty library
- **WHEN** voices.json doesn't exist
- **THEN** `clara voices` prints how to use `clara name`
