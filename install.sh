#!/usr/bin/env bash
# Installs Clara, the local call-transcription pipeline. Run from this folder: ./install.sh
#   ./install.sh --update   only the app files, the audio helper and the version, then whatever
#                           `clara setup --environment` finds missing: the quick way to install edits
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
     "$HERE/clara_providers.py" "$HERE/clara_setup.py" "$HERE/clara" "$HERE/clara-menu.sh" \
     "$HERE/requirements.lock" "$APP_DIR/"
  rm -f "$APP_DIR/requirements.txt"   # what --update compared before the lock
  chmod +x "$APP_DIR/clara" "$APP_DIR/clara-menu.sh"
  ln -sf "$APP_DIR/clara" "$BIN_DIR/clara"

  echo "→ Audio helper (records the call; builds \"Clara Call Output\" for BlackHole)"
  # Built beside the app and moved into place, so a failed build keeps the previous helper.
  swiftc -O "$HERE/clara-audio.swift" -o "$APP_DIR/clara-audio.new"
  mv "$APP_DIR/clara-audio.new" "$APP_DIR/clara-audio"

  echo "→ Menu bar app (clara setup installs it in ~/Applications, signed with your certificate)"
  "$HERE/menubar/build.sh" "$APP_DIR"

  version_line >"$APP_DIR/installed-version"
}

# From a git clone, switch on the repo's hooks (.githooks: checks before each push). Repo-local
# setting; Git never runs a repo's hooks until a clone opts in like this.
use_repo_hooks() {
  git -C "$HERE" rev-parse --git-dir >/dev/null 2>&1 || return 0
  [[ "$(git -C "$HERE" config --get core.hooksPath)" == .githooks ]] && return 0
  git -C "$HERE" config core.hooksPath .githooks && echo "→ Git hooks: .githooks (checks before each push)"
}

if [[ "$UPDATE" == 1 ]]; then
  [[ -x "$APP_DIR/venv/bin/python" && -f "$APP_DIR/clara" ]] \
    || { echo "Clara is not installed yet: run ./install.sh first"; exit 1; }
  install_app_files
  use_repo_hooks
  # The venv, packages, config, models and menu, each only when missing (the same steps a
  # Homebrew install runs through `clara setup`).
  "$APP_DIR/clara" setup --environment
  echo; echo "Updated: $(cat "$APP_DIR/installed-version")"
  exit 0
fi

echo "→ Homebrew packages"
brew install ffmpeg python@3.12
# Calls are recorded through a process tap from macOS 14.2; before that, through BlackHole,
# whose installer asks for the password.
macos_minor=$(sw_vers -productVersion | awk -F. '{ printf "%d%03d", $1, $2 }')
if (( macos_minor < 14002 )); then
  brew list --cask blackhole-2ch >/dev/null 2>&1 || brew install --cask blackhole-2ch
fi

install_app_files
use_repo_hooks
"$APP_DIR/clara" setup --environment

# The summary choice: only in a terminal, and only until one is made. A refused or cancelled
# setup leaves summaries off and doesn't fail the install.
if [[ -f "$CONF_DIR/config.toml" && -t 0 ]]; then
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
