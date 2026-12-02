#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# shellcheck source=/dev/null
source "$ROOT/environment/env.sh"

PYTHONPATH="$ROOT/src/python${PYTHONPATH:+:$PYTHONPATH}" \
  "$PYTHON_BIN" -m cdig80211.cli inspect "$@"
