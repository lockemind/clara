# Spec Delta

## MODIFIED Requirements

### Requirement: Cloud summaries run Claude bare

In `cloud` mode the system SHALL run `claude -p --model SUMMARY_MODEL` with no tools, no setting sources, a strict empty MCP config and no session persistence, from `CALLS_DIR`. When `SUMMARY_CLAUDE_CONFIG_DIR` is set it SHALL be used as `CLAUDE_CONFIG_DIR`; otherwise the inherited one applies.

Verified by: unit, `SummarizeTest.test_claude_runs_with_the_configured_account`

#### Scenario: Work account
- **WHEN** `SUMMARY_CLAUDE_CONFIG_DIR = "~/.claude-work"`
- **THEN** claude runs with `CLAUDE_CONFIG_DIR` set to that folder
