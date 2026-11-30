# Tasks

## 1. Split

- [x] 1.1 Check that the two requirements in the delta list exactly the keys and defaults of `KEYS` in `clara_config.py`, and that together they match the old requirement's list; verify by comparing the three lists key by key.
- [x] 1.2 Check that each new requirement's description is 500 characters or fewer; verify with `openspec validate split-config-keys --type change --strict`.

## 2. Other changes

- [x] 2.1 In `summary-providers`, move "Summary keys and defaults" from ADDED to MODIFIED in its `configuration` delta, keeping its text and adding this change's "No summary keys set" scenario name if it differs; verify with `openspec validate summary-providers --type change --strict` after this change is archived.

## 3. Integration

- [x] 3.1 Run the unit tests with `~/.local/share/clara/venv/bin/python -m unittest discover tests`; all pass.
- [x] 3.2 No shell script is edited by this change; verify with `git diff --stat` showing only files under `openspec/`.
- [x] 3.3 No runtime file changes, so nothing is copied to `~/.local/share/clara/`; verify with `diff -q` of `clara`, `clara-menu.sh`, `record.py`, `transcribe.py` and `clara_config.py` against the installed copies (all identical).
- [x] 3.4 End-to-end: with a temp `XDG_CONFIG_HOME` whose `clara/config.toml` sets a temp `CALLS_DIR` and `SUMMARY = "off"`, `clara_config.py --shell` prints the transcription defaults from the first requirement, `SUMMARY='off'`, and the other summary defaults from the second.
- [x] 3.5 Archive the change, then run `openspec validate --all --strict`; valid, with no warning on `configuration`.

## Workflow follow-up

- Add a row for this change to `docs/initiatives/README.md` linking to its proposal.md when archiving (no design.md: deliberately skipped, wording-only split).
