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
cp "$HERE/transcribe.py" "$HERE/record.py" "$HERE/clara" "$HERE/clara-menu.sh" "$APP_DIR/"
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

if [[ ! -f "$CONF_DIR/config" ]]; then
  cat >"$CONF_DIR/config" <<'EOF'
# clara config (bash syntax)
CALLS_DIR="$HOME/Calls"
MIC_DEVICE="default"            # or an exact name from: clara devices
CAPTURE_DEVICE="BlackHole 2ch"
CALL_OUTPUT="Calls Output"      # the Multi-Output Device you create in Audio MIDI Setup
SWITCH_OUTPUT=1
MODEL="mlx-community/whisper-large-v3-mlx"
LANGS="en,pt"
PROMPT=""                       # names and jargon to expect, e.g. "Acme, Kubernetes, onboarding portal"
KEEP_AUDIO=0
SILENCE_CHECK_SECONDS=30        # warn if a track is still silent by then (0 = off)
DIARIZE=1                       # tell the remote speakers apart (needs the speaker model, see README)
SUMMARY="cloud"                 # summary after each call: cloud (Claude), local (private, on this Mac) or off
SUMMARY_MODEL="claude-opus-5-5"
SUMMARY_CLAUDE_CONFIG_DIR=""    # Claude account for summaries, e.g. "$HOME/.claude-work" ("" = claude's default)
EOF
fi

echo "→ Downloading the Whisper model (~3 GB, one time only — after this everything runs offline)"
"$APP_DIR/venv/bin/python" "$APP_DIR/transcribe.py" --warmup \
  || echo "  (Transcription works without it; speakers on the call are then all \"Others\".)"

case ":$PATH:" in *":$BIN_DIR:"*) ;; *)
  echo; echo "Add this to your ~/.zshrc:  export PATH=\"\$HOME/.local/bin:\$PATH\"" ;;
esac
echo; echo "Done. Finish the one-time audio setup in README.md, then: clara start \"test\""
