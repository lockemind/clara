#!/usr/bin/env python3
"""Clara's settings: every key, its default, and how config.toml is read.

The one definition of the config. `clara` and the menu evaluate `--shell` once per run,
transcribe.py imports `load()`, install.sh writes `--template` as the starter config.
Standard library only, so the CLI pays for a bare Python start, not for numpy.
"""
from __future__ import annotations

import difflib
import json
import os
import shlex
import sys
import tomllib
from pathlib import Path
from urllib.parse import urlsplit

SUMMARY_MODES = ("cloud", "local", "off")
CAPTURE_MODES = ("tap", "blackhole")
CLOUD_PROVIDERS = ("claude-cli", "anthropic", "openai-compatible")
LOCAL_PROVIDERS = ("mlx", "openai-compatible")
# Hosts that are this Mac. Decided by parsing the URL, never by DNS: localhost.example.com is remote.
LOOPBACK_HOSTS = ("localhost", "127.0.0.1", "::1")
# Keys from before the summary slots, reported with their new name.
RENAMED = {"SUMMARY_MODEL": "SUMMARY_CLOUD_MODEL", "LOCAL_SUMMARY_MODEL": "SUMMARY_LOCAL_MODEL"}
# Keys that no longer exist, reported with what to do instead of "unknown key".
REMOVED = {"CALL_OUTPUT": "Clara now builds the call output itself; delete this line"}

# key: (kind, default, comment). Kinds: "str", "path" (a leading ~ is the home folder),
# "bool", "int" (whole number, 0 or more), or a tuple of the allowed strings.
# VOICES_FILE's default depends on the config folder, so it is filled in by load().
KEYS: dict[str, tuple[object, object, str]] = {
    "CALLS_DIR": ("path", "~/Calls", "transcripts land here; sessions in .raw/ inside it"),
    "MIC_DEVICE": ("str", "default", 'your mic ("default" = system input), or an exact name from: clara devices'),
    "CAPTURE": (CAPTURE_MODES, "tap", "how the call is recorded: tap (every app's sound, macOS 14.2+) or blackhole"),
    "CAPTURE_DEVICE": ("str", "BlackHole 2ch", "blackhole only: where the other side's audio is captured"),
    "SWITCH_OUTPUT": ("bool", True, "blackhole only: build \"Clara Call Output\" and switch to it while recording"),
    "SILENCE_CHECK_SECONDS": ("int", 30, "warn if a track is still silent by then (0 = off)"),
    "MODEL": ("path", "mlx-community/whisper-large-v3-mlx", "Whisper model (Hugging Face name or local folder)"),
    "LANGS": ("str", "en,pt", "languages to choose from, comma-separated"),
    "PROMPT": ("str", "", 'names and jargon to expect, e.g. "Acme, Kubernetes, onboarding portal"'),
    "KEEP_AUDIO": ("bool", False, "keep the WAVs after transcribing"),
    "DIARIZE": ("bool", True, "tell the remote speakers apart (needs the speaker model, see README)"),
    "DIARIZATION_MODEL": ("path", "pyannote/speaker-diarization-community-1", "speaker model"),
    "VOICES_FILE": ("path", None, "known voices (default: voices.json next to this file)"),
    "SUMMARY": (SUMMARY_MODES, "off", "summary after each call: cloud, local (private, on this Mac) or off; clara setup asks"),
    "SUMMARY_CLOUD_PROVIDER": (CLOUD_PROVIDERS, "claude-cli",
                               "who writes cloud summaries: claude-cli (Claude Code's login), anthropic (API key) or openai-compatible"),
    "SUMMARY_CLOUD_MODEL": ("str", "claude-opus-5-5", "model for cloud summaries (for openai-compatible, the server's model name)"),
    "SUMMARY_CLOUD_BASE_URL": ("str", "", 'openai-compatible only, e.g. "https://llm.example.com/v1"'),
    "SUMMARY_CLAUDE_CONFIG_DIR": ("path", "", 'claude-cli only: Claude account, e.g. "~/.claude-work" ("" = claude\'s default)'),
    "SUMMARY_LOCAL_PROVIDER": (LOCAL_PROVIDERS, "mlx",
                               "who writes private summaries: mlx (inside Clara) or openai-compatible (a server on this Mac)"),
    "SUMMARY_LOCAL_MODEL": ("path", "mlx-community/Qwen3-30B-A3B-Instruct-2507-4bit",
                            "model for private summaries (for mlx, a Hugging Face name or a local folder)"),
    "SUMMARY_LOCAL_BASE_URL": ("str", "", 'openai-compatible only, on this Mac, e.g. "http://localhost:11434/v1"'),
}


class ConfigError(Exception):
    """A config Clara can't use. The message is "<file>: <problem>", or names both files."""


def config_dir() -> Path:
    """The config folder. XDG_CONFIG_HOME is the only environment variable that matters."""
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "clara"


def expand_home(value: str) -> str:
    """A leading ~ is the home folder. Nothing else is expanded: no $VARS, no ~user."""
    if value == "~" or value.startswith("~/"):
        return str(Path.home()) + value[1:]
    return value


def check(path: Path, key: str, value: object) -> object:
    """The value to use for `key`, or ConfigError if it has the wrong type."""
    kind = KEYS[key][0]
    if kind == "bool":
        if not isinstance(value, bool):
            raise ConfigError(f"{path}: {key} must be true or false, not {show(value)}")
        return value
    if kind == "int":  # bool is an int in Python, not in TOML
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise ConfigError(f"{path}: {key} must be a whole number, 0 or more, not {show(value)}")
        return value
    if not isinstance(value, str):
        raise ConfigError(f"{path}: {key} must be a string, not {show(value)}")
    if isinstance(kind, tuple) and value not in kind:
        raise ConfigError(f"{path}: {key} must be one of {', '.join(kind)}, not {value!r}")
    return expand_home(value) if kind == "path" else value


def show(value: object) -> str:
    """A value as it would be written in TOML, for messages."""
    if isinstance(value, bool):
        return str(value).lower()
    return json.dumps(value, ensure_ascii=False) if isinstance(value, str) else str(value)


def load(folder: Path | None = None) -> dict[str, object]:
    """Every setting: the defaults, overridden by config.toml in `folder` (default: config_dir()).
    SUMMARY_CHOSEN says whether the file sets SUMMARY: until it does, no summary was chosen."""
    folder = folder or config_dir()
    path = folder / "config.toml"
    if not path.exists():
        old = folder / "config"
        if old.exists():  # never opened: the user moves the settings by hand
            raise ConfigError(f'{old} is no longer read. Write your settings as TOML in {path} '
                              f'(see README, "Config"). The old file is left as it is.')
        return parse("", path)
    try:
        text = path.read_text()
    except OSError as exc:
        raise ConfigError(f"{path}: can't be read: {exc.strerror}") from None
    except UnicodeDecodeError:
        raise ConfigError(f"{path}: not valid TOML: not UTF-8") from None
    return parse(text, path)


def parse(text: str, path: Path) -> dict[str, object]:
    """The settings `text` gives, as if it were the config.toml at `path` (clara setup checks an edit with it)."""
    values = {key: expand_home(d) if k == "path" and d else d for key, (k, d, _) in KEYS.items()}
    values["VOICES_FILE"] = str(path.parent / "voices.json")
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as exc:
        raise ConfigError(f"{path}: not valid TOML: {exc}") from None
    for key, value in data.items():
        if key.upper().endswith(("_API_KEY", "_TOKEN")):  # the value is never echoed
            raise ConfigError(f"{path}: API keys are not read from the config; run clara setup to store it "
                              f"in the Keychain, or set {key_variable(key)}")
        if key in REMOVED:
            raise ConfigError(f"{path}: {key} was removed: {REMOVED[key]}")
        if key in RENAMED:
            raise ConfigError(f"{path}: {key} was renamed to {RENAMED[key]}")
        if key not in KEYS:
            near = difflib.get_close_matches(key.upper(), KEYS, n=1)  # calls_dir → CALLS_DIR
            raise ConfigError(f"{path}: unknown key {key}" + (f" (did you mean {near[0]}?)" if near else ""))
        values[key] = check(path, key, value)
    check_slots(path, values)
    values["SUMMARY_CHOSEN"] = "SUMMARY" in data
    return values


def key_variable(name: str) -> str:
    """The environment variable for the kind of key a config line named `name` holds."""
    name = name.upper()
    if "ANTHROPIC" in name or "CLAUDE" in name:
        return "CLARA_ANTHROPIC_API_KEY"
    return "CLARA_LOCAL_OPENAI_API_KEY" if "LOCAL" in name else "CLARA_OPENAI_API_KEY"


def url_host(url: str) -> str | None:
    """The host of an http or https URL, or None if `url` is not one. No DNS lookup."""
    try:
        parts = urlsplit(url)
        host = parts.hostname
    except ValueError:  # e.g. a bad [IPv6] literal or port
        return None
    return host if parts.scheme in ("http", "https") and host else None


def is_loopback(url: str) -> bool:
    """True if `url` is an http(s) URL on this Mac: its host, as written, is a loopback name."""
    return url_host(url) in LOOPBACK_HOSTS


def check_slots(path: Path, values: dict[str, object]) -> None:
    """The rules that span keys: base URLs, and a local slot that can only reach this Mac."""
    for slot in ("CLOUD", "LOCAL"):
        key = f"SUMMARY_{slot}_BASE_URL"
        url = values[key]
        if values[f"SUMMARY_{slot}_PROVIDER"] == "openai-compatible" and not url:
            raise ConfigError(f"{path}: {key} is required when SUMMARY_{slot}_PROVIDER is openai-compatible")
        if url and not url_host(url):
            raise ConfigError(f"{path}: {key} must be an http or https URL, not {url!r}")
    url = values["SUMMARY_LOCAL_BASE_URL"]
    if url and not is_loopback(url):
        raise ConfigError(f"{path}: SUMMARY_LOCAL_BASE_URL must point at this Mac "
                          f"(localhost, 127.0.0.1 or ::1), not {url_host(url)}")


def leaves_mac(values: dict[str, object]) -> bool:
    """True if a cloud summary leaves this Mac: anything but an OpenAI-compatible server on a loopback address."""
    return not (values["SUMMARY_CLOUD_PROVIDER"] == "openai-compatible"
                and is_loopback(values["SUMMARY_CLOUD_BASE_URL"]))


def destination(values: dict[str, object]) -> str:
    """Where a cloud summary goes, in words, for the consent question and clara setup."""
    provider = values["SUMMARY_CLOUD_PROVIDER"]
    if provider == "claude-cli":
        return "Anthropic (Claude, through the claude CLI)"
    if provider == "anthropic":
        return "Claude (the Anthropic API)"
    return url_host(values["SUMMARY_CLOUD_BASE_URL"])


def cloud_label(values: dict[str, object]) -> str:
    """The short name in the menu's "Cloud summary (…)" items."""
    provider = values["SUMMARY_CLOUD_PROVIDER"]
    if provider == "claude-cli":
        return "Claude"
    if provider == "anthropic":
        return "Claude API"
    return url_host(values["SUMMARY_CLOUD_BASE_URL"])


def shell(values: dict[str, object]) -> str:
    """KEY='value' lines for bash to eval, then the derived SUMMARY_CLOUD_LABEL. Booleans become true/false."""
    values = values | {"SUMMARY_CLOUD_LABEL": cloud_label(values)}
    return "".join(f"{key}={shlex.quote(show(v) if isinstance(v, bool) else str(v))}\n"
                   for key, v in values.items())


def template() -> str:
    """The starter config.toml: every key with its default and what it does. SUMMARY is commented
    out, so a fresh install has made no summary choice until clara setup (or the user) sets it;
    CAPTURE too, so going back to a version from before it doesn't stop on an unknown key."""
    lines = ["# Clara config (TOML). Strings in quotes, switches true or false.",
             "# A leading ~ in a path is your home folder; $HOME and other variables are not expanded.",
             "# Every key is listed with its default. See README, \"Config\".",
             "# API keys never go here: clara setup stores them in the Keychain.", ""]
    for key, (kind, default, comment) in KEYS.items():
        lines.append(f"# {comment}")
        if default is None:
            lines.append(f'# {key} = "~/.config/clara/voices.json"')
        elif key in ("SUMMARY", "CAPTURE"):
            lines.append(f"# {key} = {show(default)}")
        else:
            lines.append(f"{key} = {show(default)}")
    return "\n".join(lines) + "\n"


def error_json(message: str) -> str:
    """The `--json` error object (ARCHITECTURE §4.4.2): the same message the text output prints."""
    return json.dumps({"schema": 1, "error": message}, ensure_ascii=False)


def main(argv: list[str]) -> int:
    if argv == ["--template"]:
        sys.stdout.write(template())
        return 0
    if len(argv) == 2 and argv[0] == "--error":  # clara's --json errors, so bash never quotes JSON
        print(error_json(argv[1]))
        return 1
    if argv not in (["--shell"], ["--shell", "--json"]):
        print("usage: clara_config.py --shell [--json] | --template | --error MESSAGE", file=sys.stderr)
        return 2
    try:
        values = load()
    except ConfigError as exc:
        if argv[-1] == "--json":
            print(error_json(str(exc)))
        else:
            print(f"clara: {exc}", file=sys.stderr)
        return 1
    sys.stdout.write(shell(values))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
