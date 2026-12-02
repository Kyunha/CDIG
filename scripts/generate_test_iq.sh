#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# shellcheck source=/dev/null
source "$ROOT/environment/env.sh"

if [[ ! -f "$ROOT/src/python/cdig80211/generated/wifi_phy_hier.py" ]]; then
  "$ROOT/scripts/build_generated.sh"
fi

mkdir -p "$ROOT/data/iq" "$ROOT/data/captures"
PYTHONPATH="$ROOT/src/python${PYTHONPATH:+:$PYTHONPATH}" \
  "$PYTHON_BIN" -m cdig80211.cli generate-iq "$@"
