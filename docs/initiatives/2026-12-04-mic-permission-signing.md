# Microphone permission for a home-built app

**Status:** done (decides how phase 4's menu-bar app is signed)

## Problem

Phase 4 of [the release plan](2026-11-20-public-release-path.md) replaces the SwiftBar plugin with a native menu-bar app, built from source by Homebrew. macOS ties the microphone permission to an app's code signature. A locally built app is ad hoc signed, with no stable identity, so the plan expected every rebuild (every `brew upgrade`) to lose the permission, and suggested a self-signed certificate as the fix, untested. The plan's phase 4 also asked whether the app's permission covers a recorder it starts, which would retire the launchd workaround the SwiftBar plugin needs.

## Findings

A probe app built like the formula would build the menu app (`swiftc`, a hand-made `.app` with `LSUIElement` and `NSMicrophoneUsageDescription`, bundle id `com.clara.micprobe`), launched through LaunchServices (`open`). It asks for the microphone, records 2 s with `AVAudioEngine`, then starts Clara's Python (`~/.local/share/clara/venv/bin/python`) as a child recording 2 s with `sounddevice`, and logs the permission state and the share of non-zero samples. The owner clicked the prompts.

| Run | Signing | State at start | Prompt | App recording | Child recording |
|---|---|---|---|---|---|
| 1 | ad hoc, first build | not determined | yes | 99 % non-zero | 100 % |
| 2 | ad hoc, rebuilt (new binary) | **not determined** | **yes, again** | 99 % | 100 % |
| 3 | self-signed certificate, first build | not determined | yes | 56 % | 100 % |
| 4 | same certificate, rebuilt | **authorized** | **no** | 99 % | 100 % |

- **Ad hoc signing loses the grant on every rebuild**, as expected: macOS forgot the permission and asked again. With Homebrew building from source, every upgrade would ask; a user who missed or denied the prompt would record silence.
- **A self-signed certificate keeps the grant across rebuilds.** The certificate (`CN=Clara Local Signing`, code-signing key usage) is *not trusted* by macOS (`CSSMERR_TP_NOT_TRUSTED`, "0 valid identities"), and `codesign` signs with it anyway; no admin trust step was needed.
- **Using the certificate's private key asks for the login keychain password until it is answered "Always Allow".** The owner answered "Allow" in the first rounds, and every signing asked again, even though the key was imported with access for `codesign` (`-T /usr/bin/codesign`). In a second round (a fresh certificate, 2026-12-05): signing 1, answered "Allow", 9 s; signing 2, answered "Always Allow", 10 s; signing 3 straight after, **0 s, no dialog**. So one "Always Allow" ends it for good. An unanswered dialog makes `codesign` fail with `errSecInternalComponent` after about 10 minutes (seen twice while the owner was away).
- **A child process gets the app's grant.** In every run, Clara's Python recorder started by the app recorded real audio, with no prompt of its own: macOS attributes a child's microphone use to the responsible app. So the menu app can start the recorder directly, and the launchd workaround (needed because SwiftBar can't hold a microphone grant) can go. Checked with the app launched by `open`; a login item launches the same way.
- Run 3's own recording was 56 % non-zero against about 99 % elsewhere, most likely zeros while the input started; the child's was 100 %. Not a permission effect.

### Wrong turns

- `tccutil reset Microphone com.clara.micprobe` failed with "No such bundle identifier" before and after registering the app with `lsregister`; the test app's entry may stay listed in System Settings → Privacy & Security → Microphone until removed there. Resetting the whole Microphone list would have worked but would also reset the owner's other apps, so it wasn't done.

## Changes

None to Clara. The probe, its build script and the certificate config stayed in the session scratchpad; the certificate was deleted from the login keychain afterwards, and the probe app removed.

## Verification

The table above, from the probe's log; prompts confirmed by the owner (two microphone prompts for runs 1 and 2, then for the certificate builds one microphone prompt and one keychain password prompt per signing). After cleanup, `security find-identity -p codesigning` lists no "Clara Local Signing" identity.

## Follow-ups

- **Phase 4 design:** the formula builds the menu app; `clara setup` creates a per-user self-signed code-signing certificate once (in the login keychain, `codesign`-only access) and signs the app with it, so upgrades keep the microphone permission. The first signing shows one keychain dialog: `clara setup` must say to type the password and choose **"Always Allow"** (an "Allow" brings the dialog back at the next upgrade), run the signing in the foreground with a timeout well under `codesign`'s ten minutes, and explain a timeout. After that, upgrades sign silently. The app starts the recorder directly; the launchd workaround goes.
- Not tested: `security set-key-partition-list` (a terminal password prompt instead of the dialog), and whether a login item launch behaves like `open` (expected).
- Remove "ClaraMicProbe" from System Settings → Microphone if it's listed.
