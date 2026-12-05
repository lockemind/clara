# Proposal

## Why

Phase 4 of `docs/initiatives/2026-11-20-public-release-path.md`: the menu bar item is a SwiftBar plugin (`clara-menu.sh`) that needs a third-party app, parses `clara status` text, and starts recordings through a one-off launchd job because SwiftBar can't hold a microphone permission. `docs/initiatives/2026-12-04-mic-permission-signing.md` settled how a native app built from source can keep its microphone permission across upgrades (a per-user self-signed certificate, one "Always Allow" the first time) and showed that a recorder the app starts gets the app's permission, so the launchd workaround can go.

## What Changes

- **`Clara.app`**, a SwiftUI menu-bar app in this repo (`menubar/`), built from source with `swiftc` like the audio helper, by `install.sh` and by the Homebrew formula. It shows and does everything the SwiftBar menu does: `◯` idle, red `● 12m34s` while recording, `⚠` after a recording ended unexpectedly; Start with a summary mode and a title; Stop; the status warnings and the transcription queue; Import recordings…; Summarize a call (with the consent and replace dialogs); Open Calls folder. It reads `clara status --json` every 5 s and `clara summarize --json`, never text.
- **The app starts recordings itself** by running `clara start`; the recorder gets the app's microphone permission. No launchd job.
- **Two additions:** a "Start at login" toggle (on by default) and the installed version in the menu.
- **`clara setup` installs the app**, after the environment steps: it creates a code-signing certificate "Clara Local Signing" in the login keychain if there is none, copies the built app to `~/Applications/Clara.app` when it changed, signs it with the certificate, and opens it. The first signing shows one keychain dialog, and setup says to type the password and choose **Always Allow**; later upgrades sign silently, and the app keeps its microphone permission.
- **`clara status --json`** gains `config.cloud_label` ("Claude", "Claude API" or the base URL's host), which the menu shows in "Cloud summary (…)".
- **The SwiftBar plugin stays** and keeps working until the owner decides to remove it (a later change).

### What leaves the Mac

Nothing new. The app runs `clara` locally; a cloud summary from its menu goes through `clara summarize` with the same consent rules as today.

## Capabilities

### New Capabilities

- `menu-bar-app`: the native menu bar app: what it shows, its actions, its dialogs, how it starts recordings, start at login.

### Modified Capabilities

- `installation`: `clara setup` creates the signing certificate, installs and signs the app; `install.sh` and the formula build it.
- `recording`: "Settings in the status JSON" adds `cloud_label`.

## Impact

- **Code:** `menubar/Clara.swift` and `menubar/Info.plist` (new); `clara` (`prepare_environment`: certificate, app install and signing); `clara_status.py` (`cloud_label`); `install.sh` and `Formula/clara.rb` (build the app); `scripts/check.sh` and CI (the app builds); tests in `tests/test_clara_status.py`.
- **Config keys:** none.
- **Dependencies:** none new (SwiftUI and AppKit come with the Command Line Tools' SDK; macOS 14+ as before).
- **Docs:** README (the menu bar section: the app, start at login, the keychain dialog, SwiftBar optional), ARCHITECTURE §2 (components, installed layout: `~/Applications/Clara.app`, the certificate), §4.4.1 (the menu), §4.4.2 (`cloud_label`), HOW-IT-WORKS (the menu bar paragraph), CLAUDE.md (layout, testing the app).

## Decisions for the owner

None: taken on 2026-12-04 (name `Clara.app`, bundle id `io.github.lockemind.clara`, `~/Applications`, start at login on by default, parity plus the toggle and version, SwiftBar plugin kept).
