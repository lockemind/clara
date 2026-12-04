#!/usr/bin/env python3
"""Claude Code PreToolUse hook for Bash: blocks shell commands that could reach private call
data, run Clara on the owner's real config, read API keys, destroy git history, or loosen the
agent's own guard rails. Exit 2 blocks the command and shows the reason to the agent.

It matches command text, so it catches mistakes, not a determined agent (a path built in a
variable gets through). The real guard is still CLAUDE.md; this makes the common slip fail loudly.
Tests: tests/test_guard_shell.py.
"""
from __future__ import annotations

import json
import re
import sys

HOME = r"(?:~|\$HOME|\$\{HOME\}|/Users/[^/\s'\"]+)"

# A command that changes files, for the paths that may be read but not changed.
WRITES = r"(?:>|\bsed\s+-i|\brm\b|\bmv\b|\bcp\b|\btee\b|\bchmod\b|\bln\b|\btruncate\b|\bpython3?\b|\bperl\b|\bdd\b|\binstall\b)"

# Clara run against a temp config: XDG_CONFIG_HOME set inline, or the env file from scripts/test-env.sh.
TEMP_CONFIG = re.compile(r"XDG_CONFIG_HOME=|(?:\bsource|(?:^|[;&|]\s*)\.)\s+\S*/env\b")

RULES: list[tuple[re.Pattern[str], str]] = [
    # 1. Private data
    (re.compile(HOME + r"/Calls\b"),
     "it names ~/Calls, which holds private calls. Use a temp CALLS_DIR (scripts/test-env.sh), "
     "or ask the owner to run it."),
    (re.compile(HOME + r"/\.config/clara(?!/eval\b)(?:/|\b)"),
     "it names ~/.config/clara (the owner's config and voices). Only ~/.config/clara/eval/ is allowed; "
     "ask the owner for anything else."),
    # 3. API keys
    (re.compile(r"\bsecurity\s+(?:find|delete)-(?:generic|internet)-password\b"),
     "it reads or deletes a Keychain item, where API keys live. Never needed for tests: use the stubbed provider tests."),
    (re.compile(HOME + r"/Backups/clara\.git\b"),
     "it names the git backup mirror, which only the post-commit hook writes to."),
    # 4. Git history: with no remote, this repo is the only copy (matched outside quotes and heredocs)
    (re.compile(r"\bgit\s+(?:[^;&|]*\s)?(?:push|reset\s+[^;&|]*--hard|clean\b|rebase\b|filter-branch|filter-repo"
                r"|reflog\s+(?:expire|delete)|update-ref\s+-d|branch\s+[^;&|]*-D\b|commit\s+[^;&|]*--amend"
                r"|checkout\s+[^;&|]*--\s|restore\s+(?![^;&|]*--staged))"),
     "it rewrites, discards or pushes git history. There is no remote, so history can't be recovered; "
     "make a new commit instead, or ask the owner."),
]

# 2. Clara on the real config: commands that process calls, change voices or edit config.toml.
CLARA = re.compile(r"(?:^|[\s/;&|(])clara\s+(?:start|stop|process|import|summarize|name|setup)\b"
                   r"|clara-menu\.sh\s+(?:stop|ask|import|summarize)\b"
                   r"|transcribe\.py\s+[^;&|]*--(?:pending|import|summarize|retry-failed)\b")

# 5. The guard rails themselves: may be read, never changed by the agent.
GUARDS = re.compile(r"\.claude/settings(?:\.local)?\.json|\.claude/hooks\b|\.git/hooks\b|\.githooks\b")


HEREDOC = re.compile(r"<<-?\s*(['\"]?)(\w+)\1[^\n]*\n.*?^\s*\2\s*$", re.S | re.M)
QUOTED = re.compile(r"'[^']*'|\"(?:\\.|[^\"\\])*\"")


def code_only(command: str) -> str:
    """The command without heredoc bodies and quoted strings: a commit message or a doc edit that
    mentions "clara stop" or "git push" is text, not a command."""
    return QUOTED.sub("''", HEREDOC.sub("", command))


def reason(command: str) -> str | None:
    # Paths count anywhere, quotes included: `cat "$HOME/Calls/x"` is as real as without quotes.
    for pattern, why in RULES[:4]:
        if pattern.search(command):
            return why
    code = code_only(command)
    for pattern, why in RULES[4:]:
        if pattern.search(code):
            return why
    if CLARA.search(code) and not TEMP_CONFIG.search(command):
        return ("it runs clara on the owner's real config, which can process real calls and send a "
                "transcript to a cloud summary. Use scripts/test-env.sh and source its env file.")
    if GUARDS.search(code) and re.search(WRITES, code):
        return "it changes the agent's guard rails (.claude settings or hooks, git hooks). Ask the owner."
    return None


def main() -> int:
    try:
        command = json.load(sys.stdin).get("tool_input", {}).get("command", "")
    except (json.JSONDecodeError, AttributeError):
        return 0  # not a Bash call we understand: let Claude Code's own rules decide
    why = reason(command)
    if why:
        print(f"Blocked by .claude/hooks/guard-shell.py: {why}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
