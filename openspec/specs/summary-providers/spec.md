# summary-providers Specification

## Purpose

Decide which model writes a call's summary, where the transcript goes to get there, and where the credentials come from, so that a private call never leaves the Mac and a cloud call goes only where the user chose.

## Requirements

### Requirement: Two summary slots

A `cloud` summary SHALL be written by the cloud slot's provider, `SUMMARY_CLOUD_PROVIDER`: `claude-cli`, `anthropic` or `openai-compatible`. A `local` summary SHALL be written by the local slot's provider, `SUMMARY_LOCAL_PROVIDER`: `mlx` or `openai-compatible`. Each slot SHALL use its own model (`SUMMARY_CLOUD_MODEL`, `SUMMARY_LOCAL_MODEL`) and, for `openai-compatible`, its own base URL.

Verified by: unit

#### Scenario: Cloud slot on the Anthropic API
- **WHEN** `SUMMARY_CLOUD_PROVIDER = "anthropic"` and a call recorded `cloud` is transcribed
- **THEN** its summary is written through the Anthropic API with `SUMMARY_CLOUD_MODEL`

#### Scenario: Local slot on a local server
- **WHEN** `SUMMARY_LOCAL_PROVIDER = "openai-compatible"`, `SUMMARY_LOCAL_BASE_URL = "http://localhost:11434/v1"` and the user runs `clara summarize <call> --private`
- **THEN** the summary is requested from that server with `SUMMARY_LOCAL_MODEL`, and the MLX model is not loaded

### Requirement: The local slot never leaves the Mac

`SUMMARY_LOCAL_BASE_URL` SHALL be an `http` or `https` URL whose host is `localhost`, `127.0.0.1` or `::1`. Any other host SHALL be an invalid config, so a `local` summary can only reach this Mac.

Verified by: unit

#### Scenario: Remote host in the local slot
- **WHEN** the config sets `SUMMARY_LOCAL_BASE_URL = "https://llm.example.com/v1"`
- **THEN** every `clara` command except the usage prints `clara: <file>: SUMMARY_LOCAL_BASE_URL must point at this Mac (localhost, 127.0.0.1 or ::1), not llm.example.com` and exits 1, and nothing is sent

### Requirement: Where a cloud summary goes

The cloud slot's destination SHALL be: Anthropic, through the `claude` CLI, for `claude-cli`; `api.anthropic.com` for `anthropic`; the base URL's host for `openai-compatible`. A cloud slot SHALL count as leaving the Mac unless it is `openai-compatible` with a base URL on `localhost`, `127.0.0.1` or `::1`.

Verified by: unit

#### Scenario: Endpoint on this Mac
- **WHEN** `SUMMARY_CLOUD_PROVIDER = "openai-compatible"` and `SUMMARY_CLOUD_BASE_URL = "http://127.0.0.1:8080/v1"`
- **THEN** the cloud slot does not count as leaving the Mac

#### Scenario: Anthropic API
- **WHEN** `SUMMARY_CLOUD_PROVIDER = "anthropic"`
- **THEN** the cloud slot leaves the Mac, and its destination is named "Claude (the Anthropic API)"

### Requirement: What a summary request sends

Every provider SHALL be sent the fixed summary prompt followed by the transcript without its front matter, and nothing else from the call: no audio, no voice embeddings, no other transcript. An API key SHALL be sent only to the provider it belongs to.

Verified by: unit

#### Scenario: Request body
- **WHEN** any provider is asked for a summary of a transcript with front matter
- **THEN** the request carries the summary prompt and the transcript body, and contains no `summary:` front matter line

### Requirement: The claude CLI runs bare

The `claude-cli` provider SHALL run `claude -p --model SUMMARY_CLOUD_MODEL` with no tools, no setting sources, a strict empty MCP config and no session persistence, from `CALLS_DIR`. When `SUMMARY_CLAUDE_CONFIG_DIR` is set it SHALL be used as `CLAUDE_CONFIG_DIR`; otherwise the inherited one applies.

Verified by: unit

#### Scenario: Work account
- **WHEN** `SUMMARY_CLAUDE_CONFIG_DIR = "~/.claude-work"`
- **THEN** claude runs with `CLAUDE_CONFIG_DIR` set to `<home>/.claude-work`

### Requirement: The Anthropic API is called directly

The `anthropic` provider SHALL send one request to `https://api.anthropic.com` with `SUMMARY_CLOUD_MODEL` and Clara's own key. It SHALL ignore `ANTHROPIC_API_KEY`, `ANTHROPIC_BASE_URL` and any other Anthropic credential or endpoint from the environment or from other tools' login profiles.

Verified by: unit

#### Scenario: Another tool's settings in the environment
- **WHEN** `ANTHROPIC_BASE_URL=https://proxy.example.com` and `ANTHROPIC_API_KEY` are set, and Clara's key is in the Keychain
- **THEN** the request goes to `api.anthropic.com` with Clara's key

### Requirement: OpenAI-compatible endpoints

The `openai-compatible` provider SHALL POST one chat completion with the slot's model and a single user message to `<base URL>/chat/completions`, with an `Authorization: Bearer` header only when that slot has a key.

Verified by: unit

#### Scenario: Local server without a key
- **WHEN** the local slot is `openai-compatible` and no local key is set
- **THEN** the request has no `Authorization` header

### Requirement: MLX runs in process

The `mlx` provider SHALL load `SUMMARY_LOCAL_MODEL` with MLX in the transcriber's own process and send nothing over the network.

Verified by: unit

#### Scenario: Private summary with MLX
- **WHEN** a call is summarised in `local` mode with `SUMMARY_LOCAL_PROVIDER = "mlx"`
- **THEN** no network request is made and the summary comes from the MLX model

### Requirement: Where API keys come from

A key SHALL be read from the environment, else from the macOS Keychain (service `clara`): for `anthropic`, `CLARA_ANTHROPIC_API_KEY` or account `anthropic`; for a cloud `openai-compatible`, `CLARA_OPENAI_API_KEY` or account `openai-compatible`; for a local `openai-compatible`, `CLARA_LOCAL_OPENAI_API_KEY` or account `openai-compatible-local`. Keys are credentials, not settings.

Verified by: unit

#### Scenario: Key in the Keychain only
- **WHEN** `CLARA_ANTHROPIC_API_KEY` is unset and the Keychain holds service `clara`, account `anthropic`
- **THEN** the Anthropic provider uses the Keychain key

#### Scenario: Missing Anthropic key
- **WHEN** the cloud slot is `anthropic` and neither place has a key
- **THEN** the summary fails with a message naming `CLARA_ANTHROPIC_API_KEY` and `clara setup`, and nothing is sent

### Requirement: A failed provider call writes nothing

When a provider fails (no key, refused key, rate limit after retries, overloaded, timeout, unreachable server, a transcript too long for the model, or the model declining), the summary SHALL fail with a message naming the provider and the reason, and no summary file SHALL be written. A transcript too long for the model SHALL NOT be cut short and retried.

Verified by: unit

#### Scenario: Local server not running
- **WHEN** the local slot points at `http://localhost:11434/v1` and nothing listens there
- **THEN** the summary fails with a message naming that address, and no `<call>.summary.md` is written

### Requirement: Choosing with clara setup

`clara setup` SHALL ask, in a terminal, which summary mode to use after each call and which provider, model and base URL each chosen slot uses, then set only those keys in `config.toml`, leaving every other line unchanged. Without a terminal it SHALL exit 1 saying to run it in one.

Verified by: unit; manual

#### Scenario: Private summaries with MLX
- **WHEN** the user runs `clara setup` and picks local summaries with MLX
- **THEN** `config.toml` gets `SUMMARY = "local"` and `SUMMARY_LOCAL_PROVIDER = "mlx"`, and its other lines are unchanged

#### Scenario: No terminal
- **WHEN** `clara setup` runs with stdin not a terminal
- **THEN** it prints "clara setup asks questions: run it in a terminal." and exits 1, and `config.toml` is unchanged

### Requirement: Setup asks before choosing a cloud summary

When the user picks `cloud` and the cloud slot leaves the Mac, `clara setup` SHALL show what is sent (the summary prompt and each call's transcript) and to where, and ask `Send every call recorded as cloud there? [y/N]`. Only `y` SHALL save the choice.

Verified by: unit

#### Scenario: Consent given
- **WHEN** the user picks cloud with the Anthropic API and answers `y`
- **THEN** `config.toml` gets `SUMMARY = "cloud"` and `SUMMARY_CLOUD_PROVIDER = "anthropic"`, and setup exits 0

#### Scenario: Consent refused
- **WHEN** the user picks cloud with the Anthropic API and answers Enter
- **THEN** setup prints "Nothing was changed.", `config.toml` is unchanged, and setup exits 1

### Requirement: Setup stores keys in the Keychain

When the chosen provider needs a key that neither place has, `clara setup` SHALL offer to store one in the Keychain under the service and account above, typed without echo and never written to `config.toml`, a file or the terminal history.

Verified by: manual

#### Scenario: Storing the Anthropic key
- **WHEN** the user picks the Anthropic API, has no key, and accepts storing one
- **THEN** the key is saved in the Keychain as service `clara`, account `anthropic`, and `config.toml` contains no key

### Requirement: Summaries are off until chosen

While `config.toml` does not set `SUMMARY`, `clara start` and `clara import` SHALL record the call with no summary and, unless `--cloud`, `--private` or `--no-summary` chose the mode for that call, print "Summaries are off until you choose: run clara setup." Writing any `SUMMARY` value, `off` included, counts as a choice.

Verified by: unit, `CliJsonTest.test_import_reminds_to_choose_a_summary_until_one_is_chosen`

#### Scenario: Fresh install
- **WHEN** `config.toml` has no `SUMMARY` and the user runs `clara start "Standup"`
- **THEN** the session's summary mode is `off`, and the hint is printed

#### Scenario: A flag chooses for this call
- **WHEN** `config.toml` has no `SUMMARY` and the user runs `clara start --private "1:1"`
- **THEN** the call is recorded `local`, and the hint is not printed
