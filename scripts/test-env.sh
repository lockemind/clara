#!/usr/bin/env bash
# test-env.sh DIR — a throwaway Clara for end-to-end checks of the repo's files, without
# installing them or touching ~/Calls and ~/.config/clara (CLAUDE.md, "Testing").
#
# Makes DIR/app (symlinks to the repo's files, the installed venv, clara-audio built from the
# repo), DIR/xdg/clara/config.toml (a copy of your config with CALLS_DIR = DIR/calls,
# SUMMARY = "off" and KEEP_AUDIO = true) and DIR/env, which sets CLARA_APP_DIR and XDG_CONFIG_HOME:
#
#   scripts/test-env.sh /tmp/clara-test && source /tmp/clara-test/env && "$CLARA_APP_DIR/clara" doctor
set -euo pipefail

[[ $# -eq 1 ]] || { echo "usage: $0 DIR" >&2; exit 2; }
repo="$(cd "$(dirname "$0")/.." && pwd)"
dir="$(mkdir -p "$1" && cd "$1" && pwd)"
conf="${XDG_CONFIG_HOME:-$HOME/.config}/clara/config.toml"

mkdir -p "$dir/app" "$dir/xdg/clara" "$dir/calls"
for f in clara clara-menu.sh record.py transcribe.py clara_config.py clara_status.py clara_providers.py clara_setup.py; do
  ln -sf "$repo/$f" "$dir/app/$f"
done
ln -sfn "$HOME/.local/share/clara/venv" "$dir/app/venv"
swiftc -O "$repo/clara-audio.swift" -o "$dir/app/clara-audio"

# Your settings, minus the keys that would reach real data or send a transcript off the Mac.
{
  [[ -f "$conf" ]] && grep -vE '^[[:space:]]*(CALLS_DIR|SUMMARY|KEEP_AUDIO)[[:space:]]*=' "$conf"
  printf 'CALLS_DIR = "%s"\nSUMMARY = "off"\nKEEP_AUDIO = true\n' "$dir/calls"
} >"$dir/xdg/clara/config.toml"

printf 'export CLARA_APP_DIR=%q XDG_CONFIG_HOME=%q\n' "$dir/app" "$dir/xdg" >"$dir/env"
echo "Ready: source $dir/env, then run \"\$CLARA_APP_DIR/clara\" …  (sessions land in $dir/calls)"
