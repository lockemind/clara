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

## Follow-ups

- The deny rules cover the Read, Edit and Write tools; a shell command can still reach those paths, so the CLAUDE.md rules remain the main guard.
