#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# shellcheck source=/dev/null
source "$ROOT/environment/env.sh"

mkdir -p "$ROOT/src/python/cdig80211/generated"
grcc -o "$ROOT/src/python/cdig80211/generated" "$ROOT/src/grc/wifi_phy_hier.grc"
printf 'generated_ok\n'
