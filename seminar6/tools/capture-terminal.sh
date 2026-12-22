#!/usr/bin/env bash
set -euo pipefail

name=${1:?Usage: capture-terminal.sh name [Terminal-window-id]}
case "$name" in
  *[!a-zA-Z0-9_-]*|'') echo "Use letters, digits, _ or - in the name" >&2; exit 2 ;;
esac

project_dir=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
screenshots="$project_dir/seminar6/evidence/screenshots"
outputs="$project_dir/seminar6/evidence/command-output"
mkdir -p "$screenshots" "$outputs"
window_id=${2:-$(/usr/bin/osascript -e 'tell application "Terminal" to get id of front window')}
case "$window_id" in
  *[!0-9]*|'') echo "Terminal window id must be numeric" >&2; exit 2 ;;
esac
/usr/sbin/screencapture -x -l"$window_id" "$screenshots/$name.png"
/usr/bin/osascript -e "tell application \"Terminal\" to get contents of selected tab of (first window whose id is $window_id)" > "$outputs/$name-terminal-export.txt"
printf 'Saved screenshot %s and Terminal text %s\n' "$screenshots/$name.png" "$outputs/$name-terminal-export.txt"
