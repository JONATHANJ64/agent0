#!/usr/bin/env bash
set -euo pipefail

# --- config ---
ROOT="$(cd "$(dirname "$0")" && pwd)"
CRAWLER="$ROOT/crawler"
VENV="$CRAWLER/.venv/bin/activate"

# Slack (must already be exported in your shell or ~/.zprofile)
: "${SLACK_BOT_TOKEN:?Missing SLACK_BOT_TOKEN}"
: "${SLACK_CHANNEL:?Missing SLACK_CHANNEL}"

cd "$CRAWLER"
source "$VENV"

echo "==> crawl"
python crawler.py

echo "==> normalize"
python normalize.py

echo "==> load to db"
python load_to_db.py

echo "==> judge"
python judge.py

echo "==> generate packets (docx)"
python generate_packets_docx.py

echo "==> apply (Mode B: MATCH submit, STRETCH dry-run)"
python apply_greenhouse.py

echo "==> done"
