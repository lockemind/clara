# Spec Delta

## MODIFIED Requirements

### Requirement: Start with a summary mode

When idle, the menu SHALL offer a Start submenu with one item per summary mode: "Cloud summary (<cloud label>)…", "Private summary (on this Mac)…" and "No summary…", marking the config's `SUMMARY` as the default. The cloud label SHALL be "Claude" for `claude-cli`, "Claude API" for `anthropic`, and the base URL's host for `openai-compatible`. Choosing one SHALL ask for a title (Cancel aborts; empty means no title) and start a recording with that mode's flag passed explicitly.

Verified by: manual

#### Scenario: Private call
- **WHEN** the user picks "Private summary (on this Mac)…" and types "1:1"
- **THEN** a recording starts as if `clara start "1:1" --private` had been run

#### Scenario: Cloud slot on an OpenAI-compatible endpoint
- **WHEN** `SUMMARY_CLOUD_PROVIDER = "openai-compatible"` with `SUMMARY_CLOUD_BASE_URL = "https://llm.example.com/v1"`
- **THEN** the Start submenu shows "Cloud summary (llm.example.com)…"

#### Scenario: Nothing chosen yet
- **WHEN** `config.toml` does not set `SUMMARY`
- **THEN** "No summary…" is marked "— default"

### Requirement: Summarize a call from the menu

The menu SHALL offer, in every state, a "Summarize a call" submenu with "Cloud summary (<cloud label>)…", labelled as in the Start submenu, and "Private summary (on this Mac)…". Each SHALL open a file picker for one Markdown file starting in `CALLS_DIR`, then run `clara summarize <file> --cloud|--private --background` directly. Cancelling the picker SHALL do nothing.

Verified by: manual

#### Scenario: Private summary from the menu
- **WHEN** the user picks "Private summary (on this Mac)…" and chooses a transcript
- **THEN** the menu returns at once and a notification later says the summary was written

#### Scenario: Summarize during a call
- **WHEN** the user summarises a transcript from the menu while recording
- **THEN** the recording continues and the summary is written

#### Scenario: Cloud label for the Anthropic API
- **WHEN** `SUMMARY_CLOUD_PROVIDER = "anthropic"`
- **THEN** the submenu shows "Cloud summary (Claude API)…"
