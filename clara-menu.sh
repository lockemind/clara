#!/usr/bin/env bash
# clara-menu — SwiftBar plugin: Clara in the menu bar. Shows whether a call is being
# recorded and starts/stops it; "Start…" asks for the title and summary mode, and
# "Import recordings…" transcribes audio files picked in a file dialog, and "Summarize a call"
# summarises a picked transcript in the background.
# Installed as clara.5s.sh in SwiftBar's plugin folder (re-run every 5 s).
# <swiftbar.hideRunInTerminal>true</swiftbar.hideRunInTerminal>
# <swiftbar.hideDisablePlugin>true</swiftbar.hideDisablePlugin>
set -uo pipefail

# SwiftBar runs plugins with a bare PATH; clara needs brew's tools and claude.
export PATH="/opt/homebrew/bin:$HOME/.local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
# The code is the folder this script really is in (SwiftBar runs it through a link); the venv is
# always in ~/.local/share/clara, as for clara itself.
app="${CLARA_APP_DIR:-$(cd "$(dirname "$(realpath "$0")")" && pwd)}"
py="${CLARA_DATA_DIR:-$HOME/.local/share/clara}/venv/bin/python"
clara="$app/clara"
self="$0"

fail() { osascript -e 'on run a' -e 'display alert "Clara" message (item 1 of a) as critical' -e 'end run' "$1" >/dev/null; }

# Run `clara start` as a one-off launchd job. Launched from here, the recorder would get
# SwiftBar's microphone permission, and SwiftBar can't ask for one: both tracks come out
# as zeros. Under launchd it gets the permission it has when started from a terminal.
start_detached() {
  local label=com.clara.menu.start uid; uid=$(id -u)
  local plist="${TMPDIR:-/tmp}/$label.plist" log="${TMPDIR:-/tmp}/$label.log" a
  rm -f "$plist"; : >"$log"
  plutil -create xml1 "$plist"
  plutil -insert Label -string "$label" "$plist"
  plutil -insert ProgramArguments -array "$plist"
  for a in "$clara" start "$@"; do plutil -insert ProgramArguments -string "$a" -append "$plist"; done
  plutil -insert EnvironmentVariables -dictionary "$plist"
  plutil -insert EnvironmentVariables.PATH -string "$PATH" "$plist"
  [[ -n "${XDG_CONFIG_HOME:-}" ]] && plutil -insert EnvironmentVariables.XDG_CONFIG_HOME -string "$XDG_CONFIG_HOME" "$plist"
  [[ -n "${CLARA_APP_DIR:-}" ]] && plutil -insert EnvironmentVariables.CLARA_APP_DIR -string "$CLARA_APP_DIR" "$plist"
  [[ -n "${CLARA_DATA_DIR:-}" ]] && plutil -insert EnvironmentVariables.CLARA_DATA_DIR -string "$CLARA_DATA_DIR" "$plist"
  plutil -insert RunAtLoad -bool true "$plist"
  plutil -insert AbandonProcessGroup -bool true "$plist"   # the recorder outlives `clara start`
  plutil -insert StandardOutPath -string "$log" "$plist"
  plutil -insert StandardErrorPath -string "$log" "$plist"

  launchctl bootout "gui/$uid/$label" 2>/dev/null
  launchctl bootstrap "gui/$uid" "$plist" || { fail "couldn't start the recorder through launchd"; return; }
  local info code=""
  for _ in $(seq 60); do
    sleep 0.5
    info=$(launchctl print "gui/$uid/$label" 2>/dev/null) || break
    grep -q 'state = running' <<<"$info" && continue
    code=$(sed -nE 's/.*last exit code = ([0-9]+).*/\1/p' <<<"$info"); [[ -n "$code" ]] && break
  done
  launchctl bootout "gui/$uid/$label" 2>/dev/null
  [[ "$code" == 0 ]] || fail "$(cat "$log")"
}

# $1: the summary flag picked in the Start submenu (--cloud, --private or --no-summary)
ask_and_start() {
  local title
  title=$(osascript \
    -e 'text returned of (display dialog "Call title:" default answer "" with title "Clara" buttons {"Cancel", "Start"} default button "Start" cancel button "Cancel")') || return 0   # Cancel
  if [[ -n "$title" ]]; then start_detached "$title" "$1"; else start_detached "$1"; fi
}

# Pick audio files and import them. Run directly, not through launchd: importing needs no
# microphone. `clara import` sends the notification and starts transcription itself.
import_picked() {
  local picked files=() out
  picked=$(osascript -e 'set fs to choose file of type {"public.audio"} with prompt "Recordings to transcribe:" with multiple selections allowed' \
    -e 'set out to ""' -e 'repeat with f in fs' -e 'set out to out & POSIX path of f & linefeed' -e 'end repeat' \
    -e 'return out') || return 0   # Cancel
  while IFS= read -r f; do [[ -n "$f" ]] && files+=("$f"); done <<<"$picked"
  [[ ${#files[@]} -gt 0 ]] || return 0
  out=$("$clara" import "${files[@]}" 2>&1) || fail "$out"
}

# Yes/no dialog with "Cancel" as the default button; true on $2.
confirm() {
  osascript -e 'on run a' -e 'display dialog (item 1 of a) with title "Clara" buttons {"Cancel", item 2 of a} default button "Cancel" cancel button "Cancel"' \
    -e 'end run' "$1" "$2" >/dev/null 2>&1
}

# $1: --cloud or --private. Pick a transcript and summarise it in the background. The checks
# live in `clara summarize`: exit 4 (a summary exists) and 3 (no consent to send it to the cloud slot)
# become dialogs that re-run it with the flag they add, keeping the flags added before.
summarize_picked() {
  local file out rc flags=("$1" --background)
  file=$(osascript -e 'on run a' \
    -e 'POSIX path of (choose file of type {"net.daringfireball.markdown", "public.plain-text"} with prompt "Call to summarize:" default location (POSIX file (item 1 of a)))' \
    -e 'end run' "$CALLS_DIR") || return 0   # Cancel
  while true; do
    rc=0; out=$("$clara" summarize "$file" "${flags[@]}" 2>&1) || rc=$?
    case "$rc" in
      0) return 0 ;;
      4) confirm "$(basename "${file%.md}") already has a summary. Replace it?" Replace || return 0
         flags+=(--overwrite) ;;
      3) confirm "${out%%$'\n'*}" "Send anyway" || return 0   # the first line says why
         flags+=(--allow-cloud) ;;
      *) fail "$out"; return 0 ;;
    esac
  done
}

# CALLS_DIR, SUMMARY and SUMMARY_CLOUD_LABEL (for "Open Calls folder" and the Start and Summarize
# submenus) from the same clara_config.py as clara, which holds the labelling rules. A broken config shows its error, and no actions: every one would fail.
if ! cfg=$("$py" "$app/clara_config.py" --shell 2>&1); then
  echo "⚠"; echo "---"
  sed 's/$/ | size=12/' <<<"${cfg:-clara: could not read the config — is Clara set up? Run: clara setup}"
  exit 0
fi
eval "$cfg"

case "${1:-}" in
  ask)  ask_and_start "${2:-}"; exit ;;
  import) import_picked; exit ;;
  summarize) summarize_picked "${2:-}"; exit ;;
  stop) out=$("$clara" stop 2>&1) || fail "$out"; exit ;;
  open) open "$CALLS_DIR"; exit ;;
esac

status=$("$clara" status 2>&1)
first=${status%%$'\n'*}
case "$first" in
  "● Recording"*) t=${first##*(}; echo "● ${t%)} | color=red"; echo "---"
                  echo "Stop recording | bash=$self param1=stop terminal=false refresh=true" ;;
  "Not recording.") echo "◯"; echo "---"
                  echo "Start"
                  for mode in "cloud --cloud Cloud summary ($SUMMARY_CLOUD_LABEL)" "local --private Private summary (on this Mac)" \
                              "off --no-summary No summary"; do
                    read -r value flag label <<<"$mode"
                    [[ "$value" == "$SUMMARY" ]] && label+=" — default"
                    echo "--${label}… | bash=$self param1=ask param2=$flag terminal=false refresh=true"
                  done ;;
  *)              echo "⚠"; echo "---"
                  echo "Stop and transcribe | bash=$self param1=stop terminal=false refresh=true" ;;
esac
tail -n +2 <<<"$status" | sed 's/^ *//; s/$/ | size=12/'   # warnings, transcription queue
echo "---"
echo "Import recordings… | bash=$self param1=import terminal=false refresh=true"
echo "Summarize a call"
echo "--Cloud summary ($SUMMARY_CLOUD_LABEL)… | bash=$self param1=summarize param2=--cloud terminal=false refresh=true"
echo "--Private summary (on this Mac)… | bash=$self param1=summarize param2=--private terminal=false refresh=true"
echo "Open Calls folder | bash=$self param1=open terminal=false"
