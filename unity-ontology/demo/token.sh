#!/usr/bin/env bash
# Copy a sign-in token to the clipboard: token.sh admin|investigator|cfo|claims. Never prints it. Tokens last 24 hours.
set -euo pipefail
cd "$(dirname "$0")"; source ./env.sh
case "${1:-}" in admin|investigator|cfo|claims) ;; *) echo "usage: token.sh admin|investigator|cfo|claims" >&2; exit 2 ;; esac
for copy in pbcopy wl-copy "xclip -selection clipboard" clip.exe; do
  command -v "${copy%% *}" >/dev/null && $copy <"$UC_DEMO_DATA_DIR/$1.token" && echo "$1 token copied. Paste it at http://localhost:${UI_PORT:-5173}/login" && exit
done
echo "No clipboard tool found. The token is in $UC_DEMO_DATA_DIR/$1.token" >&2; exit 1
