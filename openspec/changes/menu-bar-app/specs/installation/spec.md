# Spec Delta

## ADDED Requirements

### Requirement: Setup installs the menu bar app

After the environment steps, `clara setup` SHALL copy the built `Clara.app` to `~/Applications/Clara.app` when it is missing or differs, sign it with the "Clara Local Signing" certificate, and open it. Signing SHALL time out with a message rather than wait on an unanswered keychain dialog. A failure SHALL be reported and SHALL NOT stop setup.

Verified by: manual

#### Scenario: Upgrade keeps the microphone
- **WHEN** a new version is installed and `clara setup` re-signs the app with the same certificate
- **THEN** the app records without asking for the microphone again, and no keychain dialog appears

#### Scenario: Nothing changed
- **WHEN** the installed app matches the built one and `clara setup --environment` runs
- **THEN** the app is neither copied nor re-signed

### Requirement: A local code-signing certificate

When the login keychain has no "Clara Local Signing" code-signing identity, `clara setup` SHALL create one, with access for `codesign`, and before the first signing SHALL say that macOS will ask for the login password once and to choose "Always Allow".

Verified by: manual

#### Scenario: First setup
- **WHEN** the keychain has no Clara certificate and the user runs `clara setup`
- **THEN** the certificate is created, setup explains the keychain dialog, and the app is signed after the user answers it

#### Scenario: Certificate kept
- **WHEN** the certificate exists
- **THEN** setup creates no new one
