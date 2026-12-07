## MODIFIED Requirements

### Requirement: Recording keys and defaults

The system SHALL accept these recording keys with these defaults: `CALLS_DIR` (`~/Calls`), `MIC_DEVICE` (`default`), `CAPTURE` (`tap`, or `blackhole`), `CAPTURE_DEVICE` (`BlackHole 2ch`), `SWITCH_OUTPUT` (`true`), `SILENCE_CHECK_SECONDS` (`30`, a whole number of seconds, `0` or more). `CAPTURE_DEVICE` and `SWITCH_OUTPUT` apply only to BlackHole capture.

Verified by: unit, `ConfigFileTest.test_defaults_without_a_file`

#### Scenario: Specific mic
- **WHEN** the config sets `MIC_DEVICE` to a name listed by `clara devices`
- **THEN** `me.wav` is recorded from that device

#### Scenario: Negative delay
- **WHEN** the config sets `SILENCE_CHECK_SECONDS = -5`
- **THEN** `clara status` prints `clara: <file>: SILENCE_CHECK_SECONDS must be a whole number, 0 or more, not -5` and exits 1

#### Scenario: Unknown capture
- **WHEN** the config sets `CAPTURE = "loopback"`
- **THEN** `clara status` prints `clara: <file>: CAPTURE must be one of tap, blackhole, not 'loopback'` and exits 1
