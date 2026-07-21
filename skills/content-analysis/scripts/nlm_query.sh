#!/usr/bin/env bash
# Query a prepared NotebookLM notebook; never fetch or scrape source material.
set -euo pipefail

if [ "$#" -lt 2 ] || [ "$1" = "-h" ] || [ "$1" = "--help" ]; then
  echo 'Usage: nlm_query.sh <notebook-id> <focused-question>'
  exit 0
fi
command -v nlm >/dev/null 2>&1 || { echo 'Missing dependency: nlm. Install the permitted NotebookLM CLI and run nlm login.' >&2; exit 1; }
script_dir="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
python3 "$script_dir/nlm_grounded_query.py" "$1" "$2"
