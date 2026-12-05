# Design

## Context

See proposal.md. The SwiftBar plugin (`clara-menu.sh`, `openspec/specs/menu-bar/spec.md`) defines what the menu does. `clara status --json` and `clara summarize --json` (ARCHITECTURE §4.4.2) give everything the menu needs except the cloud label. `docs/initiatives/2026-12-04-mic-permission-signing.md` measured: ad hoc rebuilds lose the microphone grant; a rebuild signed with the same self-signed certificate keeps it; the key asks for the login password until answered "Always Allow", and an unanswered dialog makes `codesign` fail after about ten minutes; a child process gets the app's microphone grant. Clara needs macOS 14+, so SwiftUI's `MenuBarExtra` (13+) and `SMAppService` (13+) are available.

## Goals / Non-Goals

**Goals:**
- Feature parity with the SwiftBar menu, through the JSON contract only.
- The microphone permission survives upgrades; one keychain dialog, the first time.
- Built from source without Xcode, the same way by `install.sh`, the formula, `scripts/check.sh` and CI.

**Non-Goals:**
- Removing the SwiftBar plugin (a later change, when the owner decides).
- Moving recording logic into the app: it stays a shell over `clara` (release plan decision).
- Notarization or a Developer ID.

## Decisions

### 1. One Swift file, built by one script

`menubar/Clara.swift` (SwiftUI `MenuBarExtra` with the `.menu` style; AppKit `NSAlert` and `NSOpenPanel` for dialogs and pickers) and `menubar/Info.plist` (`io.github.lockemind.clara`, `LSUIElement`, `NSMicrophoneUsageDescription`). `menubar/build.sh <dest>` compiles with `swiftc -O -parse-as-library` into `<dest>/Clara.app`, writes the version from `VERSION` into the plist, and leaves it ad hoc signed. `install.sh`, the formula, `scripts/check.sh` and CI all call it.

- *Alternative: a Swift package (`swift build`).* Adds `Package.swift` and a build folder for one file. Rejected.

### 2. How the app finds `clara`

`clara setup` writes the code folder (`APP_DIR`, e.g. Homebrew's `opt/clara/libexec` or `~/.local/share/clara`) into `Clara.app/Contents/Resources/clara-app-dir` before signing. The app runs `<dir>/clara` with `CLARA_APP_DIR` set to it and a `PATH` that includes Homebrew's `bin` and `~/.local/bin`, since apps start with a minimal `PATH`.

### 3. State from JSON

A 5 s timer runs `clara status --json` off the main thread and updates the menu bar label (`◯`, red `● <m>m<ss>s` from `session.elapsed_seconds`, `⚠` for `interrupted`), the warnings (`warnings[].message`), the queue (`pending`, `failed`, `transcribing`) and the Start/Summarize labels (`config.summary`, `config.cloud_label`). A failed or malformed status shows `⚠` and its message, with no actions, as the plugin does for a broken config.

### 4. Actions

- **Start:** a title dialog (`NSAlert` with a text field; Cancel aborts), then `clara start [title] --cloud|--private|--no-summary` as a child process. Its output in an alert on failure.
- **Stop / Stop and transcribe:** `clara stop`.
- **Import:** `NSOpenPanel` (audio types, multiple), then `clara import <files>`.
- **Summarize:** `NSOpenPanel` (Markdown, starting in `config.calls_dir`), then `clara summarize <file> --cloud|--private --background --json`; `consent_needed` → the consent dialog (reason + "Send anyway" → `--allow-cloud`), `exists` → the replace dialog (`--overwrite`), `error` → an alert with `message`; flags accumulate across dialogs.
- **Open Calls folder:** `NSWorkspace.open(config.calls_dir)`.

Every command runs off the main thread; dialogs activate the app first, since an accessory app's alerts otherwise open behind other windows.

### 5. Start at login

`SMAppService.mainApp`: on first launch (no `UserDefaults` flag yet) the app registers itself and sets the flag; the "Start at login" toggle registers or unregisters. The registration belongs to the bundle id at `~/Applications/Clara.app`, so reinstalling over it keeps the choice.

### 6. Installing and signing in `clara setup`

A new step in `prepare_environment`, after the menu-plugin step, when `$APP_DIR/Clara.app` exists:

1. **Certificate:** if `security find-identity -p codesigning` has no "Clara Local Signing", create a self-signed certificate (RSA 2048, `extendedKeyUsage = codeSigning`, 10 years) with `openssl` in a temp folder, wrap it in a PKCS#12 with a random throwaway passphrase (from the environment, not the command line, where `openssl` allows), `security import … -T /usr/bin/codesign` into the login keychain, delete the temp files.
2. **Copy when changed:** a stamp (`shasum` of the built app's executable, `Info.plist` and the `APP_DIR` it will record) in `~/Applications/Clara.app/Contents/Resources/clara-build`; equal stamp and a valid signature by the certificate → skip. Otherwise replace the installed app, write `clara-app-dir` and the stamp.
3. **Sign:** print that macOS will ask for the login password once and to choose "Always Allow"; `timeout 120 codesign --force -s "Clara Local Signing"`; on timeout or error, say so (and to run `clara setup` again) and carry on.
4. **Open** the app (`open`), which is harmless when it is already running.

- *Alternative: sign in the formula's install.* The formula can't reach the user's keychain, and a Homebrew build is shared by every user of the Mac. Rejected.
- *Alternative: `security set-key-partition-list` instead of the dialog.* Needs the password typed in a terminal and wasn't tested. Kept as a fallback.

### 7. `cloud_label` in the status JSON

`clara_status.py` adds `clara_config.cloud_label(values)` to `config`. Adding a field keeps `"schema": 1`.

## Risks / Trade-offs

- [`MenuBarExtra` can't be opened programmatically and its `.menu` style blocks while open] → the menu only needs to react to clicks; the status refreshes between openings.
- [The first recording from the app shows the microphone prompt] → expected once; documented in the README.
- [Two menu bar items while the SwiftBar plugin stays] → the owner chose to keep it until the app is proven; removing it is the next change.
- [A user who answers "Allow" instead of "Always Allow"] → the next upgrade asks again; setup's message says which button, and asking again is harmless.
- [`swiftc` deprecation warnings across macOS SDKs] → warnings, not errors; CI on macOS 15 and the owner's newer SDK both build it.

## Migration Plan

- The owner's install: `./install.sh --update` builds the app and `clara setup --environment` creates the certificate, installs and signs `~/Applications/Clara.app`, and opens it. The SwiftBar plugin keeps working beside it.
- Transcripts in the calls folder and pending sessions: untouched; the app runs the same `clara` commands.
- Rollback: quit the app, remove `~/Applications/Clara.app` and its login item (System Settings → General → Login Items), and the "Clara Local Signing" identity in Keychain Access; the plugin is unaffected.

## Findings & wrong turns

- **Logic checked through `--probe`** on a temp env (`SWITCH_OUTPUT = false`, a cloud slot at `example.invalid` so nothing could leave): idle `◯` with the three Start items and "No summary — default"; start with a title → `● 0m06s` and "Stop recording" with the no-call-audio warning; stop → `◯` and a transcript recorded `local`; import → "1 recording waiting for transcription" and its transcript; summarize: consent declined, replace declined, replace then consent declined (flags kept), a summary file picked → the transcript alert. Nothing was sent; the summary file was untouched.
- *Wrong turn:* the first app ran its dialogs on the background thread its actions use; AppKit dialogs must run on the main thread. Each dialog now hops to it (`onMain`).
- *Gap found:* the consent dialog showed only the JSON `reason` ("This call was recorded as private."), which deliberately leaves the destination out; the app now adds "Send it to <cloud_label> anyway?".
- **Formula:** a local-tap install of an archive of HEAD built `libexec/Clara.app` (ad hoc, `io.github.lockemind.clara`); `brew test` passed; cleanup left the owner's packages and trust list unchanged. (A first try failed with `version (nil)`: Homebrew reads the version from the archive's file name.)
- **Real install** (`./install.sh --update`, owner at the Mac): certificate created, app installed in `~/Applications`, signed by "Clara Local Signing", `clara-app-dir` pointing at `~/.local/share/clara`, and opened; later updates signed silently (the "Always Allow" from the first dialog holds).
- *Wrong turn:* the second update re-copied and re-signed the app and restarted it. Two causes: the stamp hashed the built binary, which `swiftc` doesn't reproduce byte for byte (now a hash of the sources, written by `build.sh`); and `codesign -dvv | grep -q` returned failure under `pipefail` when grep stopped early (now captured, then searched). After the fixes two updates in a row installed nothing and the app kept running; a forced stale stamp reinstalled, re-signed silently, and reopened the app.
- *Wrong turn:* the update that replaced the app reopened it while the old copy was still quitting, and `open` failed. Setup now waits up to 5 s for it to exit and retries `open` once.
