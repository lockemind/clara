#!/usr/bin/env bash
# Installs Clara, the local call-transcription pipeline. Run from this folder: ./install.sh
#   ./install.sh --update   only the app files, the audio helper and the version (and the Python
#                           packages if requirements.lock changed): the quick way to install edits
set -euo pipefail

UPDATE=0
case "${1:-}" in
  "") ;;
  --update) UPDATE=1 ;;
  *) echo "usage: ./install.sh [--update]" >&2; exit 2 ;;
esac

[[ "$(uname -s)" == Darwin && "$(uname -m)" == arm64 ]] || { echo "Needs macOS on Apple Silicon."; exit 1; }
[[ "$UPDATE" == 1 ]] || command -v brew >/dev/null || { echo "Install Homebrew first: https://brew.sh"; exit 1; }
# The audio helper is built from source, so nothing is copied until it can be.
command -v swiftc >/dev/null || { echo "Install the Command Line Tools first: xcode-select --install"; exit 1; }

HERE="$(cd "$(dirname "$0")" && pwd)"
APP_DIR="$HOME/.local/share/clara"
BIN_DIR="$HOME/.local/bin"
CONF_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/clara"

# What `clara --version` prints: the release, the commit installed from, and when.
version_line() {
  local commit
  if commit=$(git -C "$HERE" rev-parse --short HEAD 2>/dev/null); then
    [[ -z "$(git -C "$HERE" status --porcelain 2>/dev/null)" ]] || commit+=" + uncommitted changes"
  else
    commit="not from a git checkout"
  fi
  printf 'clara %s (%s, installed %s)\n' "$(tr -d '[:space:]' <"$HERE/VERSION")" "$commit" "$(date +%F)"
}

# The step both installs share, so the full install and --update can't drift apart.
install_app_files() {
  echo "→ App files"
  mkdir -p "$APP_DIR" "$BIN_DIR"
  cp "$HERE/transcribe.py" "$HERE/record.py" "$HERE/clara_config.py" "$HERE/clara_status.py" \
     "$HERE/clara_providers.py" "$HERE/clara_setup.py" "$HERE/clara" "$HERE/clara-menu.sh" "$APP_DIR/"
  chmod +x "$APP_DIR/clara" "$APP_DIR/clara-menu.sh"
  ln -sf "$APP_DIR/clara" "$BIN_DIR/clara"

  echo "→ Audio helper (builds \"Clara Call Output\" during a call)"
  # Built beside the app and moved into place, so a failed build keeps the previous helper.
  swiftc -O "$HERE/clara-audio.swift" -o "$APP_DIR/clara-audio.new"
  mv "$APP_DIR/clara-audio.new" "$APP_DIR/clara-audio"

  version_line >"$APP_DIR/installed-version"
}

# Every Python package at its locked version, checked by hash (requirements.lock, made by
# scripts/lock.sh). --no-deps: the lock already lists everything, so pip resolves nothing.
# The copy saved beside the venv tells --update whether the lock changed.
install_packages() {
  "$APP_DIR/venv/bin/pip" install --quiet --upgrade pip
  "$APP_DIR/venv/bin/pip" install --quiet --require-hashes --no-deps -r "$HERE/requirements.lock"
  "$APP_DIR/venv/bin/pip" check
  cp "$HERE/requirements.lock" "$APP_DIR/requirements.lock"
  rm -f "$APP_DIR/requirements.txt"   # what --update compared before the lock
}

if [[ "$UPDATE" == 1 ]]; then
  [[ -x "$APP_DIR/venv/bin/python" && -f "$APP_DIR/clara" ]] \
    || { echo "Clara is not installed yet: run ./install.sh first"; exit 1; }
  install_app_files
  if cmp -s "$HERE/requirements.lock" "$APP_DIR/requirements.lock"; then
    echo "→ Python packages unchanged"
  else
    echo "→ Python packages (requirements.lock changed)"
    install_packages
  fi
  echo; echo "Updated: $(cat "$APP_DIR/installed-version")"
  exit 0
fi

echo "→ Homebrew packages"
brew install ffmpeg python@3.12
brew list --cask blackhole-2ch >/dev/null 2>&1 || brew install --cask blackhole-2ch

mkdir -p "$CONF_DIR"
install_app_files

if [[ -d /Applications/SwiftBar.app || -d "$HOME/Applications/SwiftBar.app" ]]; then
  echo "→ Menu bar (SwiftBar)"
  PLUGINS=$(defaults read com.ameba.SwiftBar PluginDirectory 2>/dev/null || echo "$APP_DIR/menubar")
  mkdir -p "$PLUGINS"
  ln -sf "$APP_DIR/clara-menu.sh" "$PLUGINS/clara.5s.sh"
  defaults write com.ameba.SwiftBar PluginDirectory "$PLUGINS"
fi

echo "→ Python environment"
PY="$(brew --prefix python@3.12)/bin/python3.12"
[[ -d "$APP_DIR/venv" ]] || "$PY" -m venv "$APP_DIR/venv"
install_packages

# The starter config.toml comes from clara_config.py, so it lists every key with its default,
# SUMMARY commented out: no summary is chosen until clara setup (below) or the user sets it.
# An old bash config is never converted or touched: the settings are moved by hand (README, "Config").
OLD_CONFIG=0
if [[ ! -f "$CONF_DIR/config.toml" ]]; then
  if [[ -f "$CONF_DIR/config" ]]; then
    OLD_CONFIG=1
    echo "→ Config: $CONF_DIR/config is no longer read. Write your settings as TOML in"
    echo "  $CONF_DIR/config.toml (README, \"Config\"), then run ./install.sh again."
  else
    "$APP_DIR/venv/bin/python" "$APP_DIR/clara_config.py" --template >"$CONF_DIR/config.toml"
  fi
fi

if [[ "$OLD_CONFIG" == 1 ]]; then
  echo "→ Skipping the model download until config.toml exists"
else
  echo "→ Downloading the Whisper model (~3 GB, one time only — after this everything runs offline)"
  "$APP_DIR/venv/bin/python" "$APP_DIR/transcribe.py" --warmup \
    || echo "  (Transcription works without it; speakers on the call are then all \"Others\".)"
fi

# The summary choice: only in a terminal, and only until one is made. A refused or cancelled
# setup leaves summaries off and doesn't fail the install.
if [[ "$OLD_CONFIG" == 0 && -t 0 ]]; then
  CHOSEN=$("$APP_DIR/venv/bin/python" "$APP_DIR/clara_config.py" --shell 2>/dev/null | sed -n 's/^SUMMARY_CHOSEN=//p')
  if [[ "$CHOSEN" == false ]]; then
    echo "→ Summaries"
    "$APP_DIR/clara" setup || echo "  Summaries stay off; choose later with: clara setup"
  fi
fi

case ":$PATH:" in *":$BIN_DIR:"*) ;; *)
  echo; echo "Add this to your ~/.zshrc:  export PATH=\"\$HOME/.local/bin:\$PATH\"" ;;
esac
echo; echo "Done. Finish the one-time audio setup in README.md, then: clara start \"test\""
