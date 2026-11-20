# Spec Delta

## MODIFIED Requirements

### Requirement: Naming reminds about the summary

When the call already has a summary, `clara name` SHALL say that the summary still uses the old name and show the `clara summarize` command to rewrite it, including `--overwrite`.

Verified by: none

#### Scenario: Summary exists
- **WHEN** a speaker is named in a call with `<call>.summary.md`
- **THEN** the output suggests `clara summarize <call> --overwrite`
