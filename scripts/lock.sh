#!/usr/bin/env bash
# lock.sh — regenerate requirements.lock from requirements.txt: every package at an exact
# version, with hashes, for Python 3.12 on Apple Silicon (the only platform Clara supports).
#
# uv keeps the versions already in requirements.lock while they still satisfy requirements.txt,
# so a run only moves what an edit to requirements.txt forces. The first run seeds the lock from
# the installed venv's pip freeze: the versions real calls already run on.
set -euo pipefail

command -v uv >/dev/null || { echo "Install uv first: brew install uv" >&2; exit 1; }
repo="$(cd "$(dirname "$0")/.." && pwd)"
lock="$repo/requirements.lock"
venv_pip="$HOME/.local/share/clara/venv/bin/pip"

if [[ ! -f "$lock" ]]; then
  [[ -x "$venv_pip" ]] || { echo "No requirements.lock and no installed venv to seed it from: run ./install.sh first" >&2; exit 1; }
  echo "→ Seeding requirements.lock from the installed venv"
  "$venv_pip" freeze --exclude-editable >"$lock"
fi

echo "→ Compiling requirements.lock"
# macOS 14 is the oldest that mlx publishes wheels for; without it uv targets an older macOS and fails.
MACOSX_DEPLOYMENT_TARGET=14.0 uv pip compile "$repo/requirements.txt" -o "$lock" --quiet \
  --python-version 3.12 --python-platform aarch64-apple-darwin --generate-hashes \
  --custom-compile-command "scripts/lock.sh"
echo "Locked $(grep -cE '^[A-Za-z0-9]' "$lock") packages. Install them with: ./install.sh --update"
