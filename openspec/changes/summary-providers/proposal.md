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
- **Four providers** in the first version: OpenAI-compatible HTTP (base URL, model, optional key), Anthropic API (model, key), `claude` CLI (as today), in-process MLX (as today). The OpenAI-compatible client uses the standard library; the Anthropic API goes through the official `anthropic` SDK (see Impact).
- **Keys never live in the config file.** An API key is read from an environment variable, or from the macOS Keychain when the variable is not set. A key found in `config.toml` is an error. Background runs started from the menu have no shell environment, so the Keychain is the path that works there.
- **BREAKING No cloud by default.** `SUMMARY` no longer defaults to `cloud`. Until the user chooses, calls are transcribed with no summary and `clara start` and `clara import` say how to choose. A new `clara setup` command asks the first-run question and records the choice; `install.sh` runs it.
- **BREAKING Config keys renamed** to follow the slots: `SUMMARY_MODEL` becomes the cloud slot's model and `LOCAL_SUMMARY_MODEL` the local slot's. The old names are reported as unknown keys with the new name in the message.
- **A cloud slot on this Mac is treated as local.** An OpenAI-compatible endpoint on `localhost`, `127.0.0.1` or `::1` in the cloud slot does not leave the Mac, so it needs no consent.
- **The consent question names the destination.** "Send it to Claude anyway?" becomes a question naming the configured cloud provider and, for an OpenAI-compatible endpoint, its host. The flow is unchanged: `--allow-cloud`, the terminal question, exit 3 without a terminal.
- **The summary says who wrote it.** The attribution line at the top of `<call>.summary.md` names the provider and the model, and the host for an OpenAI-compatible endpoint. The warning on local summaries stays.
- **`clara doctor` checks the configured providers:** the CLI login as today, a key being present for the API providers, the endpoint answering for an OpenAI-compatible one, the model being downloaded for MLX. It fails only for the slot `SUMMARY` uses and mentions the other.
- **Menu labels** name the configured providers in place of the fixed "(Claude)" and "(on this Mac)".

### What leaves the Mac

Today a cloud summary sends the fixed summary prompt and the transcript without its front matter to Anthropic, through the `claude` CLI. This change adds two destinations, each only when the user has configured it as the cloud provider:

- the Anthropic API, directly over HTTPS;
- the base URL of an OpenAI-compatible endpoint, which can be any server the user names.

What is sent is the same in every case: the prompt and the transcript body. No audio, no voice embeddings, no file names beyond what the transcript text contains. The API key goes only to its own provider.

A cloud slot pointed at an OpenAI-compatible endpoint on this Mac's own address is not counted as leaving the Mac, and is not checked for consent. Clara cannot tell whether such a local server forwards requests elsewhere; that is the user's own setup.

Consent is given by choosing a cloud provider and `cloud` as the mode in `clara setup`, which shows what is sent and where and asks before saving, or per call with `--cloud`. It is refused per call with `--private` or `--no-summary`, or for good by leaving the mode `off` or `local`. A call recorded as `local`, `off` or unknown is never sent without `--allow-cloud` or a `y` at the terminal, exactly as today. With no choice made, nothing is sent.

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
- **Dependencies:** one new, the official `anthropic` Python SDK, pinned in `requirements.txt` and installed into the venv. Anthropic's guidance for Python projects is to call the API through its SDK, which handles retries, overload responses and model refusals. The OpenAI-compatible client uses `urllib`; the Keychain is read through the system `security` tool.

## Decisions

Agreed with the owner on 2026-11-26:

- **First run:** a `clara setup` command asks and writes the choice into `config.toml`; `install.sh` runs it, and the user can run it again. A Homebrew formula cannot ask questions, and phase 3 needs `clara setup` to build the venv anyway.
- **Key names:** `CLARA_ANTHROPIC_API_KEY` and `CLARA_OPENAI_API_KEY`, so a key exported for another tool is never picked up by accident. Keychain items under the service `clara`.
- **Cloud slot on this Mac:** an OpenAI-compatible endpoint on a loopback address in the cloud slot counts as local and needs no consent. (The proposal had suggested always asking; the owner chose otherwise.)

Defaults taken without a separate question:

- The local slot sends no key unless one is set under its own name (`CLARA_LOCAL_OPENAI_API_KEY`).
- Long transcripts are sent whole; a model whose context is too small is reported as an error, never cut short.
- The summary prompt's language stays out of scope, tracked in the release initiative.
