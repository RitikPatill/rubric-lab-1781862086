#!/usr/bin/env bash
set -euo pipefail

# Load key from apps/api/.env if not already in environment
if [[ -z "${ANTHROPIC_API_KEY:-}" ]]; then
  if [[ -f "apps/api/.env" ]]; then
    set -a; source apps/api/.env; set +a
  else
    echo "Error: ANTHROPIC_API_KEY is not set."
    echo "  cp apps/api/.env.example apps/api/.env  # then fill in your key"
    exit 1
  fi
fi

echo "=== RubricLab Demo ==="
echo ""
echo "Installing Python dependencies..."
pip install -r apps/api/requirements.txt -q

echo "Running eval suites..."
echo ""
python apps/api/run_demo.py

echo ""
echo "Results stored in apps/api/rubriclab.db"
echo "Exported snapshot at docs/sample.db"
