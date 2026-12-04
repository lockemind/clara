# Development flow: working through the plan independently

**Status:** done

## Problem

During `auto-call-output` the owner was asked to approve each step and to run checks only they could run (a reboot, a real call, the menu). The public-release plan already says what comes next, so most of those stops were avoidable. The owner wants the agent to follow the plan through OpenSpec on its own, to propose tasks that don't need them, and to ask for decisions in a short, simple form.

## Findings

- Most "needs the owner" checks had a stand-in the agent could run: the reboot question was answered from Core Audio's saved settings, the menu's start from its own launchd code, and the real Bluetooth call from a recording in Bluetooth call mode. Only a real call app remained.
- `openspec validate --strict` checks the 500-character limit on requirement text only in the main specs, so three requirements passed the change's validation and failed after archiving. A specs rule now states the limit, and the archive guidance validates again after merging.
- `openspec/config.yaml` still listed six of the eight installed files and not `clara-audio`.
- The temp app folder, temp config and tone analysis were rebuilt by hand several times in one change.

### Wrong turns

- Tasks that needed the owner were written as checkboxes, so an unanswered one blocked archiving. They are now a plain "Owner checks" list that moves into the follow-ups.

## Changes

- `CLAUDE.md`: a "Working mode" section (the plan drives the work; when to stop; decisions as one line with a default; ask before audio tests; stand-ins for owner checks; the test helpers), and commits made at each finished step without asking (no remote, never push).
- `openspec/config.yaml`: the installed-file list and `clara-audio` in the context; proposals end with "Decisions for the owner"; tasks prefer checks the agent can run and put the rest under "Owner checks"; requirement text under 500 characters; validate again after archiving.
- `.claude/settings.json`: deny reading or writing `~/Calls` and writing `~/.config/clara/config.toml` and `voices.json` (reading voices too), even in bypass mode. `~/.config/clara/eval/` stays writable.
- `scripts/test-env.sh` (temp app folder and config for end-to-end checks) and `scripts/tone-check.py` (track lengths, tone length and frequency, longest cut).

## Verification

- `openspec validate --all --strict` passes with the new config, and the YAML parses.
- `scripts/test-env.sh` built a test folder whose `clara doctor` passed and whose config has the temp `CALLS_DIR`, `SUMMARY = "off"` and `KEEP_AUDIO = true`.
- `scripts/tone-check.py` on the AirPods test session reported the same numbers as the manual analysis (10.00 s at 1000 Hz, longest cut 0.02 ms, tracks 0.12 s apart).

### Guard rails (second pass, same day)

The deny rules only cover the Read, Edit and Write tools, and the agent runs in bypass mode, so most of the remaining risk came through shell commands. Added, with the owner's defaults:

- `.claude/hooks/guard-shell.py`, a PreToolUse hook on Bash (tests: `tests/test_guard_shell.py`). It blocks commands that name `~/Calls` or `~/.config/clara` (except `eval/`), run Clara commands that process calls or edit the config without a temp `XDG_CONFIG_HOME`, read or delete Keychain items, rewrite or push git history, or change the guard rails themselves. Paths are matched everywhere; the other rules ignore quoted text and heredoc bodies, because commit messages and doc edits often mention "clara stop" or "git push". Checked live: `git push --dry-run` was blocked.
- Deny rules so the file tools can't change `.claude/settings*.json`, `.claude/hooks/`, `~/.claude/settings.json`, `.git/hooks/` or `~/Backups/`.
- `~/Backups/clara.git`, a bare copy updated by a post-commit hook. It refuses non-fast-forward pushes and deletions, so it keeps history even if this repo loses it. It is on the same disk: it doesn't cover disk failure.
- Not done, by the owner's choice: Claude Code's sandbox (audio tests would need to run outside it) and working in separate git worktrees.

*Wrong turn:* the first guard matched the whole command text, so a commit message saying "clara stop deletes the device" was blocked as running Clara. It now strips quotes and heredocs for the command rules, and keeps matching paths everywhere, since a quoted `~/Calls` path is usually real.

## Follow-ups

- The guard matches text: a path built in a variable, or a script the agent writes and then runs, gets past it. It catches mistakes; the sandbox would be the next step if that isn't enough.
- Time Machine isn't set up (`tmutil` has no destination). An encrypted external disk of 1–2 TB covers `~/Calls` (23 GB today), the config and the repo, including disk failure, which the local git mirror doesn't.
- The guard's git message says there is no remote; there is now a local `backup` remote, written only by the post-commit hook. Reword it next time the hook is changed (by the owner, since the agent can't edit it).
