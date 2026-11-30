#!/usr/bin/env bash
# Installs Clara, the local call-transcription pipeline. Run from this folder: ./install.sh
set -euo pipefail

[[ "$(uname -s)" == Darwin && "$(uname -m)" == arm64 ]] || { echo "Needs macOS on Apple Silicon."; exit 1; }
command -v brew >/dev/null || { echo "Install Homebrew first: https://brew.sh"; exit 1; }

HERE="$(cd "$(dirname "$0")" && pwd)"
APP_DIR="$HOME/.local/share/clara"
BIN_DIR="$HOME/.local/bin"
CONF_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/clara"

echo "→ Homebrew packages"
brew install ffmpeg python@3.12 switchaudio-osx
brew list --cask blackhole-2ch >/dev/null 2>&1 || brew install --cask blackhole-2ch

echo "→ App files"
mkdir -p "$APP_DIR" "$BIN_DIR" "$CONF_DIR"
cp "$HERE/transcribe.py" "$HERE/record.py" "$HERE/clara_config.py" "$HERE/clara_status.py" "$HERE/clara" "$HERE/clara-menu.sh" "$APP_DIR/"
chmod +x "$APP_DIR/clara" "$APP_DIR/clara-menu.sh"
ln -sf "$APP_DIR/clara" "$BIN_DIR/clara"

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
"$APP_DIR/venv/bin/pip" install --quiet --upgrade pip
"$APP_DIR/venv/bin/pip" install --quiet -r "$HERE/requirements.txt"

# The starter config.toml comes from clara_config.py, so it lists every key with its default.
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

case ":$PATH:" in *":$BIN_DIR:"*) ;; *)
  echo; echo "Add this to your ~/.zshrc:  export PATH=\"\$HOME/.local/bin:\$PATH\"" ;;
esac
echo; echo "Done. Finish the one-time audio setup in README.md, then: clara start \"test\""
