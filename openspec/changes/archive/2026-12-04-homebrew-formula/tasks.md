# Tasks

## 1. The formula

- [x] 1.1 Write `Formula/clara.rb` per design §1 (URL for `v0.1.0`, placeholder checksum); verify with `brew style Formula/clara.rb` (or `ruby -c` if `brew style` needs a tap).

## 2. Local test

- [x] 2.1 Make the local tap and install per design §2 (archive of the current commit, real checksum); verify the install finishes, the notes name `brew install --cask blackhole-2ch` and `clara setup`, `/opt/homebrew/bin/clara --version` prints `clara 0.1.0 (Homebrew, installed <today>)`, `brew test lockemind/clara/clara` passes, and `brew audit --strict lockemind/clara/clara` has no errors other than ones about the local archive URL.
- [x] 2.2 Save the SwiftBar plugin link's target; run `/opt/homebrew/bin/clara setup --environment` with a temp `CLARA_DATA_DIR` and `XDG_CONFIG_HOME`: it builds the venv, writes the starter config, relinks the menu to Homebrew's `clara-menu.sh`; `/opt/homebrew/bin/clara doctor` with the same variables checks the helper and transcriber in Homebrew's folder; then put the link back and compare it with the saved target.
- [x] 2.3 `brew uninstall clara`, `brew untap lockemind/clara`; verify `which clara` is `~/.local/bin/clara`, `clara --version` unchanged, `clara doctor` "All good.".

## 3. Docs and integration

- [x] 3.1 Docs: ARCHITECTURE §2 (installing with Homebrew, where the code goes, the release steps of design §3), CLAUDE.md layout (`Formula/clara.rb`), the release plan's Homebrew item. Verify by reading.
- [x] 3.2 Run the unit tests, `openspec validate --all --strict`; all pass.

## Owner checks

- On release: permission to tag `v0.1.0`, push the tag and the formula's checksum (design §3).
- After release: `brew tap lockemind/clara https://github.com/lockemind/clara && brew install clara && clara setup` on a clean user account.
