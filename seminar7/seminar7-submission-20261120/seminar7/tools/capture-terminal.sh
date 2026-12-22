#!/bin/zsh -f
set -eu

name=${1:?Usage: capture-terminal.sh name script-path}
check_script=${2:?Usage: capture-terminal.sh name script-path}
seminar_dir=${0:A:h:h}
screenshots="$seminar_dir/evidence/screenshots"
outputs="$seminar_dir/evidence/command-output"
mkdir -p "$screenshots" "$outputs"

tab_ref=$(/usr/bin/osascript -e 'tell application "Terminal" to do script "clear"')
window_id=${tab_ref##* }
/usr/bin/osascript -e "tell application \"Terminal\" to set number of rows of (first window whose id is $window_id) to 42" >/dev/null 2>&1 || true
/usr/bin/osascript -e "tell application \"Terminal\" to set number of columns of (first window whose id is $window_id) to 130" >/dev/null 2>&1 || true
/usr/bin/osascript -e "tell application \"Terminal\" to do script \"/bin/zsh -f $check_script\" in (first window whose id is $window_id)" >/dev/null

for ((attempt=1; attempt<=120; attempt++)); do
  terminal_text=$(/usr/bin/osascript -e "tell application \"Terminal\" to get contents of selected tab of (first window whose id is $window_id)" 2>/dev/null || true)
  if [[ "$terminal_text" == *"ПРОВЕРКА ЗАВЕРШЕНА"* ]]; then
    printf '%s\n' "$terminal_text" > "$outputs/$name.txt"
    /usr/sbin/screencapture -x -o -l"$window_id" "$screenshots/$name.png"
    printf 'Saved Terminal screenshot %s and transcript %s\n' "$screenshots/$name.png" "$outputs/$name.txt"
    exit 0
  fi
  sleep 1
done

printf '%s\n' "$terminal_text" > "$outputs/$name-incomplete.txt"
printf 'Timed out waiting for check to finish in Terminal window %s\n' "$window_id" >&2
exit 1
