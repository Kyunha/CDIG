"""Headless 802.11g receiver built from the paper's signal chain."""

from __future__ import annotations

import sys
from pathlib import Path

from .config import ReceiverConfig

ENCODING_INFO: dict[int, tuple[str, int]] = {
    0: ("BPSK 1/2", 6),
    1: ("BPSK 3/4", 9),
    2: ("QPSK 1/2", 12),
    3: ("QPSK 3/4", 18),
    4: ("QAM16 1/2", 24),
    5: ("QAM16 3/4", 36),
    6: ("QAM64 2/3", 48),
    7: ("QAM64 3/4", 54),
}


def _encoding_info(code: int) -> tuple[str, int | None]:
    return ENCODING_INFO.get(code, (f"encoding {code}", None))


def format_encoding_summary(
    counts: dict[int, int],
    snr_sums: dict[int, float],
    total: int,
) -> str:
    if total == 0:
        return "decoded frames: 0"
    parts = []
    for code in sorted(counts):
        label, rate = _encoding_info(code)
        count = counts[code]
        snr = snr_sums.get(code, 0.0) / count if count else 0.0
        rate_text = f"{rate} Mbps" if rate is not None else "unknown rate"
        snr_text = f", mean SNR {snr:.1f} dB" if snr > 0 else ""
        parts.append(f"{label} ({rate_text}): {count}{snr_text}")
    return f"decoded frames: {total} | " + "; ".join(parts)


def _pluto_usb_device() -> Path | None:
    for device in Path("/sys/bus/usb/devices").glob("*"):
        try:
            vendor = (device / "idVendor").read_text(encoding="ascii").strip()
        except OSError:
            continue
        if vendor == "0456":
            return device
    return None


def _preflight_pluto(config: ReceiverConfig) -> str:
    """Resolve the Pluto URI and warn when the USB link is USB 2.0."""
    from gnuradio import iio

    try:
        uri = config.uri or iio.get_pluto_uri()
    except Exception as exc:
        raise RuntimeError(
            "PlutoSDR preflight failed: no libiio context; check the USB/network "
            "connection and `iio_info -s`"
        ) from exc
    if not uri:
        raise RuntimeError(
            "PlutoSDR preflight failed: no device found; check USB/network and "
            "`iio_info -s`"
        )

    if uri.startswith("usb:"):
        device = _pluto_usb_device()
        if device is None:
            print(
                "WARNING: PlutoSDR preflight could not inspect the USB link; "
                "if 20 MSps drops, check the cable and port (the Pluto is USB 2.0)",
                file=sys.stderr,
            )
        else:
            try:
                speed = int((device / "speed").read_text(encoding="ascii").strip())
            except (OSError, ValueError):
                speed = 0
            if speed and speed < 5000:
                print(
                    f"WARNING: PlutoSDR is on a USB 2.0 link ({speed} Mbps); "
                    "20 MSps will drop samples (typically ~3-5 MSps delivered)",
                    file=sys.stderr,
                )
    return uri


def _report_encoding_summary(receiver) -> None:
    counter = getattr(receiver, "encoding_counter", None)
    if counter is None:
        return
    print(f"PHY: {counter.summary()}", file=sys.stderr)


def build_receiver(
    config: ReceiverConfig,
    *,
    iq_path: str | Path | None = None,
    repeat: bool = False,
):
    """Build a PlutoSDR or file-source receiver.

    The live Pluto source is the primary path. Passing iq_path selects an
    offline fc32 capture for controlled diagnostics.
    """
    from gnuradio import blocks, fft, gr, iio
    from gnuradio.fft import window
    import ieee802_11
    import pmt

    config.validate()

    class _EncodingCounter(gr.basic_block):
        def __init__(self) -> None:
            super().__init__(name="encoding_counter", in_sig=None, out_sig=None)
            self.message_port_register_in(pmt.intern("in"))
            self.set_msg_handler(pmt.intern("in"), self._handle)
            self.counts: dict[int, int] = {}
            self.snr_sums: dict[int, float] = {}
            self.total = 0

        def _handle(self, msg) -> None:
            try:
                meta = pmt.to_python(pmt.car(msg))
                if not isinstance(meta, dict):
                    meta = dict(meta)
                code = int(meta.get("encoding", -1))
                if code < 0:
                    return
            except Exception:
                return

            self.total += 1
            self.counts[code] = self.counts.get(code, 0) + 1
            try:
                snr = float(meta.get("snr", 0.0))
            except Exception:
                snr = 0.0
            if snr > 0.0:
                self.snr_sums[code] = self.snr_sums.get(code, 0.0) + snr

        def summary(self) -> str:
            return format_encoding_summary(self.counts, self.snr_sums, self.total)

    class _Receiver(gr.top_block):
        def __init__(self) -> None:
            super().__init__(
                "CDIG 802.11g Receiver - 2.4 GHz PlutoSDR",
                catch_exceptions=True,
            )

            self.rate_probe = None
            self.encoding_counter = _EncodingCounter()
            if iq_path is not None:
                self.source = blocks.file_source(
                    gr.sizeof_gr_complex, str(Path(iq_path)), bool(repeat)
                )
                if config.replay_realtime:
                    self.throttle = blocks.throttle(
                        gr.sizeof_gr_complex, float(config.samp_rate_hz), True
                    )
                    self.connect((self.source, 0), (self.throttle, 0))
                    self.stream = self.throttle
                else:
                    self.stream = self.source
            else:
                uri = _preflight_pluto(config)
                self.source = iio.fmcomms2_source_fc32(uri, [True, True], config.buffer_size)
                self.source.set_len_tag_key("packet_len")
                self.source.set_frequency(config.centre_frequency_hz)
                self.source.set_samplerate(config.samp_rate_hz)
                self.source.set_gain_mode(0, "manual")
                self.source.set_gain(0, config.rf_gain_db)
                self.source.set_quadrature(True)
                self.source.set_rfdc(True)
                self.source.set_bbdc(True)
                self.source.set_filter_params("Auto", "", 0, 0)
                self.stream = self.source
                self.rate_probe = blocks.probe_rate(
                    gr.sizeof_gr_complex, 1000.0, 0.10, "pluto"
                )
                self.connect((self.source, 0), (self.rate_probe, 0))

            self.delay_16 = blocks.delay(gr.sizeof_gr_complex, 16)
            self.conjugate = blocks.conjugate_cc()
            self.multiply = blocks.multiply_vcc(1)
            self.correlation = blocks.moving_average_cc(config.window_size, 1, 4000, 1)
            self.correlation_mag = blocks.complex_to_mag(1)
            self.energy = blocks.complex_to_mag_squared(1)
            self.energy_average = blocks.moving_average_ff(
                config.energy_window_size, 1, 4000, 1
            )
            self.normalize = blocks.divide_ff(1)

            self.sync_short = ieee802_11.sync_short(
                config.threshold, config.min_plateau, False, False
            )
            self.sync_long = ieee802_11.sync_long(config.sync_length, False, False)
            self.sync_delay = blocks.delay(gr.sizeof_gr_complex, config.sync_length)
            self.stream_to_vector = blocks.stream_to_vector(gr.sizeof_gr_complex, 64)
            self.fft = fft.fft_vcc(64, True, window.rectangular(64), True, 1)
            self.equalizer = ieee802_11.frame_equalizer(
                config.chan_est,
                config.centre_frequency_hz,
                config.samp_rate_hz,
                False,
                False,
            )
            self.decode_mac = ieee802_11.decode_mac(False, False)
            self.parse_mac = ieee802_11.parse_mac(False, False)
            self.message_debug = blocks.message_debug(True, gr.log_levels.info)

            self.connect((self.stream, 0), (self.delay_16, 0))
            self.connect((self.delay_16, 0), (self.conjugate, 0))
            self.connect((self.delay_16, 0), (self.sync_short, 0))
            self.connect((self.stream, 0), (self.multiply, 0))
            self.connect((self.conjugate, 0), (self.multiply, 1))
            self.connect((self.multiply, 0), (self.correlation, 0))
            self.connect((self.correlation, 0), (self.correlation_mag, 0))
            self.connect((self.correlation, 0), (self.sync_short, 1))
            self.connect((self.stream, 0), (self.energy, 0))
            self.connect((self.energy, 0), (self.energy_average, 0))
            self.connect((self.correlation_mag, 0), (self.normalize, 0))
            self.connect((self.energy_average, 0), (self.normalize, 1))
            self.connect((self.normalize, 0), (self.sync_short, 2))

            self.connect((self.sync_short, 0), (self.sync_long, 0))
            self.connect((self.sync_short, 0), (self.sync_delay, 0))
            self.connect((self.sync_delay, 0), (self.sync_long, 1))
            self.connect((self.sync_long, 0), (self.stream_to_vector, 0))
            self.connect((self.stream_to_vector, 0), (self.fft, 0))
            self.connect((self.fft, 0), (self.equalizer, 0))
            self.connect((self.equalizer, 0), (self.decode_mac, 0))

            self.msg_connect((self.decode_mac, "out"), (self.parse_mac, "in"))
            self.msg_connect((self.parse_mac, "out"), (self.message_debug, "print"))
            self.msg_connect((self.parse_mac, "out"), (self.encoding_counter, "in"))

            self.pcap_enabled = False
            if config.pcap_path:
                try:
                    import foo
                except ImportError as exc:
                    raise RuntimeError(
                        "gr-foo is required for pcap output; install it with "
                        "environment/setup.sh or pass --pcap off"
                    ) from exc
                pcap = Path(config.pcap_path)
                pcap.parent.mkdir(parents=True, exist_ok=True)
                self.wireshark = foo.wireshark_connector(
                    127,
                    False,
                    float(config.centre_frequency_hz),
                    0x00C0,
                    float(config.samp_rate_hz),
                    use_sample_time=iq_path is not None,
                )
                self.pcap_sink = blocks.file_sink(gr.sizeof_char, str(pcap), False)
                self.pcap_sink.set_unbuffered(True)
                self.msg_connect((self.parse_mac, "out"), (self.wireshark, "in"))
                self.connect((self.wireshark, 0), (self.pcap_sink, 0))
                self.pcap_enabled = True

    return _Receiver()


def _report_capture_rate(
    receiver,
    config: ReceiverConfig,
    elapsed_s: float,
) -> None:
    """Warn when the live source delivers fewer samples than the target rate."""
    probe = getattr(receiver, "rate_probe", None)
    if probe is None or elapsed_s < 1.0:
        return
    measured = probe.rate()
    if measured <= 0.0:
        return
    target = float(config.samp_rate_hz)
    ratio = measured / target
    summary = (
        f"capture rate {measured / 1e6:.2f} MSps "
        f"({ratio * 100:.1f}% of {target / 1e6:.0f} MSps target)"
    )
    if ratio < 0.98:
        print(
            f"WARNING: {summary}; about {(1.0 - ratio) * 100:.1f}% of samples "
            "are being dropped (check the USB 2.0 link, cable, and host load)",
            file=sys.stderr,
        )
    else:
        print(f"capture: {summary}", file=sys.stderr)


def _enable_realtime() -> None:
    from gnuradio import gr

    if gr.enable_realtime_scheduling() != gr.RT_OK:
        print(
            "WARNING: failed to enable realtime scheduling; run with CAP_SYS_NICE "
            "or reduce host/GUI load",
            file=sys.stderr,
        )


def run(
    config: ReceiverConfig,
    duration_s: float | None = None,
    *,
    iq_path: str | Path | None = None,
    repeat: bool = False,
) -> None:
    """Run the receiver until EOF, until stopped, or until duration_s elapses."""
    import time

    receiver = build_receiver(config, iq_path=iq_path, repeat=repeat)
    if config.realtime:
        _enable_realtime()

    start = time.monotonic()

    def report() -> None:
        _report_capture_rate(receiver, config, time.monotonic() - start)
        _report_encoding_summary(receiver)

    if duration_s is None:
        try:
            receiver.run()
        except KeyboardInterrupt:
            report()
            receiver.stop()
            receiver.wait()
            return
        report()
        return
    receiver.start()
    try:
        time.sleep(duration_s)
    finally:
        report()
        receiver.stop()
        receiver.wait()
