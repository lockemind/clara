## ADDED Requirements

### Requirement: The app may ask to record system audio

`Clara.app` SHALL declare why it records system audio (`NSAudioCaptureUsageDescription`), so that a recording started from it can ask macOS for the system-audio permission, and that permission SHALL survive an upgrade signed with the same certificate, like the microphone's.

Verified by: manual (owner check)

#### Scenario: First call from the app
- **WHEN** the first recording is started from the app with the tap
- **THEN** macOS asks once whether Clara may record system audio, and after Allow `others.wav` holds the call
