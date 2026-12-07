```
    mmmm   mmmmm      mmmmmm      mmmm  
  ##""""#  ##"""##    ""##""    ##""""# 
 ##"       ##    ##     ##     ##       
 ##        ##    ##     ##     ##  mmmm 
 ##m       ##    ##     ##     ##  ""## 
  ##mmmm#  ##mmm##    mm##mm    ##mmm## 
    """"   """""      """"""      """"  
```

# 802.11g Receiver

IEEE 802.11g ERP-OFDM receiver for ADALM-Pluto on 2.4 GHz, built with GNU Radio and `gr-ieee802-11`.

## Scope

* **Standard:** 2.4 GHz IEEE 802.11g ERP-OFDM only (does not decode 802.11b CCK/DSSS or 5 GHz).
* **Band & Rate:** Channels 1–13 (default: Ch 1 / 2412 MHz) at 20 MSps (`fc32`).
* **Modulations:** BPSK 1/2 and QPSK 1/2.
* **I/O:** Live ADALM-Pluto input or offline `fc32` replay; outputs console PDU logs and Wireshark PCAP files (`data/captures/wifi.pcap`). PCAP frames carry a radiotap header with the configured channel frequency (2.4 GHz/OFDM flags) and an SNR-derived signal value (not a calibrated RSSI). PCAP timestamps come from the PHY sample index, so inter-frame spacing stays correct during fast offline replay.

*Note: Streaming 20 MSps over USB on the ADALM-Pluto can drop samples (host limit is ~4 MSps). Use offline `fc32` replay for repeatable tests.*

## Quick Start

### Setup & Offline Test

```bash
chmod +x environment/setup.sh scripts/*.sh
bash environment/setup.sh
source environment/env.sh # Use `source environment/env.fish` for fish

bash scripts/test.sh
bash scripts/generate_test_iq.sh --output data/iq/example.fc32 --duration 0.15
bash scripts/run_rx.sh --iq data/iq/example.fc32 --pcap off --duration 3
```

PCAP timestamps are derived from each frame's absolute sample index, so
inter-frame spacing reflects airtime even when a file is replayed as fast as
the host can process it. Add `--replay-realtime` to pace playback at 20 MSps
when you want the run itself to take capture duration:

```bash
bash scripts/run_rx.sh --iq data/iq/example.fc32 --pcap data/captures/wifi.pcap --replay-realtime
```

### Live Capture

```bash
bash scripts/run_rx.sh --channel 1 --gain 60 --pcap data/captures/wifi.pcap --duration 30 --realtime
```

Omit `--duration` to run until `Ctrl+C`. `--realtime` requests RT scheduling and
may warn if the process lacks `CAP_SYS_NICE`; the GRC flowgraph enables it by
default.

At the end of a live run the receiver reports the delivered capture rate. If it
falls below 98% of 20 MSps it warns that samples are being dropped, which is the
usual cause of missed frames over USB. Prefer a USB 3 port and a short cable,
or fall back to offline `fc32` replay. Use `src/grc/frontend_detector.grc` to
check gain/tuning/threshold first, and open `data/captures/wifi.pcap` only after
stopping the receiver (the GRC sink overwrites it on each run).

## GNU Radio Companion

Launch GRC through the project wrapper so custom `gr-ieee802-11` and `gr-foo` blocks are detected:

```bash
bash scripts/run_grc.sh
bash scripts/run_grc.sh src/grc/frontend_detector.grc
```

The first command opens the default receiver; `make grc` is equivalent.

## Repository Structure

* `environment/` — Dependency build and environment setup scripts.
* `scripts/` — Runners for testing, IQ generation, replay, and live capture.
* `src/grc/` — GNU Radio Companion flowgraphs.
* `src/python/cdig80211/` — Headless Python receiver, CLI, and config.
* `tests/` — Unit and flowgraph tests.
* `docs/` — Block-by-block technical reference (`docs/block_reference.md`).
* `notes/` — Paper limitations and weekly course notes.
* `data/` — Offline IQ files (`iq/`) and PCAP captures (`captures/`).

*(Note: `spectogram/` contains an early standalone spectrum-viewer exercise separate from the main receiver.)*

## Default Parameters

* **Short-sync lag / window:** 16 / 48 samples
* **Energy window:** 64 samples
* **Long-sync lookback:** 320 samples
* **FFT / Cyclic Prefix:** 64 / 16 samples
* **Sync threshold / plateau:** `0.56` / `2` samples
* **Equalizer:** Least Squares (`--chan-est`)

## Limitations

See `notes/limitacoes_paper.md` for the course-specific analysis. The main
practical limitations are the paper's fixed receive buffer, missed back-to-back
frames, short-sequence CFO estimation, sinc magnitude assumption, and PSK-only
decoding.
