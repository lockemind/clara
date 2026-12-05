#!/usr/bin/env bash
# check.sh — every check a change must pass, run before each push (.githooks/pre-push) and
# by contributors before a pull request. The same checks CI runs on release tags, but with the
# installed venv, so it takes about a minute instead of installing 1.8 GB of packages.
set -uo pipefail

repo="$(cd "$(dirname "$0")/.." && pwd)"
py="${CLARA_DATA_DIR:-$HOME/.local/share/clara}/venv/bin/python"
failed=()

step() {  # step NAME COMMAND…: runs it quietly, shows its output only when it fails
  local name="$1" out; shift
  printf '  %-28s' "$name"
  if out=$("$@" 2>&1); then echo "ok"; else echo "FAILED"; printf '%s\n' "$out" | tail -20 | sed 's/^/    /'; failed+=("$name"); fi
}

shells() { local f; for f in clara clara-menu.sh install.sh menubar/build.sh scripts/test-env.sh scripts/lock.sh scripts/check.sh .githooks/*; do bash -n "$f" || return 1; done; }

cd "$repo" || exit 1
echo "Checking $(git rev-parse --short HEAD 2>/dev/null || echo "$repo")"
[[ -x "$py" ]] || { echo "  No Python environment at $py: run ./install.sh first."; exit 1; }
# An empty home, as on a clean machine (CI): a test that leans on the owner's install, config or
# caches fails here instead of only on GitHub.
home=$(mktemp -d); trap 'rm -rf "$home"' EXIT
step "unit tests (empty home)" env HOME="$home" "$py" -m unittest discover tests
step "shell syntax" shells
step "audio helper builds" swiftc -O clara-audio.swift -o "${TMPDIR:-/tmp}/clara-audio-check"
appdir=$(mktemp -d); trap 'rm -rf "$home" "$appdir"' EXIT
step "menu bar app builds" menubar/build.sh "$appdir"
if command -v openspec >/dev/null; then step "openspec validate" openspec validate --all --strict
else printf '  %-28s%s\n' "openspec validate" "skipped: install it with npm i -g @fission-ai/openspec"; fi
if command -v brew >/dev/null; then step "formula style" env HOMEBREW_NO_AUTO_UPDATE=1 brew style Formula/clara.rb; fi

if (( ${#failed[@]} )); then
  echo "Failed: ${failed[*]}. Fix it, or push anyway with: git push --no-verify"
  exit 1
fi
echo "All checks passed."
