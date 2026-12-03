#!/usr/bin/env python3
"""Who writes a call's summary: the four providers, where their keys come from, and `--check`.

A summary mode picks a slot (cloud or local); the slot's provider is a setting in config.toml
(clara_config.py). Every provider is sent the same thing: the summary prompt followed by the
transcript without its front matter. Nothing else from the call.

Standard library at import time, so `clara doctor` and `clara setup` start fast: `anthropic`
and `mlx_lm` are imported inside the functions that need them.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path

import clara_config
from clara_config import is_loopback, url_host

ANTHROPIC_URL = "https://api.anthropic.com"
ANTHROPIC_MAX_TOKENS = 16000
# Models that take a server-side refusal fallback: a declined request is retried by another
# Anthropic model inside the same call, so the transcript still goes only to Anthropic.
FALLBACK_MODELS = {"claude-opus-5-5", "claude-opus-5", "claude-sonnet-5-5", "claude-fable-5-1", "claude-fable-5-2"}
FALLBACK_BETA = "server-side-fallback-2026-07-01"
TIMEOUT = 900       # seconds; a long call on a slow local model takes minutes
CHECK_TIMEOUT = 5   # doctor's "does the local server answer?"

# (slot, provider) → (environment variable, Keychain account under the service "clara").
KEYS = {
    ("cloud", "anthropic"): ("CLARA_ANTHROPIC_API_KEY", "anthropic"),
    ("cloud", "openai-compatible"): ("CLARA_OPENAI_API_KEY", "openai-compatible"),
    ("local", "openai-compatible"): ("CLARA_LOCAL_OPENAI_API_KEY", "openai-compatible-local"),
}
KEYCHAIN_SERVICE = "clara"


class ProviderError(Exception):
    """A summary that could not be written. The message names the provider and why."""


@dataclass
class Reply:
    text: str
    by: str  # for the attribution line: "Written by <by> from [the transcript](…)."


# --- Keys --------------------------------------------------------------------------------------

def keychain_read(account: str) -> str | None:
    """The secret stored for `account`, or None. `security -w` prints only the secret, on stdout."""
    try:
        r = subprocess.run(["security", "find-generic-password", "-s", KEYCHAIN_SERVICE, "-a", account, "-w"],
                           capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r.stdout.strip() or None if r.returncode == 0 else None


def keychain_has(account: str) -> bool:
    """True if the Keychain holds an item for `account`. Without -w, the secret is never read."""
    try:
        r = subprocess.run(["security", "find-generic-password", "-s", KEYCHAIN_SERVICE, "-a", account],
                           capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return r.returncode == 0


def find_key(slot: str, provider: str) -> str | None:
    """The slot's key: its environment variable, else the Keychain, else None."""
    variable, account = KEYS[(slot, provider)]
    return os.environ.get(variable) or keychain_read(account)


def key_source(slot: str, provider: str) -> str | None:
    """Where the slot's key would come from ("CLARA_…" or "the Keychain"), without reading it."""
    variable, account = KEYS[(slot, provider)]
    if os.environ.get(variable):
        return variable
    return "the Keychain" if keychain_has(account) else None


def missing_key(slot: str, provider: str) -> str:
    variable, _ = KEYS[(slot, provider)]
    return f"set {variable}, or run clara setup to store it in the Keychain"


# --- Providers -----------------------------------------------------------------------------------

def ask(slot: str, values: dict, prompt: str) -> Reply:
    """The summary from the provider that `values` configures for `slot` ("cloud" or "local")."""
    provider = values[f"SUMMARY_{slot.upper()}_PROVIDER"]
    model = values[f"SUMMARY_{slot.upper()}_MODEL"]
    if provider == "claude-cli":
        return ask_claude_cli(model, prompt, values["SUMMARY_CLAUDE_CONFIG_DIR"], Path(values["CALLS_DIR"]))
    if provider == "anthropic":
        key = find_key(slot, provider)
        if not key:
            raise ProviderError(f"no key for the Anthropic API: {missing_key(slot, provider)}")
        return ask_anthropic(model, prompt, key)
    if provider == "openai-compatible":
        return ask_openai(values[f"SUMMARY_{slot.upper()}_BASE_URL"], model, prompt, find_key(slot, provider))
    if provider == "mlx":
        return ask_mlx(model, prompt)
    raise ProviderError(f"unknown summary provider {provider!r}")


def claude_path() -> str:
    return shutil.which("claude") or str(Path.home() / ".local" / "bin" / "claude")


def ask_claude_cli(model: str, prompt: str, config_dir: str, cwd: Path) -> Reply:
    """Claude through the claude CLI: no tools, no settings, hooks or MCP servers, nothing saved."""
    env = os.environ | ({"CLAUDE_CONFIG_DIR": config_dir} if config_dir else {})
    try:
        r = subprocess.run([claude_path(), "-p", "--model", model, "--tools", "", "--setting-sources", "",
                            "--strict-mcp-config", "--no-session-persistence"],
                           input=prompt, capture_output=True, text=True, timeout=TIMEOUT, cwd=cwd, env=env)
    except FileNotFoundError:
        raise ProviderError("the claude CLI is not installed (install Claude Code, or pick another provider "
                            "with clara setup)") from None
    except subprocess.TimeoutExpired:
        raise ProviderError(f"the claude CLI gave no summary in {TIMEOUT // 60} minutes") from None
    if r.returncode or not r.stdout.strip():
        raise ProviderError(f"the claude CLI exited {r.returncode}: {(r.stderr or r.stdout).strip()[:300]}")
    return Reply(r.stdout.strip(), f"{model} through the claude CLI")


def api_message(exc) -> str:
    """The API's own error message ("prompt is too long: …"), not the SDK's whole formatted string."""
    body = getattr(exc, "body", None)
    error = body.get("error") if isinstance(body, dict) else None
    return error.get("message") or exc.message if isinstance(error, dict) else exc.message


def ask_anthropic(model: str, prompt: str, key: str, http_client=None) -> Reply:
    """One streamed request to api.anthropic.com with Clara's key, and nothing from the environment.
    `http_client` is for tests (a stub transport)."""
    # The SDK reads ANTHROPIC_API_KEY, ANTHROPIC_AUTH_TOKEN, ANTHROPIC_BASE_URL, ANTHROPIC_CUSTOM_HEADERS
    # and login profiles. The key and URL are passed explicitly, and the rest is removed: this process
    # only writes summaries, so nothing else needs them.
    for name in [n for n in os.environ if n.startswith("ANTHROPIC_")]:
        del os.environ[name]
    import anthropic

    client = anthropic.Anthropic(api_key=key, base_url=ANTHROPIC_URL, timeout=TIMEOUT, max_retries=2,
                                 **({"http_client": http_client} if http_client else {}))
    request = {"model": model, "max_tokens": ANTHROPIC_MAX_TOKENS,
               # high: the next steps are what people act on, and Opus 5.5 defaults to medium.
               "output_config": {"effort": "high"},
               "messages": [{"role": "user", "content": prompt}]}
    if model in FALLBACK_MODELS:
        request |= {"betas": [FALLBACK_BETA], "fallbacks": "default"}
    try:
        with client.beta.messages.stream(**request) as stream:
            message = stream.get_final_message()
    except anthropic.AuthenticationError:
        raise ProviderError("the Anthropic API refused Clara's key (check it, or store a new one with "
                            "clara setup)") from None
    except anthropic.PermissionDeniedError as exc:
        raise ProviderError(f"the Anthropic API refused the request: {api_message(exc)}") from None
    except (anthropic.RateLimitError, anthropic.OverloadedError, anthropic.ServiceUnavailableError,
            anthropic.InternalServerError):
        raise ProviderError("the Anthropic API is busy, try again later") from None
    except anthropic.BadRequestError as exc:
        if re.search(r"too long|context (window|length)|maximum.*tokens", api_message(exc), re.I):
            raise ProviderError(f"the transcript is too long for {model} (Anthropic API)") from None
        raise ProviderError(f"the Anthropic API rejected the request: {api_message(exc)}") from None
    except anthropic.NotFoundError:
        raise ProviderError(f"the Anthropic API doesn't know the model {model}") from None
    except anthropic.APIConnectionError:  # includes timeouts
        raise ProviderError("couldn't reach api.anthropic.com") from None
    except anthropic.APIStatusError as exc:
        raise ProviderError(f"the Anthropic API answered {exc.status_code}: {api_message(exc)}") from None
    # Nothing cut short or declined is ever written.
    if message.stop_reason == "refusal":
        raise ProviderError("Claude (the Anthropic API) declined to summarise this call")
    if message.stop_reason == "max_tokens":
        raise ProviderError(f"the summary from the Anthropic API was cut off at {ANTHROPIC_MAX_TOKENS} tokens")
    text = "".join(block.text for block in message.content if block.type == "text").strip()
    if not text:
        raise ProviderError("the Anthropic API returned no text")
    return Reply(text, f"{message.model} through the Anthropic API")


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """A redirect would carry the Authorization header, and the transcript, to another host."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def opener(url: str) -> urllib.request.OpenerDirector:
    """No redirects; and for a loopback URL no proxy either, so a private transcript stays on the Mac."""
    handlers = [_NoRedirect()]
    if is_loopback(url):
        handlers.append(urllib.request.ProxyHandler({}))
    return urllib.request.build_opener(*handlers)


def ask_openai(base_url: str, model: str, prompt: str, key: str | None) -> Reply:
    """One chat completion from an OpenAI-compatible server. The key goes only to that server."""
    url = base_url.rstrip("/") + "/chat/completions"
    body = json.dumps({"model": model, "messages": [{"role": "user", "content": prompt}]}).encode()
    headers = {"Content-Type": "application/json"} | ({"Authorization": f"Bearer {key}"} if key else {})
    request = urllib.request.Request(url, data=body, headers=headers, method="POST")
    try:
        with opener(url).open(request, timeout=TIMEOUT) as response:
            data = json.load(response)
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode(errors="replace").strip()[:300]
        raise ProviderError(f"the server at {base_url} answered {exc.code}" + (f": {detail}" if detail else "")) from None
    except urllib.error.URLError as exc:
        raise ProviderError(f"couldn't reach the server at {base_url} ({exc.reason})") from None
    except TimeoutError:
        raise ProviderError(f"the server at {base_url} gave no summary in {TIMEOUT // 60} minutes") from None
    except ValueError:
        raise ProviderError(f"the server at {base_url} did not answer with JSON") from None
    try:
        text = data["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError):
        raise ProviderError(f"the server at {base_url} answered without a chat completion") from None
    if not isinstance(text, str) or not text.strip():
        raise ProviderError(f"the server at {base_url} returned no text")
    return Reply(text.strip(), f"{model} at {url_host(base_url)}")


def ask_mlx(model: str, prompt: str) -> Reply:
    """The local model, loaded with MLX in this process. Nothing goes over the network."""
    from mlx_lm import generate, load
    from mlx_lm.sample_utils import make_sampler

    loaded, tok = load(model)
    chat = tok.apply_chat_template([{"role": "user", "content": prompt}], add_generation_prompt=True)
    text = generate(loaded, tok, chat, max_tokens=3000, sampler=make_sampler(temp=0.7, top_p=0.8)).strip()
    return Reply(text, f"the local model {model.rstrip('/').split('/')[-1]} with MLX on this Mac")


# --- clara doctor --------------------------------------------------------------------------------
# Checks send nothing off the Mac: only a loopback server is contacted, and a Keychain key's
# presence is checked without reading it.

def mlx_downloaded(model: str) -> bool:
    hub = Path(os.environ.get("HF_HOME") or Path.home() / ".cache" / "huggingface") / "hub"
    return Path(model).is_dir() or (hub / f"models--{model.replace('/', '--')}" / "snapshots").is_dir()


def server_answers(base_url: str) -> str | None:
    """None if the loopback server at `base_url` answers at all (any HTTP status), else why not."""
    try:
        with opener(base_url).open(base_url.rstrip("/") + "/models", timeout=CHECK_TIMEOUT):
            return None
    except urllib.error.HTTPError:
        return None
    except urllib.error.URLError as exc:
        return str(exc.reason)
    except (TimeoutError, OSError) as exc:
        return str(exc) or type(exc).__name__


def claude_account(config_dir: str) -> tuple[bool, str] | None:
    """(logged in, email) for the account Clara uses, or None if the claude CLI isn't installed."""
    claude = claude_path()
    if not os.access(claude, os.X_OK):
        return None
    # The same environment as the summary itself (ask_claude_cli). Setting CLAUDE_CONFIG_DIR to
    # ~/.claude when none is configured is not the same: claude then reports a different login.
    env = os.environ | ({"CLAUDE_CONFIG_DIR": config_dir} if config_dir else {})
    try:  # exits 1 when logged out
        out = subprocess.run([claude, "auth", "status"], capture_output=True, text=True, timeout=30, env=env).stdout
    except (OSError, subprocess.TimeoutExpired):
        return False, ""
    logged = re.search(r'"loggedIn":\s*(true|false)', out)
    email = re.search(r'"email":\s*"([^"]*)"', out)
    return bool(logged and logged.group(1) == "true"), email.group(1) if email else ""


def check_slot(slot: str, values: dict) -> list[tuple[str, str]]:
    """(mark, text) lines for one slot: ✓ ready, ✗ not ready (or · when SUMMARY doesn't use it)."""
    used = values["SUMMARY"] == slot
    bad = "✗" if used else "·"
    need = "" if used else f" (only needed for {'--cloud' if slot == 'cloud' else '--private'})"
    name = f"{slot} summaries"
    provider = values[f"SUMMARY_{slot.upper()}_PROVIDER"]
    model = values[f"SUMMARY_{slot.upper()}_MODEL"]
    if provider == "claude-cli":
        account = claude_account(values["SUMMARY_CLAUDE_CONFIG_DIR"])
        if account is None:
            return [(bad, f"{name}: claude CLI not found — install Claude Code, or choose another provider "
                          f"with clara setup{need}")]
        if not account[0]:
            return [(bad, f"{name}: claude is not logged in — set SUMMARY_CLAUDE_CONFIG_DIR in config.toml "
                          f'(e.g. "~/.claude-work"), or log in: claude auth login{need}')]
        return [("✓", f"{name}: {model} through the claude CLI, account {account[1] or '(no email)'}")]
    if provider == "anthropic":
        source = key_source(slot, provider)
        if not source:
            return [(bad, f"{name}: no key for the Anthropic API — {missing_key(slot, provider)}{need}")]
        return [("✓", f"{name}: {model} through the Anthropic API, key from {source}")]
    if provider == "openai-compatible":
        url = values[f"SUMMARY_{slot.upper()}_BASE_URL"]
        source = key_source(slot, provider)
        key_line = f"key from {source}" if source else "no key"
        if not is_loopback(url):  # never contacted from here: only the URL and the key are checked
            return [("✓", f"{name}: {model} at {url_host(url)} ({url}), {key_line}; not contacted by doctor")]
        why = server_answers(url)
        if why:
            return [(bad, f"{name}: nothing answers at {url} ({why}) — start the server{need}")]
        return [("✓", f"{name}: {model} at {url}, {key_line}")]
    if mlx_downloaded(model):
        return [("✓", f"{name}: local model {model} with MLX")]
    return [(bad, f"{name}: local model {model} not downloaded — README, \"Summaries\"{need}")]


def check(slots: list[str], values: dict) -> int:
    """Print doctor's lines for `slots`; 1 if the slot SUMMARY uses is not ready."""
    rc = 0
    if not values["SUMMARY_CHOSEN"]:
        print("  · summaries are off until you choose: run clara setup")
    for slot in slots:
        for mark, text in check_slot(slot, values):
            print(f"  {mark} {text}")
            rc |= mark == "✗"
    return rc


def main(argv: list[str]) -> int:
    if len(argv) < 2 or argv[0] != "--check" or not set(argv[1:]) <= {"cloud", "local"}:
        print("usage: clara_providers.py --check cloud|local [cloud|local]", file=sys.stderr)
        return 2
    try:
        values = clara_config.load()
    except clara_config.ConfigError as exc:
        print(f"clara: {exc}", file=sys.stderr)
        return 1
    return check(argv[1:], values)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
