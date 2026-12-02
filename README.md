```text
    mmmm   mmmmm      mmmmmm      mmmm  
  ##""""#  ##"""##    ""##""    ##""""# 
 ##"       ##    ##     ##     ##       
 ##        ##    ##     ##     ##  mmmm 
 ##m       ##    ##     ##     ##  ""## 
  ##mmmm#  ##mmm##    mm##mm    ##mmm## 
    """"   """""      """"""      """"  
```

# CDIG 802.11g Receiver

Receiver-only IEEE 802.11g ERP-OFDM experiment for an ADALM-Pluto on 2.4 GHz.
The signal chain follows Bloessl et al., "An IEEE 802.11a/g/p OFDM Receiver for
GNU Radio", and the canonical `gr-ieee802-11` reference flowgraphs.

## Scope

- 2.4 GHz 802.11g ERP-OFDM, 20 MSps complex baseband.
- Channels 1-13, default channel 1 (2412 MHz).
- BPSK 1/2 and QPSK 1/2 test traffic.
- Live Pluto reception or offline fc32 replay.
- PCAP output for Wireshark.
- No 5 GHz support: the stock Pluto tunes from 325 MHz to 3.8 GHz.

A mixed 802.11b/g access point will not work. The AP must send pure ERP-OFDM
frames; CCK/DSSS frames are outside this receiver.

## Important Pluto Throughput Caveat

Analog Devices specifies up to 20 MHz instantaneous RF bandwidth for the Pluto,
but also documents a host streaming limit near 4 MSPS without drops. A live
20 MSps capture may therefore contain discontinuities. Validate the live link
before relying on it, and keep the offline IQ path as the controlled experiment.

## Quick Start

```bash
chmod +x environment/setup.sh scripts/*.sh
bash environment/setup.sh
source environment/env.sh

bash scripts/test.sh
bash scripts/generate_test_iq.sh --output data/iq/example.fc32 --duration 0.15
bash scripts/run_rx.sh --iq data/iq/example.fc32 --pcap off --duration 3
```

The offline command should print decoded PDU debug messages and write nothing
when `--pcap off` is used. To capture live traffic:

```bash
bash scripts/run_rx.sh --channel 1 --gain 60 --pcap data/captures/wifi.pcap
```

Then open `data/captures/wifi.pcap` in Wireshark.

## Opening GNU Radio Companion

Use the project launcher so GRC sees the installed `gr-ieee802-11` and `gr-foo`
blocks:

```bash
bash scripts/run_grc.sh
```

or:

```bash
make grc
```

To open a specific flowgraph:

```bash
bash scripts/run_grc.sh src/grc/frontend_detector.grc
```

The receiver flowgraph finds the project root from the working directory,
creates `data/captures/` automatically, and writes the PCAP there. Executing the
generated Python from inside the project also creates the directory.

Do not start GRC from the desktop menu or open `basic_80211a_pluto_rx.grc` for
normal 2.4 GHz work. That root flowgraph is the old 5 GHz paper baseline and is
kept only for comparison.

If you use fish instead of bash, source the fish environment first:

```fish
source environment/env.fish
```

The bash file `environment/env.sh` cannot be sourced by fish.

If GRC shows missing `ieee802_11_*` or `foo_*` blocks, close GRC completely and
relaunch it with `bash scripts/run_grc.sh`. The blocks are installed under
`~/.local/gnuradio-ieee802-11/share/gnuradio/grc/blocks`; they are invisible to a
GRC process that was started without `GRC_BLOCKS_PATH`.

## Technical Documentation

See `docs/block_reference.md` for a block-by-block explanation of the receiver
chain, including GRC and Python equivalents, parameters, and paper limitations.

## Project Layout

```text
environment/setup.sh      Pinned gr-foo/gr-ieee802-11 build and runtime env
scripts/                  Build, test, IQ generation, replay, and live RX
src/grc/                  GNU Radio Companion flowgraphs
src/python/cdig80211/     CLI, configuration, IQ tools, and headless receiver
tests/                    Unit tests and flowgraph contracts
docs/                     Technical design and block reference
notes/                    Course notes and paper-limitation analysis
spectogram/               Diagnostic spectrum flowgraph
data/iq/                  Generated offline captures
data/captures/            PCAP output
```

## Canonical Parameters

- Short-sync correlation lag: 16 samples.
- Correlation window: 48 samples.
- Energy window: 48 + 16 = 64 samples.
- Long-sync lookback: 320 samples.
- FFT: 64 points, cyclic prefix: 16 samples.
- Default sync threshold: 0.56, minimum plateau: 2.
- Equalizer: LS, selectable with `--chan-est`.

## Limitations

See `notes/limitacoes_paper.md` for the course-specific analysis. The main
practical limitations are the paper's fixed receive buffer, missed back-to-back
frames, short-sequence CFO estimation, sinc magnitude assumption, and PSK-only
decoding.

## Original Work

The original course notes and spectrum-analysis flowgraph are preserved under
`notes/` and `spectogram/`. The clean 2.4 GHz receiver is the maintained project;
older exploratory flowgraphs and helper scripts are not included.
