#!/usr/bin/env python3
"""`clara status`: what is recording, what is waiting, and the settings a menu needs.

One status object, rendered as the text people (and the SwiftBar plugin) read, or as JSON
with `--json` (ARCHITECTURE §4.4.2). Standard library only: the menu runs this every 5 s.
Reading status never writes a file or starts a process.
"""
from __future__ import annotations

import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path

import clara_config

SCHEMA = 1
INTERRUPTED = "The last recording ended unexpectedly — run: clara stop  (to transcribe what was captured)"


def read(path: Path) -> str | None:
    try:
        return path.read_text()
    except OSError:
        return None


def installed_version() -> str | None:
    """The line install.sh wrote beside this file, or None for an install from before versions.
    abspath, not resolve: in a test app folder of symlinks, the folder is the install, not the repo."""
    line = read(Path(os.path.abspath(__file__)).parent / "installed-version")
    return line.strip() or None if line is not None else None


def alive(pid_text: str | None) -> bool:
    """True if the pid in `pid_text` is a running process. As `kill -0` in `clara`: no
    permission to signal it counts as not running."""
    try:
        os.kill(int(pid_text or ""), 0)
    except (ValueError, OSError):
        return False
    return True


def current_session(raw: Path) -> Path | None:
    """The session `.current` names, if that folder still exists."""
    text = (read(raw / ".current") or "").strip()
    return Path(text) if text and Path(text).is_dir() else None


def track_silent(path: Path) -> bool:
    """True while a WAV holds only zero bytes after its first 4096, or doesn't exist yet: the
    same rule as `track_silent` in `clara`. Stops at the first sound, so a long call is cheap."""
    try:
        with open(path, "rb") as f:
            f.seek(4096)
            while chunk := f.read(1 << 20):
                if chunk.strip(b"\0"):
                    return False
    except OSError:
        return True
    return True


def queue_counts(raw: Path) -> tuple[int, int]:
    """(sessions with `done`, sessions with `failed`), counted as `find -mindepth 2 -maxdepth 2`
    does in `clara`: hidden folders included, symlinked folders not followed."""
    pending = failed = 0
    try:
        entries = list(os.scandir(raw))
    except OSError:
        return 0, 0
    for entry in entries:
        if entry.is_dir(follow_symlinks=False):
            pending += os.path.lexists(os.path.join(entry.path, "done"))
            failed += os.path.lexists(os.path.join(entry.path, "failed"))
    return pending, failed


NO_CALL_AUDIO = {
    "tap": "no call audio captured so far — is Clara allowed to record system audio? (System Settings → Privacy & Security)",
    "blackhole": "no call audio captured so far — is the call app's speaker set to the system default?",
}


def warnings(session: Path) -> list[dict[str, str]]:
    found = []
    if track_silent(session / "others.wav"):
        # How this session captures the call (`clara start` writes it); none = from before the tap.
        capture = (read(session / "capture") or "blackhole").strip()
        found.append({"code": "no_call_audio", "message": NO_CALL_AUDIO.get(capture, NO_CALL_AUDIO["blackhole"])})
    if track_silent(session / "me.wav"):
        found.append({"code": "mic_silent",
                      "message": "your mic is recording silence — check the input device and microphone permission"})
    return found


def status(values: dict[str, object], now: float | None = None) -> dict:
    """The status object (spec: recording, "Status as JSON")."""
    now = time.time() if now is None else now
    calls = str(values["CALLS_DIR"])
    raw = Path(calls) / ".raw"
    session = current_session(raw)
    state, info, found = "idle", None, []
    if session:
        running = alive(read(session / "record.pid"))
        state = "recording" if running else "interrupted"
        try:
            started = int((read(session / "started") or "").strip())
        except ValueError:
            started = None
        title = read(session / "title")
        info = {
            "name": session.name,
            "title": title.rstrip("\n") if title is not None else None,
            "summary": (read(session / "summary") or "").strip() or None,
            "started": datetime.fromtimestamp(started).astimezone().isoformat(timespec="seconds")
            if started is not None else None,
            "elapsed_seconds": int(now) - started if running and started is not None else None,
        }
        if running:
            found = warnings(session)
    pending, failed = queue_counts(raw)
    return {
        "schema": SCHEMA,
        "state": state,
        "session": info,
        "warnings": found,
        "pending": pending,
        "failed": failed,
        "transcribing": alive(read(raw / ".lock")),
        "config": {"calls_dir": os.path.abspath(calls), "summary": values["SUMMARY"],
                   "cloud_label": clara_config.cloud_label(values)},
        "version": installed_version(),
    }


def text(st: dict, calls_dir: str) -> str:
    """The text output, exactly as `clara status` printed it before the JSON existed."""
    lines = []
    if st["state"] == "recording":
        secs = st["session"]["elapsed_seconds"] or 0
        lines.append(f"● Recording {st['session']['name']} ({secs // 60}m{secs % 60:02d}s)")
        lines += [f"  {w['message']}" for w in st["warnings"]]
    elif st["state"] == "interrupted":
        lines.append(INTERRUPTED)
    else:
        lines.append("Not recording.")
    raw = f"{calls_dir}/.raw"
    if st["pending"]:
        lines.append(f"{st['pending']} recording(s) waiting for / in transcription (log: {raw}/process.log)")
    if st["failed"]:
        lines.append(f"{st['failed']} recording(s) failed to transcribe — retry with: clara process")
    return "\n".join(lines) + "\n"


def main(argv: list[str]) -> int:
    if argv not in ([], ["--json"]):
        print("usage: clara_status.py [--json]", file=sys.stderr)
        return 2
    as_json = argv == ["--json"]
    try:
        values = clara_config.load()
    except clara_config.ConfigError as exc:
        if as_json:
            print(clara_config.error_json(str(exc)))
        else:
            print(f"clara: {exc}", file=sys.stderr)
        return 1
    st = status(values)
    sys.stdout.write(json.dumps(st, ensure_ascii=False) + "\n" if as_json else text(st, str(values["CALLS_DIR"])))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
