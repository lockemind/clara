# Spec Delta

## MODIFIED Requirements

### Requirement: Recording keys and defaults

The system SHALL accept these recording keys with these defaults: `CALLS_DIR` (`~/Calls`), `MIC_DEVICE` (`default`), `CAPTURE_DEVICE` (`BlackHole 2ch`), `SWITCH_OUTPUT` (`true`), `SILENCE_CHECK_SECONDS` (`30`, a whole number of seconds, `0` or more).

Verified by: unit, `ConfigFileTest.test_defaults_without_a_file`

#### Scenario: Specific mic
- **WHEN** the config sets `MIC_DEVICE` to a name listed by `clara devices`
- **THEN** `me.wav` is recorded from that device

#### Scenario: Negative delay
- **WHEN** the config sets `SILENCE_CHECK_SECONDS = -5`
- **THEN** `clara status` prints `clara: <file>: SILENCE_CHECK_SECONDS must be a whole number, 0 or more, not -5` and exits 1

## ADDED Requirements

### Requirement: Removed keys are named

The key `CALL_OUTPUT` SHALL be an invalid config whose message says Clara now builds the call output itself and to delete the line.

Verified by: unit

#### Scenario: Old call output key
- **WHEN** the config sets `CALL_OUTPUT = "Calls Output"`
- **THEN** `clara status` prints `clara: <file>: CALL_OUTPUT was removed: Clara now builds the call output itself; delete this line` and exits 1
