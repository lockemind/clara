# Proposal

## Why

Clara can write a summary in exactly two ways: the `claude` CLI (`ask_claude`, `transcribe.py:614`) or one MLX model in process (`ask_local`, `transcribe.py:626`). A user without a Claude Code login, or with a local model served by another tool, has no option.

The setting that picks the backend is also the consent value. `cloud` means "Claude through the CLI" in the consent question (`transcribe.py:731`), the menu labels, the `doctor` checks and the transcript front matter. Adding a backend without separating the two would make "cloud" mean several destinations while the consent text still names one.

`SUMMARY` defaults to `cloud`, so a new user's first transcript leaves the machine unless they found the setting first. That default must not be published.

Depends on `toml-config` (one config definition) and, for the menu labels, on `status-json`.

## What Changes

- **Two slots, each with a provider.** The summary mode keeps its three values, `cloud`, `local` and `off`, and keeps meaning *where the transcript goes*. Each of the two modes that write a summary gets its own provider setting:
  - cloud slot: `claude` CLI, Anthropic API, or an OpenAI-compatible endpoint;
  - local slot: in-process MLX, or an OpenAI-compatible endpoint on this Mac.
- **Local is enforced, not inferred.** The local slot accepts only a loopback address (`localhost`, `127.0.0.1`, `::1`). Any other address there stops Clara with a message, and nothing is sent. So `--private` keeps its promise whichever provider is configured.
- **Four providers** in the first version: OpenAI-compatible HTTP (base URL, model, optional key), Anthropic API (model, key), `claude` CLI (as today), in-process MLX (as today). The HTTP clients use the standard library.
- **Keys never live in the config file.** An API key is read from an environment variable, or from the macOS Keychain when the variable is not set. A key found in `config.toml` is an error. Background runs started from the menu have no shell environment, so the Keychain is the path that works there.
- **BREAKING No cloud by default.** `SUMMARY` no longer defaults to `cloud`. Until the user chooses, calls are transcribed with no summary and Clara says once how to choose. A first-run question records the choice.
- **BREAKING Config keys renamed** to follow the slots: `SUMMARY_MODEL` becomes the cloud slot's model and `LOCAL_SUMMARY_MODEL` the local slot's. The old names are reported as unknown keys with the new name in the message.
- **The consent question names the destination.** "Send it to Claude anyway?" becomes a question naming the configured cloud provider and, for an OpenAI-compatible endpoint, its host. The flow is unchanged: `--allow-cloud`, the terminal question, exit 3 without a terminal.
- **The summary says who wrote it.** The attribution line at the top of `<call>.summary.md` names the provider and the model, and the host for an OpenAI-compatible endpoint. The warning on local summaries stays.
- **`clara doctor` checks the configured providers:** the CLI login as today, a key being present for the API providers, the endpoint answering for an OpenAI-compatible one, the model being downloaded for MLX. It fails only for the slot `SUMMARY` uses and mentions the other.
- **Menu labels** name the configured providers in place of the fixed "(Claude)" and "(on this Mac)".

### What leaves the Mac

Today a cloud summary sends the fixed summary prompt and the transcript without its front matter to Anthropic, through the `claude` CLI. This change adds two destinations, each only when the user has configured it as the cloud provider:

- the Anthropic API, directly over HTTPS;
- the base URL of an OpenAI-compatible endpoint, which can be any server the user names.

What is sent is the same in every case: the prompt and the transcript body. No audio, no voice embeddings, no file names beyond what the transcript text contains. The API key goes only to its own provider.

Consent is given by configuring a cloud provider and choosing `cloud` as the mode (in config, or per call with `--cloud`). It is refused per call with `--private` or `--no-summary`, or for good by leaving the mode `off` or `local`. A call recorded as `local`, `off` or unknown is never sent without `--allow-cloud` or a `y` at the terminal, exactly as today. With no choice made, nothing is sent.

## Capabilities

### New Capabilities

- `summary-providers`: which providers exist, how each slot's provider is chosen, the loopback rule for the local slot, where credentials come from, how each provider is called (including the bare `claude` invocation, which moves here from `summary`), and what each sends.

### Modified Capabilities

- `summary`: the default mode is no longer `cloud`; the consent question and the attribution line name the provider; "Cloud summaries run Claude bare" and "Local summaries stay on the Mac and say so" are reworded around slots, with the provider detail moved to `summary-providers`.
- `configuration`: the provider keys and their defaults; the renamed model keys; the `SUMMARY` default; a key in the config file is an error.
- `audio-setup`: "Doctor checks the summary account" becomes a check of the configured providers.
- `menu-bar`: the Start and Summarize submenu labels name the configured providers.
- `installation`: the first-run question about summaries.

`transcript-output` is not modified: the front matter keeps `summary: <mode>`, which records how the call was recorded, not who summarised it.

## Impact

- **Code:** `transcribe.py` (`ask_claude`, `ask_local`, `summarize`, `cloud_consent`, `CONSENT_REASONS`, the `--summary` choices), a new providers module, the config module, `clara` (`cmd_doctor`, the `SUMMARY` comment and usage text), `clara-menu.sh` or its successor (labels), `install.sh` (first-run question, starter config), and `tests/` (each provider against a fake HTTP server or a stubbed subprocess, the loopback rule, key lookup order, consent wording).
- **Config keys (proposed names, flat as agreed in `toml-config`):**
  - `SUMMARY`: default changes from `cloud` to `off`;
  - `SUMMARY_CLOUD_PROVIDER`: `claude-cli` (default), `anthropic` or `openai-compatible`;
  - `SUMMARY_CLOUD_MODEL`: replaces `SUMMARY_MODEL`, default `claude-opus-5-5`; no default for `openai-compatible`;
  - `SUMMARY_CLOUD_BASE_URL`: empty; required for `openai-compatible`;
  - `SUMMARY_LOCAL_PROVIDER`: `mlx` (default) or `openai-compatible`;
  - `SUMMARY_LOCAL_MODEL`: replaces `LOCAL_SUMMARY_MODEL`, same default;
  - `SUMMARY_LOCAL_BASE_URL`: empty; required for `openai-compatible`, loopback only;
  - `SUMMARY_CLAUDE_CONFIG_DIR`: unchanged, used by `claude-cli` only.
- **Existing data:** transcripts in `~/Calls` keep their front matter and stay summarisable; existing summaries are not rewritten and keep their old attribution line. Pending sessions in `~/Calls/.raw` keep the mode in their `summary` file and are summarised by whichever provider that slot has when they are processed. The owner's `config.toml` needs the two renamed keys and an explicit `SUMMARY`.
- **Docs:** `README.md` (requirements, Summaries, Config, and a plain statement of what leaves the machine and when), `ARCHITECTURE.md` (§1 Goals & constraints, §4.4.1 Menu bar, §5.9 Summary, §6 Configuration, §8 Extension points), `HOW-IT-WORKS.md` (the summary step), `CLAUDE.md` (the cloud-summary cautions).
- **Dependencies:** none new. HTTP through `urllib`, the Keychain through the system `security` tool.

## Open questions

To settle in the design, each with a proposed default:

- **Where the first-run question is asked.** Proposed: a `clara setup` command that the installer runs and the user can run again, writing the choice into `config.toml`. The alternative is asking inside `install.sh` only, which a Homebrew formula cannot do.
- **The environment variable and Keychain item names.** Proposed: `ANTHROPIC_API_KEY` for the Anthropic provider and `CLARA_OPENAI_API_KEY` for the OpenAI-compatible one, so a key exported for another tool is not sent to an arbitrary endpoint by accident; Keychain items under the service name `clara`.
- **One OpenAI-compatible key or one per slot.** Proposed: the local slot sends no key unless one is set under its own name.
- **Whether a cloud provider on a loopback address needs consent.** Proposed: yes. The cloud slot is always treated as leaving the Mac, so the rule stays one sentence long.
- **Long transcripts.** Today the whole transcript is sent in one request. Proposed: keep that, and report the provider's error when a model's context is too small. Chunking is out of scope.
- **The summary prompt's language.** It asks for English sections today. Out of scope here; tracked in the release initiative with the default-languages question.
