#!/usr/bin/env python3
"""`clara setup`: choose the summary after each call, where it goes and who writes it.

Asks in the terminal, then sets only the keys it asked about in config.toml. TOML has no writer in
the standard library and rewriting the file would drop the user's comments, so it edits lines:
an existing `KEY = …` line, else a commented `# KEY = …` line, else a new line at the end. The
result is parsed with clara_config's checks and written atomically. A cloud slot that leaves the
Mac is saved only after the user says yes to sending every cloud call there.
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

import clara_config as cc
import clara_providers as cp

MODES = [("local", "private: written on this Mac, nothing is sent"),
         ("cloud", "the transcript is sent to a provider you choose"),
         ("off", "no summary (clara summarize can still write one later)")]
PROVIDERS = {
    "cloud": [("claude-cli", "Claude, through the claude CLI and your Claude Code login"),
              ("anthropic", "Claude, through the Anthropic API with an API key"),
              ("openai-compatible", "an OpenAI-compatible server, at a base URL you give")],
    "local": [("mlx", "a model run by Clara itself with MLX (downloaded the first time)"),
              ("openai-compatible", "an OpenAI-compatible server on this Mac (e.g. Ollama or LM Studio)")],
}
URL_EXAMPLE = {"cloud": "https://llm.example.com/v1", "local": "http://localhost:11434/v1"}


class Cancelled(Exception):
    """The user refused or stopped: nothing is changed."""


# --- Editing config.toml -------------------------------------------------------------------------

def set_keys(text: str, updates: dict[str, object]) -> str:
    """`text` with each key set: its first top-level line replaced, else its first commented-out
    line, else a line appended. Every other line stays byte for byte."""
    lines = text.split("\n")
    end = next((i for i, line in enumerate(lines) if line.lstrip().startswith("[")), len(lines))
    for key, value in updates.items():
        new = f"{key} = {cc.show(value)}"
        found = None
        for pattern in (rf"\s*{key}\s*=", rf"\s*#\s*{key}\s*="):
            found = next((i for i in range(end) if re.match(pattern, lines[i])), None)
            if found is not None:
                break
        if found is not None:
            lines[found] = new
        else:
            at = end if end < len(lines) else (len(lines) - 1 if lines[-1] == "" else len(lines))
            lines.insert(at, new)
            end += 1
    return "\n".join(lines)


def write_atomically(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    tmp.write_text(text)
    os.replace(tmp, path)


# --- Questions -----------------------------------------------------------------------------------

def ask(prompt: str) -> str:
    try:
        return input(prompt).strip()
    except EOFError:
        raise Cancelled from None


def choose(title: str, options: list[tuple[str, str]], default: str) -> str:
    """One of the option values: by number or by name; Enter takes `default`."""
    print(title)
    width = max(len(value) for value, _ in options)
    for n, (value, text) in enumerate(options, 1):
        print(f"  {n}) {value.ljust(width)}  {text}")
    values = [value for value, _ in options]
    while True:
        answer = ask(f"Choose 1-{len(options)} [Enter = {default}]: ").lower()
        if not answer:
            return default
        if answer.isdigit() and 1 <= int(answer) <= len(options):
            return values[int(answer) - 1]
        if answer in values:
            return answer
        print(f"  Type a number from 1 to {len(options)}, or Enter.")


def yes(prompt: str, default: bool = False) -> bool:
    answer = ask(prompt).lower()
    return answer in ("y", "yes") if answer or not default else True


def model_default(slot: str, provider: str, current: dict) -> str | None:
    """The model offered for Enter: the current one while the provider stays, else the key's default
    for a provider it fits. None: the user must name one (a server's own model name)."""
    key = f"SUMMARY_{slot.upper()}_MODEL"
    if provider == current[f"SUMMARY_{slot.upper()}_PROVIDER"]:
        return current[key]
    if provider in ("claude-cli", "anthropic"):
        old = current["SUMMARY_CLOUD_PROVIDER"]
        return current[key] if old in ("claude-cli", "anthropic") else cc.KEYS[key][1]
    return cc.KEYS[key][1] if provider == "mlx" else None


def ask_model(slot: str, provider: str, current: dict) -> str:
    default = model_default(slot, provider, current)
    while True:
        answer = ask(f"Model [Enter = {default}]: " if default else "Model (the name the server knows it by): ")
        if answer or default:
            return answer or default


def ask_base_url(slot: str, current: dict) -> str:
    default = current[f"SUMMARY_{slot.upper()}_BASE_URL"]
    hint = f"Enter = {default}" if default else f"e.g. {URL_EXAMPLE[slot]}"
    while True:
        url = ask(f"Base URL [{hint}]: ") or default
        if not url:
            continue
        if not cc.url_host(url):
            print("  That is not an http or https URL.")
        elif slot == "local" and not cc.is_loopback(url):
            print(f"  Private summaries stay on this Mac: the host must be localhost, 127.0.0.1 or ::1, "
                  f"not {cc.url_host(url)}.")
        else:
            return url


def ask_slot(slot: str, current: dict) -> dict[str, object]:
    """The keys for one slot: its provider always, its model and base URL when they change."""
    upper = slot.upper()
    title = "Who writes cloud summaries?" if slot == "cloud" else "Who writes private summaries?"
    provider = choose(title, PROVIDERS[slot], current[f"SUMMARY_{upper}_PROVIDER"])
    updates: dict[str, object] = {f"SUMMARY_{upper}_PROVIDER": provider}
    model = ask_model(slot, provider, current)
    if model != current[f"SUMMARY_{upper}_MODEL"]:
        updates[f"SUMMARY_{upper}_MODEL"] = model
    if provider == "openai-compatible":
        url = ask_base_url(slot, current)
        if url != current[f"SUMMARY_{upper}_BASE_URL"]:
            updates[f"SUMMARY_{upper}_BASE_URL"] = url
    return updates


def consent(values: dict) -> bool:
    """Show what a cloud summary sends and where, and ask. Only yes saves."""
    print()
    print("A cloud summary sends, for every call recorded as cloud:")
    print("  - the summary prompt (the same fixed text for every call), and")
    print("  - the call's transcript: its text, never the audio or the voices.")
    print(f"It goes to {cc.destination(values)}.")
    print("Calls recorded with --private or --no-summary are not sent unless you say so for that call.")
    return yes("Send every call recorded as cloud there? [y/N] ")


def offer_key(slot: str, provider: str) -> None:
    """If the provider takes a key and none is set, offer to store one in the Keychain. The key is
    typed into `security` itself, without echo: it never passes through Clara or its arguments."""
    if (slot, provider) not in cp.KEYS:
        return
    variable, account = cp.KEYS[(slot, provider)]
    source = cp.key_source(slot, provider)
    # An empty Keychain item (Enter at security's prompt) counts as missing. Only setup reads the
    # secret to check: doctor must not, so it can only see that the item exists.
    if source == "the Keychain" and not cp.keychain_read(account):
        print(f"\nThe Keychain item for {account} is empty; it will be replaced.")
        source = None
    if source:
        print(f"Using the API key from {source}.")
        return
    print()
    if provider == "anthropic":
        store = yes("The Anthropic API needs an API key. Store one in the Keychain now? [Y/n] ", default=True)
    else:
        store = yes("Does the server need an API key? Store one in the Keychain now? [y/N] ")
    if not store:
        if provider == "anthropic":
            print(f"Until there is a key, cloud summaries fail: set {variable}, or run clara setup again.")
        return
    print("Paste the key when asked (it is not shown), then again to confirm.")
    r = subprocess.run(["security", "add-generic-password", "-U", "-s", cp.KEYCHAIN_SERVICE, "-a", account, "-w"])
    if r.returncode == 0 and cp.keychain_read(account):
        print(f"Stored in the Keychain (service {cp.KEYCHAIN_SERVICE}, account {account}).")
        return
    if r.returncode == 0:  # security accepts an empty key; Clara would read it as no key at all
        subprocess.run(["security", "delete-generic-password", "-s", cp.KEYCHAIN_SERVICE, "-a", account],
                       capture_output=True)
        print("No key was typed, so nothing was stored.", end=" ")
    else:
        print("The key was not stored.", end=" ")
    print(f"Set {variable}, or run clara setup again.")


# --- The command ---------------------------------------------------------------------------------

def setup() -> int:
    folder = cc.config_dir()
    path = folder / "config.toml"
    try:
        current = cc.load(folder)  # also stops when only the old bash config exists
    except cc.ConfigError as exc:
        print(f"clara: {exc}")
        return 1
    text = path.read_text() if path.exists() else cc.template()

    mode = choose("After each call, write a summary:", MODES, current["SUMMARY"])
    updates: dict[str, object] = {"SUMMARY": mode}
    slot = {"cloud": "cloud", "local": "local"}.get(mode)
    if slot:
        print()
        updates |= ask_slot(slot, current)

    new_text = set_keys(text, updates)
    try:
        new = cc.parse(new_text, path)
    except cc.ConfigError as exc:
        print(f"clara: {exc}")
        raise Cancelled from None
    if mode == "cloud":
        if cc.leaves_mac(new):
            if not consent(new):
                raise Cancelled
        else:
            print(f"\n{new['SUMMARY_CLOUD_BASE_URL']} is on this Mac, so cloud summaries are sent there without "
                  "asking. Clara trusts it: if that server passes requests on, they leave the Mac.")
    if slot:
        offer_key(slot, new[f"SUMMARY_{slot.upper()}_PROVIDER"])

    write_atomically(path, new_text)
    print(f"\nSaved in {path}: " + ", ".join(f"{k} = {cc.show(v)}" for k, v in updates.items()))
    if slot == "local" and new["SUMMARY_LOCAL_PROVIDER"] == "mlx" and not cp.mlx_downloaded(new["SUMMARY_LOCAL_MODEL"]):
        print("The local model is downloaded the first time a private summary is written.")
    print("Check it with: clara doctor")
    return 0


def main(argv: list[str]) -> int:
    if argv:
        print("usage: clara setup", file=sys.stderr)
        return 2
    if not sys.stdin.isatty():
        print("clara setup asks questions: run it in a terminal.")
        return 1
    try:
        return setup()
    except (Cancelled, KeyboardInterrupt):
        print("\nNothing was changed.")
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
