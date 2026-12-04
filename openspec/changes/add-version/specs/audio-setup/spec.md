# Spec Delta

## ADDED Requirements

### Requirement: Doctor names the installed version

`clara doctor` SHALL print, with `·`, the installed version as `clara --version` prints it, or that it is unknown. The line SHALL NOT make doctor fail.

Verified by: manual

#### Scenario: Version recorded
- **WHEN** the install recorded `clara 0.1.0 (a1b2c3d, installed 2026-12-04)` and the user runs `clara doctor`
- **THEN** it prints `· clara 0.1.0 (a1b2c3d, installed 2026-12-04)`

#### Scenario: Installed before versions
- **WHEN** no version was recorded
- **THEN** doctor prints `· version unknown (installed before versions) — run ./install.sh`, and the line alone does not make it exit 1
