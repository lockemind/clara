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

SUMMARY_MODES = ("cloud", "local", "off")

# key: (kind, default, comment). Kinds: "str", "path" (a leading ~ is the home folder),
# "bool", "int" (whole number, 0 or more), or a tuple of the allowed strings.
# VOICES_FILE's default depends on the config folder, so it is filled in by load().
KEYS: dict[str, tuple[object, object, str]] = {
    "CALLS_DIR": ("path", "~/Calls", "transcripts land here; sessions in .raw/ inside it"),
    "MIC_DEVICE": ("str", "default", 'your mic ("default" = system input), or an exact name from: clara devices'),
    "CAPTURE_DEVICE": ("str", "BlackHole 2ch", "where the other side's audio is captured"),
    "CALL_OUTPUT": ("str", "Calls Output", "the Multi-Output Device you create in Audio MIDI Setup"),
    "SWITCH_OUTPUT": ("bool", True, "switch the system output to CALL_OUTPUT while recording"),
    "SILENCE_CHECK_SECONDS": ("int", 30, "warn if a track is still silent by then (0 = off)"),
    "MODEL": ("path", "mlx-community/whisper-large-v3-mlx", "Whisper model (Hugging Face name or local folder)"),
    "LANGS": ("str", "en,pt", "languages to choose from, comma-separated"),
    "PROMPT": ("str", "", 'names and jargon to expect, e.g. "Acme, Kubernetes, onboarding portal"'),
    "KEEP_AUDIO": ("bool", False, "keep the WAVs after transcribing"),
    "DIARIZE": ("bool", True, "tell the remote speakers apart (needs the speaker model, see README)"),
    "DIARIZATION_MODEL": ("path", "pyannote/speaker-diarization-community-1", "speaker model"),
    "VOICES_FILE": ("path", None, "known voices (default: voices.json next to this file)"),
    "SUMMARY": (SUMMARY_MODES, "cloud", "summary after each call: cloud (Claude), local (private, on this Mac) or off"),
    "SUMMARY_MODEL": ("str", "claude-opus-5-5", "Claude model for cloud summaries"),
    "SUMMARY_CLAUDE_CONFIG_DIR": ("path", "", 'Claude account for summaries, e.g. "~/.claude-work" ("" = claude\'s default)'),
    "LOCAL_SUMMARY_MODEL": ("path", "mlx-community/Qwen3-30B-A3B-Instruct-2507-4bit", "MLX model for private summaries"),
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
    """Every setting: the defaults, overridden by config.toml in `folder` (default: config_dir())."""
    folder = folder or config_dir()
    path = folder / "config.toml"
    values = {key: expand_home(d) if k == "path" and d else d for key, (k, d, _) in KEYS.items()}
    values["VOICES_FILE"] = str(folder / "voices.json")
    if not path.exists():
        old = folder / "config"
        if old.exists():  # never opened: the user moves the settings by hand
            raise ConfigError(f'{old} is no longer read. Write your settings as TOML in {path} '
                              f'(see README, "Config"). The old file is left as it is.')
        return values
    try:
        with open(path, "rb") as f:
            data = tomllib.load(f)
    except tomllib.TOMLDecodeError as exc:
        raise ConfigError(f"{path}: not valid TOML: {exc}") from None
    except OSError as exc:
        raise ConfigError(f"{path}: can't be read: {exc.strerror}") from None
    for key, value in data.items():
        if key not in KEYS:
            near = difflib.get_close_matches(key.upper(), KEYS, n=1)  # calls_dir → CALLS_DIR
            raise ConfigError(f"{path}: unknown key {key}" + (f" (did you mean {near[0]}?)" if near else ""))
        values[key] = check(path, key, value)
    return values


def shell(values: dict[str, object]) -> str:
    """KEY='value' lines for bash to eval. Booleans become true/false."""
    return "".join(f"{key}={shlex.quote(show(v) if isinstance(v, bool) else str(v))}\n"
                   for key, v in values.items())


def template() -> str:
    """The starter config.toml: every key with its default and what it does."""
    lines = ["# Clara config (TOML). Strings in quotes, switches true or false.",
             "# A leading ~ in a path is your home folder; $HOME and other variables are not expanded.",
             "# Every key is listed with its default. See README, \"Config\".", ""]
    for key, (kind, default, comment) in KEYS.items():
        lines.append(f"# {comment}")
        if default is None:
            lines.append(f'# {key} = "~/.config/clara/voices.json"')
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
