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

  expected_rate=6
  if [[ "$encoding" == "qpsk" ]]; then
    expected_rate=12
  fi

  if command -v tshark >/dev/null 2>&1; then
    fields="$(tshark -r "$PCAP" -c 1 -T fields \
      -e radiotap.datarate -e radiotap.channel.freq \
      -e radiotap.channel.flags.2ghz -e radiotap.channel.flags.ofdm \
      -e radiotap.dbm_antsignal 2>/dev/null || true)"
    IFS=$'\t' read -r rate freq is_2ghz is_ofdm signal <<< "$fields"

    if [[ "$freq" != "2412" ]]; then
      printf 'radiotap_channel_invalid (%s: %s)\n' "$encoding" "$freq" >&2
      exit 1
    fi
    if [[ "$rate" != "$expected_rate" ]]; then
      printf 'radiotap_rate_invalid (%s: %s != %s)\n' \
        "$encoding" "$rate" "$expected_rate" >&2
      exit 1
    fi
    case "$is_2ghz:$is_ofdm" in
      1:1|True:True|1:True|True:1) ;;
      *)
        printf 'radiotap_flags_invalid (%s: 2ghz=%s ofdm=%s)\n' \
          "$encoding" "$is_2ghz" "$is_ofdm" >&2
        exit 1
        ;;
    esac
    if ! [[ "$signal" =~ ^-?[0-9]+$ ]]; then
      printf 'radiotap_signal_missing (%s: %s)\n' "$encoding" "$signal" >&2
      exit 1
    fi
    if (( signal < -128 || signal > 127 )); then
      printf 'radiotap_signal_invalid (%s: %s)\n' "$encoding" "$signal" >&2
      exit 1
    fi
  fi
done

printf 'offline_decode_ok\n'
