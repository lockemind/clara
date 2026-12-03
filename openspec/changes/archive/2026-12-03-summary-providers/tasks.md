# Tasks

## 1. Preconditions

- [x] 1.1 Confirm `toml-config` and `status-json` are archived (`openspec list` shows neither; `openspec/specs/configuration/spec.md` has "A leading ~ in paths is the home folder" and `openspec/specs/recording/spec.md` has "Status as JSON"); stop and report if not.
- [x] 1.2 Add to this change's `configuration` delta a MODIFIED "A leading ~ in paths is the home folder" naming `SUMMARY_LOCAL_MODEL` instead of `LOCAL_SUMMARY_MODEL`, and to its `installation` delta a MODIFIED "Starter config is written once" saying the template lists `SUMMARY` commented out; verify with `openspec validate summary-providers --type change --strict`.
- [x] 1.3 Pin the newest `anthropic` 1.x in `requirements.txt` and install it into a scratch copy of the venv (not `~/.local/share/clara/venv` yet); check the SDK's docs for `messages.stream`, `output_config`, `fallbacks` and the environment variables it reads, and record the version and anything that differs from design.md in Findings.

## 2. Config keys and derived values

- [x] 2.1 In `clara_config.py`, replace `SUMMARY_MODEL`/`LOCAL_SUMMARY_MODEL` with the eight summary keys and defaults from the configuration spec, default `SUMMARY` to `off`, and record `SUMMARY_CHOSEN`; verify with `ConfigFileTest` cases for the defaults and the "No summary keys set" scenario.
- [x] 2.2 Add the checks: provider lists per slot, base URL required and `http`/`https` for `openai-compatible`, loopback-only local base URL (parsed hostname, no DNS), renamed keys, and `*_API_KEY`/`*_TOKEN` keys (message never echoes the value); verify with one `ConfigErrorTest` per scenario, asserting the exact messages, plus `localhost.example.com` and `[::1]` cases.
- [x] 2.3 Add `destination()`, `leaves_mac()` and `cloud_label()`, and print `SUMMARY_CHOSEN` and `SUMMARY_CLOUD_LABEL` from `--shell`; verify with unit tests for each provider and the loopback cloud slot.
- [x] 2.4 Change `--template` to write `SUMMARY` commented out and the new keys with their comments; verify with `TemplateTest` that the template parses to the defaults with `SUMMARY_CHOSEN` false.
- [x] 2.5 Update ARCHITECTURE §6 (key table, derived values, the loopback rule, where keys come from); verify every key in `KEYS` is in the table with the same default.

## 3. Providers

- [x] 3.1 Add `clara_providers.py` with the key lookup (environment, then `security find-generic-password -s clara -a <account> -w`); verify with tests that stub `subprocess.run`: env wins, Keychain used when env is unset, neither → error naming the variable and `clara setup`, and the key never appears in an argument list.
- [x] 3.2 Move the `claude -p` call into the `claude-cli` provider unchanged except for `SUMMARY_CLOUD_MODEL`; verify the existing `test_claude_runs_with_the_configured_account` passes against the new location, with `~/.claude-work` expanded.
- [x] 3.3 Add the `anthropic` provider as in design §2 (explicit key and base URL, `ANTHROPIC_*` removed from the environment, streaming, `high` effort, fallbacks for supported models, `stop_reason` checked, `response.model` returned); verify with tests on a stubbed HTTP transport: the request goes to `api.anthropic.com` with Clara's key while `ANTHROPIC_BASE_URL` and `ANTHROPIC_API_KEY` are set to other values, the body holds the prompt and transcript body only, `refusal` and `max_tokens` raise, and each error class maps to its message.
- [x] 3.4 Add the `openai-compatible` provider over `urllib`; verify with tests against a local `http.server` on 127.0.0.1: the request body, `Authorization` present only with a key, a 500 reported with status and body excerpt, a closed port reported with the address.
- [x] 3.5 Move `ask_local` into the `mlx` provider; verify with a test that stubs `mlx_lm` and asserts no socket is opened (patch `socket.socket.connect` to fail).
- [x] 3.6 Add `--check cloud|local` printing ✓ / ✗ / · lines per design §8, contacting only loopback endpoints and never reading a Keychain secret; verify with unit tests per provider, including one that fails any connection to a non-loopback host.

## 4. Transcriber

- [x] 4.1 Make `summarize()` call the slot's provider and write the attribution line from what it returns; verify with `SummarizeTest` cases for the four attribution lines in the summary spec and the local warning for both local providers.
- [x] 4.2 Make `cloud_consent()` skip the check when `leaves_mac()` is false and name `destination()` in the question; verify with tests for every scenario of "Consent before a cloud summary of a non-cloud call" (terminal Enter → nothing sent, no terminal → exit 3 with the exact two lines, `--json` → consent outcome, `--allow-cloud` → sent, loopback cloud slot → sent without a question), each asserting whether the stubbed provider was called.
- [x] 4.3 Make `clara summarize` without `--cloud`/`--private` exit 1 with "Choose a summary: add --private (on this Mac) or --cloud." when `SUMMARY` is `off` or unset; verify with `SummarizeCallTest` and the updated "Call recorded with --no-summary" scenario.
- [x] 4.4 Make a provider failure write no summary and keep the transcript (automatic: logged and notified; on demand: `error` outcome); verify with tests for a missing key and an unreachable local server.
- [x] 4.5 Update ARCHITECTURE §5.9 (providers, what is sent, consent, attribution) and HOW-IT-WORKS (the summary step); verify by reading them against the summary and summary-providers specs.

## 5. CLI, menu and setup

- [x] 5.1 In `clara`, print the "Summaries are off until you choose: run clara setup." hint from `start` and `import` when `SUMMARY_CHOSEN` is false; verify with `bash -n clara` and an e2e run with a temp config without `SUMMARY`.
- [x] 5.2 Replace `doctor`'s bash `claude` block with `clara_providers.py --check`; verify with `bash -n clara` and e2e runs for an `anthropic` cloud slot without a key (✗, exit 1) and an unchosen `SUMMARY` (· line).
- [x] 5.3 In `clara-menu.sh`, label both cloud items with `SUMMARY_CLOUD_LABEL`; verify with `bash -n clara-menu.sh` and by running it with temp configs for `claude-cli`, `anthropic` and an `openai-compatible` host.
- [x] 5.4 Add `clara_setup.py` and `clara setup` per design §7 (line edits, re-parse, atomic write, consent for a cloud slot that leaves the Mac, Keychain offer through `security … -w`); verify with tests that drive it with a fake terminal: MLX choice sets two keys and leaves other lines and comments byte-identical, consent `y` saves, Enter prints "Nothing was changed." and exits 1 with the file unchanged, no terminal exits 1, old bash `config` alone stops with the toml-config message.
- [x] 5.5 In `install.sh`, copy `clara_providers.py` and `clara_setup.py`, and run `clara setup` when stdin is a terminal and `SUMMARY_CHOSEN` is false, ignoring its exit status; verify with `bash -n install.sh` and by reading the branch logic.
- [x] 5.6 Update README: requirements, Summaries (the four providers, keys in the Keychain or `CLARA_*` variables, the loopback trust rule), Config, `clara setup`, and a plain "What leaves your Mac" section; update CLAUDE.md (copy command, cloud-summary cautions); verify with `grep -rn "SUMMARY_MODEL\|LOCAL_SUMMARY_MODEL\|Cloud summary (Claude)" README.md ARCHITECTURE.md HOW-IT-WORKS.md CLAUDE.md clara clara-menu.sh` finding nothing stale.

## 6. Integration

- [x] 6.1 Run the unit tests with `~/.local/share/clara/venv/bin/python -m unittest discover tests` (after installing the pinned `anthropic` into that venv, outside a call); all pass.
- [x] 6.2 Run `bash -n` on `clara`, `clara-menu.sh` and `install.sh`; no output.
- [x] 6.3 Run `openspec validate --all --strict`; valid.
- [x] 6.4 Outside a call, rename the two keys in `~/.config/clara/config.toml` (or run `clara setup`), then copy `clara clara-menu.sh transcribe.py clara_config.py clara_providers.py clara_setup.py` to `~/.local/share/clara/`.
- [x] 6.5 End-to-end with a temp `XDG_CONFIG_HOME` whose `clara/config.toml` sets a temp `CALLS_DIR` and `SUMMARY = "off"`:
  - `clara start --no-summary test`, play a 10 s 1 kHz tone, `clara stop` → a transcript appears and no summary is written;
  - `clara summarize <call>` → "Choose a summary…", exit 1;
  - with a local `python -m http.server`-based stub answering `/chat/completions` on 127.0.0.1 as the local slot, `clara summarize <call> --private` → a summary "Written by <model> at 127.0.0.1…" with the local warning;
  - `clara doctor` → the summary lines match the temp config;
  - switch the system output back to the headset.
- [x] 6.6 Manual checks:
  - `clara setup` in a terminal, pick cloud with the Anthropic API, answer Enter at the consent question → "Nothing was changed.", `config.toml` unchanged.
  - Run it again, accept storing a key → `security find-generic-password -s clara -a anthropic` finds the item; `config.toml` has no key.
  - Menu → Start shows "Cloud summary (Claude API)…"; Summarize a call ▸ Cloud on a transcript recorded `--private` → the consent dialog names "Claude (the Anthropic API)"; Cancel → no summary file.
  - Summarize a call ▸ Cloud on a call recorded cloud, from the menu → a notification says the summary was written, with no Keychain dialog (the background run reads the key).

## Workflow follow-up

- Verify the change, then archive it after `toml-config` and `status-json`.
- Add a row for this change to `docs/initiatives/README.md` linking to its design.md when archiving.
- After archiving, reword the Purpose of `openspec/specs/summary/spec.md` ("through Claude in the cloud"): a delta can't change a Purpose, and summaries now go to the cloud provider the user chose or stay on the Mac.
