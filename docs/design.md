# Receiver Design

## Signal Chain

The receiver implements the paper's short-preamble detector followed by the
canonical gr-ieee802-11 synchronization, FFT, equalization, and MAC decode chain.

```text
PlutoSDR or fc32 file
  -> delay 16 / conjugate / moving-average correlation (48)
  -> normalized energy (48 + 16)
  -> sync_short(threshold, min_plateau)
  -> sync_long(320) with 320-sample delayed branch
  -> stream_to_vector(64)
  -> FFT(64)
  -> frame_equalizer(LS)
  -> decode_mac
  -> parse_mac
  -> Wireshark connector -> pcap
```

The diagnostic flowgraph `src/grc/frontend_detector.grc` stops after the
short-preamble detector so the threshold and plateau behavior can be inspected
without loading gr-ieee802-11 blocks.

## PCAP / Radiotap Output

`gr-foo` is patched at setup time to write correct radiotap metadata into the
capture. The header carries the receiver's configured centre frequency
(`2412 MHz` for channel 1 by default) with 2.4 GHz/OFDM channel flags, derives
the data rate from the PHY `encoding` tag, and stores the PHY `snr` as a signed
`int8` signal value clamped to `[-128, 127]`. The signal field is an
SNR-derived value, not a calibrated RSSI.

## Capture Telemetry and Replay Pacing

The live path attaches a `blocks.probe_rate` branch to the Pluto source. The
probe emits `(name, {rate_now, rate_avg})`; a small embedded
`epy_rate_adapter` extracts `rate_avg` and emits a simple pair, which
`blocks.msg_pair_to_var` stores for a `variable_qtgui_label` shown as **Pluto
input** (rate and estimated drop percentage). The `parse_mac` PDU metadata
`encoding` is read directly by `blocks.meta_to_pair` + `blocks.msg_pair_to_var`
to drive a second QT GUI Label, **Last PHY**, showing the most recent
BPSK/QPSK/QAM16/QAM64 encoding.

When a CLI run stops, it compares the delivered rate against the 20 MSps target
and prints `capture rate ...`; below 98% it warns about dropped samples. It also
prints decoded-frame counts and mean SNR per encoding, which makes QAM16/QAM64
validation explicit. The probe is diagnostic only: it is a sink on a side branch
and does not alter the decode chain or its tags.

The Pluto enumerates as a USB 2.0 device (480 Mbps). A 20 MSps `fc32` stream is
640 Mbps, so the link cannot carry it without dropping samples; typical delivery
is ~3–5 MSps. The telemetry labels make this visible rather than silently
corrupting captures.

Realtime scheduling is enabled in both GRC flowgraphs and available to the CLI
as `--realtime`. It maps to `gr.enable_realtime_scheduling()`; if the process
lacks `CAP_SYS_NICE` the request is reported and capture continues normally.

PCAP timestamps have two modes. Offline IQ replay is sample-derived:
`sync_short` records the absolute input sample index at the short-preamble
start; `sync_long` re-emits it as a `frame_sample` tag at the frame start,
`frame_equalizer` forwards it in its metadata dictionary, and gr-foo converts it
to seconds using the configured sample rate. Because the index comes from the
source stream, gaps skipped while searching do not compress time. The first
frame is anchored to the host wall clock, and later frames advance by sample
offset, so inter-frame spacing matches airtime even when an offline file is
processed faster than real time. Live Pluto captures use host wall-clock
timestamps instead: samples dropped by a saturated USB link are not represented
in the source sample index, so scaling the index would compress time by the drop
ratio. The CLI selects the mode automatically (`--iq` uses sample-derived
timestamps; the live source uses wall clock), and the GRC flowgraph sets
`use_sample_time=False`.

The `--replay-realtime` flag still inserts `blocks.throttle` at the nominal
sample rate. It does not affect timestamps; it is only useful when a run should
take capture duration (for example, feeding another consumer in real time).

## Parameters

| Parameter | Value | Source |
| --- | ---: | --- |
| Sample rate | 20 MSps | 802.11a/g OFDM |
| FFT / CP | 64 / 16 | 802.11a/g OFDM |
| Correlation lag | 16 | short preamble repetition |
| Correlation window | 48 | paper and upstream receiver |
| Energy window | 64 | 48 + 16 |
| Long-sync lookback | 320 | upstream `wifi_rx.grc` |
| Sync threshold | 0.56 | upstream default |
| Minimum plateau | 2 | upstream default |
| Equalizer | LS | configurable 0-3 |

## Modulation Coverage

The upstream decoder supports all eight 802.11g encodings: BPSK 1/2 and 3/4,
QPSK 1/2 and 3/4, QAM16 1/2 and 3/4, and QAM64 2/3 and 3/4. The paper's reported
results are PSK-only; QAM16/QAM64 are beyond the paper and depend more strongly
on the equalizer and SNR. Use `--chan-est 0` (LS), `1` (LMS), `2` (linear
combination), or `3` (STA) when comparing QAM decode reliability.

## Offline Test Vector

`src/python/cdig80211/generate_iq.py` drives the upstream `wifi_phy_hier`
transmitter with deterministic MAC frames. It pads each packet with zeros via
`foo.packet_pad2`, matching `wifi_tx.grc`. The padding is required: back-to-back
frame bursts without idle samples cause the synchronization chain to lose
frames during offline replay.

The generator writes headerless complex float32 (`fc32`). The replay path uses
the same receiver chain as the live Pluto path, replacing only the source block.

## Validation

`scripts/test.sh` runs:

1. Stdlib unit tests for configuration and IQ inspection.
2. Flowgraph contracts and `grcc` compilation.
3. Offline BPSK 1/2 and QPSK 1/2 generation and decode.
4. PCAP creation and header validation.

Live Pluto testing remains a hardware step. Verify streaming at 20 MSps before
trusting live captures; use offline IQ replay for controlled comparisons.
