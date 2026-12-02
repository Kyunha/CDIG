#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PYTHON="${PYTHON_BIN:-python3}"

PYTHONPATH="$ROOT/src/python${PYTHONPATH:+:$PYTHONPATH}" \
  "$PYTHON" -m unittest discover -s "$ROOT/tests" -v

if [[ -f "$ROOT/environment/env.sh" ]]; then
  "$ROOT/scripts/check_flowgraphs.sh"
  if [[ "${CDIG_SKIP_OFFLINE:-0}" != "1" ]]; then
    "$ROOT/scripts/test_offline.sh"
  fi
else
  printf 'Skipping GNU Radio checks: run environment/setup.sh first\n'
fi
