# Tasks

## 1. Status

- [ ] 1.1 Add `config.cloud_label` to `clara_status.py` (design §7); verify with `tests/test_clara_status.py`: the object's `config` for the default slot ("Claude") and for an `openai-compatible` base URL (its host), and the idle object's exact keys.

## 2. The app

- [ ] 2.1 Write `menubar/Info.plist`, `menubar/Clara.swift` (design §2–§5) and `menubar/build.sh`; verify it builds with no errors (`menubar/build.sh <temp>`), the bundle has the plist values and the version from `VERSION`, and `scripts/check.sh` gains an "app builds" step.
- [ ] 2.2 Drive the app's logic without clicking: run the built app against a temp env (`scripts/test-env.sh`, `SWITCH_OUTPUT = false`) with a debug flag that runs one action and exits (status → label text; start → `clara start` → recording; stop; summarize outcomes `exists`/`consent_needed` mapped to the right dialog text), and check each result; remove nothing the real menu needs. Verify the label is `◯`, then `● 0m0Xs`, then `◯`, and a transcript appears.

## 3. Setup installs and signs it

- [ ] 3.1 Add the certificate, copy, sign and open steps to `prepare_environment` (design §6); verify with `bash -n clara`, and with a temp `CLARA_DATA_DIR`, `XDG_CONFIG_HOME` and a temp "install folder" variable for the app (`CLARA_APPS_DIR`, defaulting to `~/Applications`) so the test doesn't touch `~/Applications`: certificate created once, app copied and signed by it, stamp written; a second run copies and signs nothing.
- [ ] 3.2 Build the app in `install.sh` (both paths) and in `Formula/clara.rb` (`menubar/build.sh libexec`); verify with `bash -n install.sh`, `brew style`, and a local-tap install per ARCHITECTURE §2 (`HOMEBREW_NO_INSTALL_UPGRADE=1`) whose `libexec` has `Clara.app`.

## 4. Docs and integration

- [ ] 4.1 Docs: README (the menu bar section), ARCHITECTURE §2, §4.4.1, §4.4.2, HOW-IT-WORKS (menu bar), CLAUDE.md (layout, testing the app); verify by reading.
- [ ] 4.2 `scripts/check.sh` passes (unit tests with an empty home, shell syntax, helper and app builds, OpenSpec, formula style).
- [ ] 4.3 Not during a recording, `./install.sh --update` on the real install: the certificate is created, the app installed in `~/Applications` and signed (the owner answers the keychain dialog "Always Allow"), and opened; a second `--update` signs silently or skips; `clara doctor` "All good.".

## Owner checks

- The first keychain dialog when setup signs the app: type the password, choose "Always Allow".
- The first recording started from the app: the microphone prompt for "Clara" (Allow), then both tracks non-zero (checked by the agent with `scripts/tone-check.py`-style analysis on a temp env).
- A look at the menu: icons, Start submenu labels, warnings and queue lines, the dialogs, "Start at login".
- After the next release, `brew upgrade clara` then `clara setup`: no microphone or keychain prompt.
