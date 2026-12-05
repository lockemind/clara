#!/usr/bin/env bash
# build.sh DEST — builds DEST/Clara.app, the menu bar app, from menubar/Clara.swift. Ad hoc signed:
# `clara setup` installs it in ~/Applications and signs it with the user's own certificate, so the
# microphone permission survives upgrades (docs/initiatives/2026-12-04-mic-permission-signing.md).
# Used by install.sh, the Homebrew formula, scripts/check.sh and CI.
set -euo pipefail

[[ $# -eq 1 ]] || { echo "usage: $0 DEST" >&2; exit 2; }
here="$(cd "$(dirname "$0")" && pwd)"
app="$1/Clara.app"
version="$(tr -d '[:space:]' <"$here/../VERSION")"

rm -rf "$app.new"
mkdir -p "$app.new/Contents/MacOS" "$app.new/Contents/Resources"
sed "s/VERSION/$version/g" "$here/Info.plist" >"$app.new/Contents/Info.plist"
swiftc -O -parse-as-library "$here/Clara.swift" -o "$app.new/Contents/MacOS/Clara"
# What the app is built from: clara setup compares this, not the binary (swiftc's output differs
# between builds of the same source), to tell whether the installed app needs replacing.
cat "$here/Clara.swift" "$here/Info.plist" "$here/../VERSION" | shasum -a 256 | cut -d' ' -f1 >"$app.new/Contents/Resources/clara-source"
codesign --force -s - "$app.new" 2>/dev/null
# Replaced in one step, so a failed build keeps the previous app.
rm -rf "$app" && mv "$app.new" "$app"
