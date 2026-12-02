#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# shellcheck source=/dev/null
source "$ROOT/environment/env.sh"

IQ="${TMPDIR:-/tmp}/cdig_offline_test.fc32"
PCAP="${TMPDIR:-/tmp}/cdig_offline_test.pcap"
LOG="${TMPDIR:-/tmp}/cdig_offline_test.log"
trap 'rm -f "$IQ" "$PCAP" "$LOG"' EXIT

for encoding in bpsk qpsk; do
  "$ROOT/scripts/generate_test_iq.sh" \
    --output "$IQ" \
    --duration 0.15 \
    --encoding "$encoding" \
    --pdu-length 500 \
    --interval-ms 40 \
    >/dev/null

  "$ROOT/scripts/run_rx.sh" \
    --iq "$IQ" \
    --pcap "$PCAP" \
    --duration 3 \
    >"$LOG" 2>&1

  if ! grep -q 'address 1 \. 42:42:42:42:42:42' "$LOG"; then
    printf 'offline_decode_failed (%s)\n' "$encoding" >&2
    tail -80 "$LOG" >&2
    exit 1
  fi

  if [[ ! -s "$PCAP" ]]; then
    printf 'pcap_output_missing (%s)\n' "$encoding" >&2
    exit 1
  fi

  case "$(od -An -tx1 -N4 "$PCAP" | tr -d ' ')" in
    d4c3b2a1|a1b2c3d4) ;;
    *)
      printf 'pcap_header_invalid (%s)\n' "$encoding" >&2
      exit 1
      ;;
  esac
done

printf 'offline_decode_ok\n'
