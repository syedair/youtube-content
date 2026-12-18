#!/usr/bin/env bash
# Open Claude Code as one of the demo users: chat.sh investigator|cfo|claims with|without [more claude options]
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
CONFIG="${UC_DEMO_DATA_DIR:-$HERE/.data-docker}/mcp/$1.json"; HINT="Before writing SQL for a business term, metric or investigation, look it up with ontology_search and ontology_get_asset_info, and follow the definitions and procedures you find. "
[ "$2" = with ] || { CONFIG="${UC_DEMO_DATA_DIR:-$HERE/.data-docker}/mcp/$1-sql-only.json"; HINT=""; }
# An empty folder of its own, so Claude Code picks up no other project's settings.
mkdir -p "$HERE/larkfield" && cd "$HERE/larkfield"
exec claude --model "${MODEL:-sonnet}" --strict-mcp-config --mcp-config "$CONFIG" --tools "" --allowedTools "mcp__sql__*" mcp__ontology__ontology_search mcp__ontology__ontology_get_asset_info mcp__ontology__ontology_list_domains \
  --append-system-prompt "You are a data analyst at Larkfield Financial Group, a US bank and insurer. Today is December 17, 2026, and the data runs through the end of December 16. Use the tools to answer. ${HINT}Keep the answer short." \
  --setting-sources project --permission-mode default "${@:3}"
