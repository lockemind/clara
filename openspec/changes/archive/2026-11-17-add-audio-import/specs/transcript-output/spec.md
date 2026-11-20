# Spec Delta

## MODIFIED Requirements

### Requirement: Missing or silent tracks are warned about

The system SHALL add a warning when a track file is missing or under 1 KB ("No <track> track was recorded.") and when a track is silent, with a hint: check the Multi-Output Device for the call track, or the input device and microphone permission for the mic track. An imported session SHALL get neither track warning, only "The recording was silent." when its recording is silent.

Verified by: manual

#### Scenario: Call audio not routed
- **WHEN** `others.wav` is all silence
- **THEN** the transcript has a warning that the others track was silent, pointing at the Multi-Output Device

#### Scenario: Imported recording
- **WHEN** an imported recording with speech is transcribed
- **THEN** the transcript has no warning about missing me or others tracks
