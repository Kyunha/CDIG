"""Generate a deterministic 802.11g IQ capture with the upstream PHY block."""

from __future__ import annotations

import time
from pathlib import Path

from .config import ReceiverConfig

try:
    from .generated.wifi_phy_hier import wifi_phy_hier
except ImportError as exc:  # pragma: no cover - depends on the GNU Radio build
    raise SystemExit(
        "generated/wifi_phy_hier.py is missing; run scripts/build_generated.sh first"
    ) from exc


SRC_MAC = (0x23, 0x23, 0x23, 0x23, 0x23, 0x23)
DST_MAC = (0x42, 0x42, 0x42, 0x42, 0x42, 0x42)
BSS_MAC = (0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF)


def generate_iq(
    output: str | Path,
    config: ReceiverConfig,
    *,
    pdu_length: int = 500,
    interval_ms: int = 40,
    duration_s: float = 0.15,
    noise_voltage: float = 0.0,
    frequency_offset_hz: float = 0.0,
    seed: int = 0,
    encoding: str = "bpsk",
) -> Path:
    """Write a short fc32 capture containing BPSK 1/2 frames.

    This uses the upstream gr-ieee802-11 transmitter path as a test vector
    source. The capture is deterministic when noise_voltage is zero and the
    same GNU Radio/gr-ieee802-11 versions are used.
    """
    config.validate()
    if pdu_length <= 0:
        raise ValueError("pdu_length must be positive")
    if interval_ms <= 0:
        raise ValueError("interval_ms must be positive")
    if duration_s <= 0:
        raise ValueError("duration_s must be positive")

    from gnuradio import blocks, channels, gr
    import foo
    import ieee802_11
    import pmt

    encodings = {
        "bpsk": ieee802_11.BPSK_1_2,
        "qpsk": ieee802_11.QPSK_1_2,
    }
    try:
        phy_encoding = encodings[encoding.lower()]
    except KeyError as exc:
        valid = ", ".join(sorted(encodings))
        raise ValueError(f"unsupported encoding {encoding!r}; choose one of {valid}") from exc

    destination = Path(output)
    destination.parent.mkdir(parents=True, exist_ok=True)

    tb = gr.top_block("CDIG 802.11g test IQ generator", catch_exceptions=True)
    idle = blocks.vector_source_c([0j], True)
    strobe = blocks.message_strobe(pmt.intern("x" * pdu_length), interval_ms)
    mac = ieee802_11.mac(SRC_MAC, DST_MAC, BSS_MAC)
    phy = wifi_phy_hier(
        bandwidth=float(config.samp_rate_hz),
        chan_est=ieee802_11.LS,
        encoding=phy_encoding,
        frequency=float(config.centre_frequency_hz),
        sensitivity=config.threshold,
    )
    pad = foo.packet_pad2(False, False, 0.01, 100, 1000)
    pad.set_min_output_buffer(96000)
    scale = blocks.multiply_const_cc(0.6)
    channel = channels.channel_model(
        noise_voltage=float(noise_voltage),
        frequency_offset=float(frequency_offset_hz) / config.samp_rate_hz,
        epsilon=1.0,
        taps=[1.0 + 0.0j],
        noise_seed=int(seed),
        block_tags=False,
    )
    throttle = blocks.throttle(gr.sizeof_gr_complex, config.samp_rate_hz, True)
    sink = blocks.file_sink(gr.sizeof_gr_complex, str(destination), False)

    tb.msg_connect((strobe, "strobe"), (mac, "app in"))
    tb.msg_connect((mac, "phy out"), (phy, "mac_in"))
    tb.connect((idle, 0), (phy, 0))
    tb.connect((phy, 0), (pad, 0))
    tb.connect((pad, 0), (scale, 0))
    tb.connect((scale, 0), (channel, 0))
    tb.connect((channel, 0), (throttle, 0))
    tb.connect((throttle, 0), (sink, 0))

    tb.start()
    try:
        time.sleep(duration_s)
    finally:
        tb.stop()
        tb.wait()
    return destination
