#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# shellcheck source=/dev/null
source "$ROOT/environment/env.sh"

DEFAULT_FLOW="$ROOT/src/grc/wifi_rx_pluto_24.grc"
FLOW="$DEFAULT_FLOW"

usage() {
  cat <<'EOF'
Usage: bash scripts/run_grc.sh [FLOWGRAPH]

Launch GNU Radio Companion with the CDIG gr-ieee802-11 environment loaded.

Arguments:
  FLOWGRAPH   Optional .grc file. Defaults to src/grc/wifi_rx_pluto_24.grc.

Examples:
  bash scripts/run_grc.sh
  bash scripts/run_grc.sh src/grc/frontend_detector.grc
EOF
}

if [[ "${1:-}" == "-h" || "${1:-}" == "--help" ]]; then
  usage
  exit 0
fi

if [[ $# -gt 1 ]]; then
  usage >&2
  exit 2
fi

if [[ $# -eq 1 ]]; then
  FLOW="$1"
fi

if [[ "$FLOW" != /* ]]; then
  FLOW="$ROOT/$FLOW"
fi

if [[ ! -f "$FLOW" ]]; then
  printf 'Flowgraph not found: %s\n' "$FLOW" >&2
  exit 1
fi

mkdir -p "$ROOT/data/captures"

if [[ -z "${GRC_BLOCKS_PATH:-}" ]]; then
  printf 'GRC_BLOCKS_PATH is not set. Source environment/env.sh or rerun environment/setup.sh.\n' >&2
  exit 1
fi

found_blocks=0
IFS=':' read -r -a grc_paths <<< "$GRC_BLOCKS_PATH"
for p in "${grc_paths[@]}"; do
  if [[ -d "$p" ]] && compgen -G "$p/ieee802_11_*.block.yml" > /dev/null; then
    found_blocks=1
    break
  fi
done

if [[ "$found_blocks" -ne 1 ]]; then
  printf 'Missing ieee802_11 GRC blocks. Checked GRC_BLOCKS_PATH:\n%s\n' "$GRC_BLOCKS_PATH" >&2
  printf 'Run: bash environment/setup.sh\n' >&2
  exit 1
fi

printf 'Launching GNU Radio Companion with %s\n' "$FLOW"
exec "$GRC_BIN" "$FLOW"
