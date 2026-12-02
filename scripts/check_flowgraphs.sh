#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# shellcheck source=/dev/null
source "$ROOT/environment/env.sh"

OUT="$ROOT/build/grc"
rm -rf "$OUT"
mkdir -p "$OUT"

grcc -o "$OUT" \
  "$ROOT/src/grc/frontend_detector.grc" \
  "$ROOT/src/grc/wifi_rx_pluto_24.grc" \
  "$ROOT/src/grc/wifi_phy_hier.grc"

printf 'flowgraphs_ok\n'
