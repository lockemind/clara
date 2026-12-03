# Design

## Context

Builds on `toml-config` (one config definition in `clara_config.py`) and `status-json` (summarize outcomes; the consent requirement's `--json` clause). See proposal.md for why.

Today `summarize()` in `transcribe.py` picks `ask_claude` (a `claude -p` subprocess) or `ask_local` (mlx-lm in process) from the mode. `cloud_consent()` and `CONSENT_REASONS` hard-code "Claude". `clara doctor` checks the `claude` login in bash, and `clara-menu.sh` hard-codes the labels "Cloud summary (Claude)" and "Private summary (on this Mac)".

## Goals / Non-Goals

**Goals:**
- Where the transcript goes is decided in one place and is checked before anything is sent.
- No credential ever sits in `config.toml`, in a process's arguments, or in a log.
- The bash CLI and the menu get every provider-derived value (labels, "chosen yet?") from the config module, as they do for other settings.

**Non-Goals:**
- Streaming summary text to the user, chunking long transcripts, or retrying with a different model on failure.
- Providers for transcription or diarization.
- A GUI for `clara setup`; the native app can call the same questions later.

## Decisions

### 1. Where each piece lives

| File | Holds | Why there |
|---|---|---|
| `clara_config.py` | The new keys and their checks, plus three pure helpers: `destination(values)`, `leaves_mac(values)` and `cloud_label(values)`. `--shell` also prints `SUMMARY_CHOSEN` and `SUMMARY_CLOUD_LABEL`. | The CLI, the menu, setup and the transcriber all need these answers, and the module is stdlib-only and cheap to start. |
| `clara_providers.py` (new) | The four provider calls, the key lookup, and `--check <slot>` for `doctor`. | Stdlib at import time. `anthropic` and `mlx_lm` are imported inside their functions, so `doctor` and setup never pay for them. |
| `clara_setup.py` (new) | The interactive `clara setup`. | Keeps question-and-answer code out of the transcriber. |
| `transcribe.py` | `summarize()` and `cloud_consent()` call into the two modules above. | It keeps the lock, the file writing and the outcomes from `status-json`. |

- *Alternative: everything in `transcribe.py`.* Rejected: `doctor` and setup would import numpy.

### 2. The Anthropic API through the official SDK

Anthropic's guidance for Python is to call the API through the `anthropic` SDK rather than raw HTTP. It handles retries on 429, 5xx and 529 (overloaded), typed errors, streaming, and refusals. That outweighs the proposal's first idea of using `urllib`. The SDK becomes a pinned dependency, installed into the existing venv, which already holds far heavier packages.

The call:
- **Client:** `anthropic.Anthropic(api_key=<Clara's key>, base_url="https://api.anthropic.com", timeout=900, max_retries=2)`.
- **Request:** `client.messages.stream(model=SUMMARY_CLOUD_MODEL, max_tokens=16000, output_config={"effort": "high"}, messages=[{"role": "user", "content": prompt + body}])`, then `.get_final_message()`.
  - Streaming because the input can be about 60k tokens, which risks HTTP timeouts on a non-streaming request.
  - `high` effort because the next-steps list is the part users act on; Opus 5.5 defaults to `medium`.
- **Refusal fallback:** for models that support it (Opus 5.5, Opus 5, Sonnet 5.5, Fable 5.x), the request also sends `fallbacks: "default"` with beta `server-side-fallback-2026-07-01`, so a declined request is retried by another Anthropic model inside the same call. The destination is unchanged: Anthropic.
- **Reading the reply:** check `stop_reason` first. `refusal` (after the fallback) and `max_tokens` fail the summary; nothing truncated is ever written. Otherwise join the `text` blocks. The attribution line uses `response.model`, the model that actually answered.
- **Environment isolation:** the SDK reads `ANTHROPIC_API_KEY`, `ANTHROPIC_AUTH_TOKEN`, `ANTHROPIC_BASE_URL` and login profiles from the environment. The provider passes the key and `base_url` explicitly, and removes every `ANTHROPIC_*` variable from its process environment before building the client. A unit test pins the destination and the key with a stubbed transport.

Errors map to one message each (spec: A failed provider call writes nothing):
- authentication → "the Anthropic API refused Clara's key";
- rate limit or overloaded after retries → "the Anthropic API is busy, try again later";
- a bad request about length → "the transcript is too long for <model>";
- connection or timeout → "couldn't reach api.anthropic.com".

### 3. OpenAI-compatible endpoints over `urllib`

This is not a Claude API, so the SDK rule does not apply, and the standard library avoids a second SDK.
- **Request:** `POST <base>/chat/completions` with `{"model": …, "messages": [{"role": "user", "content": …}]}` and a 900 s timeout. `Authorization: Bearer` is added only when the slot has a key.
- **Reading the reply:** `choices[0].message.content`.
- **Errors:** an `HTTPError` reports its status and the first 300 characters of the body. A `URLError` names the address.

### 4. Loopback is decided by parsing, not by name lists

`urllib.parse.urlsplit(url).hostname` must be in `{"localhost", "127.0.0.1", "::1"}`. The scheme must be `http` or `https`. Nothing resolves the name over DNS, so `localhost.example.com` is remote. The same function serves the local-slot check, `leaves_mac()` and `doctor`'s "contact only loopback" rule.

### 5. Keys: environment, then Keychain, never arguments

- **Lookup:** the environment variable from the spec, else `security find-generic-password -s clara -a <account> -w`, which prints only the secret, read from stdout.
- **Storing:** `clara setup` runs `security add-generic-password -U -s clara -a <account> -w` with `-w` last and no value, so `security` prompts without echo. The key never enters Clara's process, its arguments or the shell history.
- **Presence check:** `doctor` checks presence with `find-generic-password` without `-w`, so the secret is never read.

Items created by `security` can be read back by `security` without a dialog. Menu-started runs have no shell environment, so the Keychain is the path that works there.

### 6. "Chosen yet" is the absence of `SUMMARY`

`load()` records whether `config.toml` set `SUMMARY` (`SUMMARY_CHOSEN`). The default stays `off`. The starter template writes `# SUMMARY = "off"` commented out, so a fresh install has not chosen. `clara start` and `clara import` print the hint when it is false. Writing `SUMMARY = "off"` by hand counts as a choice and silences the hint.

### 7. `clara setup` edits lines, not the whole file

TOML has no writer in the standard library, and rewriting the file would drop the user's comments. Setup:
1. Replaces the first top-level `KEY = …` line, or a commented `# KEY = …` line, for each key it sets, and appends the key when neither exists.
2. Re-parses the result with `clara_config`'s checks.
3. Writes it atomically (temp file, then rename), only after the user confirms.

If `config.toml` is missing, it starts from the template. If only an old bash `config` exists, it stops with the `toml-config` message.

The questions, in order:
1. The mode.
2. For each slot the mode needs: the provider, then the model (with the default offered), then the base URL for `openai-compatible`.
3. A missing key, which it offers to store.
4. For a cloud slot that leaves the Mac: the consent summary and `[y/N]`.

### 8. The menu and doctor read derived values

`clara-menu.sh` already evaluates `clara_config.py --shell`. It uses `SUMMARY_CLOUD_LABEL` for both cloud items, so it holds no rules of its own.

`doctor` replaces its bash `claude` block with `"$PY" clara_providers.py --check cloud` and `--check local`. These print the ✓ / ✗ / · lines and exit 1 only for the slot `SUMMARY` uses. The `claude` login check moves into Python unchanged.

## Risks / Trade-offs

- [A loopback endpoint in the cloud slot forwards to a cloud API (a local proxy), and a private call goes there without consent] → the owner's decision. README and the setup text say plainly that Clara trusts loopback addresses, and the local slot has the same trust.
- [An SDK update changes how it reads the environment and starts honouring another variable] → the explicit `api_key` and `base_url`, the removed `ANTHROPIC_*` variables, a pinned SDK version, and the destination test that would catch a change on upgrade.
- [The fallback beta or `output_config` shape changes] → both sit in one function; the request shape is pinned by a unit test with a stubbed transport; checked against the live docs at implementation time.
- [`security` prompts appear in odd places, e.g. the first read from a menu-started background run] → `doctor` and setup exercise the same read path. Manual check in tasks.
- [Rolling back leaves `config.toml` with keys the older code calls unknown] → the Migration Plan lists the keys to revert.
- [Owner's existing calls recorded `cloud` now go to whatever the cloud slot is] → the default cloud provider is `claude-cli`, today's behaviour. Changing it is a deliberate act in setup.

## Migration Plan

Install after `toml-config` and `status-json`. Steps for the owner's Mac, outside a call:

1. In `config.toml`, rename `SUMMARY_MODEL` to `SUMMARY_CLOUD_MODEL` and `LOCAL_SUMMARY_MODEL` to `SUMMARY_LOCAL_MODEL`, and keep the explicit `SUMMARY` line. Or run `clara setup` after copying.
2. Install the pinned `anthropic` into `~/.local/share/clara/venv`.
3. Copy `clara`, `clara-menu.sh`, `transcribe.py`, `clara_config.py`, `clara_providers.py` and `clara_setup.py` into `~/.local/share/clara/`.

Effect on data:
- **Transcripts in `~/Calls`:** untouched. Their front matter (`summary: <mode>`) still drives consent. Existing summaries keep their old attribution line until rewritten with `--overwrite`.
- **Pending sessions in `~/Calls/.raw`:** keep the mode in their `summary` file and are summarised by that slot's provider when processed. With the default `claude-cli`, that matches today's behaviour.
- **Rollback:** copy the previous files back, rename the two keys back, and remove the new provider keys from `config.toml` (the older code rejects unknown keys). Keychain items can stay; nothing reads them. Transcripts and sessions need nothing.

Spec follow-ups at archive time (see tasks group 1): two `toml-config` requirements that are not yet in `openspec/specs/` mention the old key name and the starter template. They are amended once `toml-config` is archived.

## Open Questions

- The exact pinned version of `anthropic` (the newest 1.x at implementation time).

## Findings & wrong turns

- The proposal planned stdlib HTTP for every provider, to avoid new dependencies. Anthropic's own guidance for Python projects is the official SDK, which already covers the retries, overload handling and refusal fallback that a `urllib` client would reimplement. Changed before apply; recorded in the proposal's Impact.
- The proposal said Clara would "say once" how to choose summaries. "Once" needs remembered state somewhere; a hint on every `start` and `import` while `SUMMARY` is unset needs none and disappears as soon as a choice is made.
- The proposal suggested that a cloud slot on a loopback address should still need consent. The owner chose to treat it as local.
- With `SUMMARY` defaulting to `off`, today's rule "`clara summarize` uses cloud when `SUMMARY` is off" would quietly send a user who never chose anything to the cloud slot. It now asks for `--private` or `--cloud` instead (spec: Summarising on demand). The menu always passes a flag, so it is unaffected.

Found during apply (2026-11-30):

- **SDK version: `anthropic==1.17.0`**, the newest 1.x. 2.x (up to 2.14.0) also exists; the task asked for 1.x, and 1.17.0 sends API version `2023-06-01`, so the request shape here is unaffected by the `2026-10-21` API-version changes. Moving to 2.x is a separate upgrade. 1.x is built on `httpx2` (already in the venv as a dependency of another package), so the test transport is `httpx2.MockTransport`.
- **`messages.stream`, `output_config`, `fallbacks`:** as in §2. `fallbacks` and `betas` exist only on `client.beta.messages.stream`, so the provider always uses the beta namespace and sends `betas`/`fallbacks` only for the models that support them. `fallbacks` accepts `"default"`; `server-side-fallback-2026-07-01` is in the SDK's beta list. The models that take `fallbacks` are `claude-opus-5-5`, `claude-opus-5`, `claude-sonnet-5-5`, `claude-fable-5-1` and `claude-fable-5-2`; the design's "Fable 5.x" is narrowed to those two, as Anthropic's guidance does not list `claude-fable-5`.
- **What the SDK reads from the environment:** an explicit `api_key` stops it reading `ANTHROPIC_API_KEY`, `ANTHROPIC_AUTH_TOKEN` and the `ant` login profiles, and an explicit `base_url` beats `ANTHROPIC_BASE_URL`. It still reads `ANTHROPIC_CUSTOM_HEADERS` (extra request headers) and `ANTHROPIC_LOG` whatever is passed, so removing every `ANTHROPIC_*` variable, as §2 says, is needed and not just belt and braces.
- **Errors:** the SDK has `OverloadedError` (529) and `ServiceUnavailableError` (503) besides `RateLimitError`; all three map to "busy". A transcript too long for the model is a `BadRequestError` whose message mentions the length ("prompt is too long"); other 400s are reported with the API's own message.
- **`urllib` and proxies:** `urllib` sends requests through `HTTP_PROXY`/`HTTPS_PROXY` and the macOS proxy settings. For a loopback base URL that would hand a private transcript to a proxy, so loopback requests are made with an opener that has no proxy. Redirects are not followed either: a redirect would carry the `Authorization` header to another host.
- **Setup asks for consent before offering to store a key** (§7 lists the key question first). Refusing consent must leave nothing changed, and a key stored before the refusal would contradict "Nothing was changed."
- **The start/import hint** is printed when the summary mode comes from the unchosen default, not when `--cloud`, `--private` or `--no-summary` chose it for that call.
- **`clara summarize` without a mode** is refused in `transcribe.py` (mode `off` reaches it from `SUMMARY`), not in bash, so `--json` reports it as an `error` outcome and the unit tests cover it.
- **The `claude` login check had a bug, fixed in the move.** The bash check ran `claude auth status` with `CLAUDE_CONFIG_DIR` set to `~/.claude` when `SUMMARY_CLAUDE_CONFIG_DIR` was empty. `claude` treats an explicitly set config folder as a different login, so `doctor` reported "not logged in" while summaries, which leave the variable alone, worked. The check now uses the same environment as the summary.
- **`security` stores an empty key.** Found in the manual check: pressing Enter at `security add-generic-password -w`'s prompt saves an empty item. Clara reads it as no key, so summaries fail, while `doctor` (which may only check that the item exists) shows ✓, and setup said "Using the API key from the Keychain" and never offered again. Setup now reads the item back after storing and deletes it if empty, and treats an existing empty item as missing and offers to replace it. `doctor` still can't tell an empty item from a real one without reading the secret; setup is where it gets caught.
- **Found in verification:** the `claude-cli` destination read "Claude (through the claude CLI)", but the spec names the company that receives the transcript, so it is now "Anthropic (Claude, through the claude CLI)". The start/import reminder rule (no reminder when a flag chose) was written into the spec, with a CLI test. Three requirements that this change didn't otherwise touch still said "Cloud summary (Claude)…" or "claude exits with an error"; they got MODIFIED blocks with provider-neutral wording.
- **`--check` takes several slots** (`--check cloud local`), so `doctor` starts Python once and the "not chosen yet" line is printed once.
