#!/usr/bin/env bash
# Verify NotebookLM, required before Meno can analyse or teach a new course.
set -euo pipefail

if [ "${1:-}" = "-h" ] || [ "${1:-}" = "--help" ]; then
  cat <<'EOF'
Usage: scripts/check_setup.sh

Checks the NotebookLM CLI and authentication required by Meno.
EOF
  exit 0
fi

if ! command -v nlm >/dev/null 2>&1; then
  cat >&2 <<'EOF'
NotebookLM mode requires the `nlm` CLI, but it is not installed.
Install it before asking Meno to analyse an existing NotebookLM notebook.

Recommended:
  uv tool install "notebooklm-mcp-cli==0.8.3"

Alternatives:
  pipx install "notebooklm-mcp-cli==0.8.3"
  pip install "notebooklm-mcp-cli==0.8.3"

Then authenticate with:
  nlm login
EOF
  exit 1
fi

echo "[notebooklm] $(nlm --version | head -n 1)"
if ! nlm login --check; then
  cat >&2 <<'EOF'
NotebookLM CLI is installed, but authentication is unavailable or expired.
Run `nlm login`, finish the browser login, then rerun this check.
EOF
  exit 1
fi
echo "[notebooklm] authentication is ready"

echo "Meno setup check passed."
