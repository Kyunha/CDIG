"""Command-line entry point for the CDIG 802.11g receiver."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .config import CHANNELS, ReceiverConfig


def _frequency(value: str) -> int:
    try:
        return int(float(value))
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"invalid frequency: {value}") from exc


def _path_or_none(value: str) -> Path | None:
    return None if value.lower() in {"", "none", "off"} else Path(value)


def add_config_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--channel", type=int, default=1, help="2.4 GHz channel (default: 1)")
    parser.add_argument(
        "--freq",
        type=_frequency,
        default=None,
        help="override centre frequency in Hz, e.g. 2412e6",
    )
    parser.add_argument("--samp-rate", type=int, default=20_000_000, help="sample rate in Hz")
    parser.add_argument("--gain", type=float, default=60.0, help="manual Pluto RX gain in dB")
    parser.add_argument("--threshold", type=float, default=0.56, help="sync-short threshold")
    parser.add_argument("--min-plateau", type=int, default=2, help="sync-short plateau length")
    parser.add_argument("--chan-est", type=int, default=0, choices=(0, 1, 2, 3))
    parser.add_argument("--uri", default="", help="libiio URI; empty uses iio.get_pluto_uri()")
    parser.add_argument(
        "--pcap",
        type=_path_or_none,
        default=Path("data/captures/wifi.pcap"),
        help="pcap output path, or 'off' to disable",
    )


def config_from_args(args: argparse.Namespace) -> ReceiverConfig:
    return ReceiverConfig(
        channel=args.channel,
        samp_rate_hz=args.samp_rate,
        rf_gain_db=args.gain,
        threshold=args.threshold,
        min_plateau=args.min_plateau,
        chan_est=args.chan_est,
        uri=args.uri,
        pcap_path=args.pcap,
        frequency_hz=args.freq,
        realtime=getattr(args, "realtime", False),
        replay_realtime=getattr(args, "replay_realtime", False),
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cdig80211",
        description="802.11g OFDM receiver for an ADALM-Pluto, following Bloessl et al. (2013).",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    subparsers.add_parser("channels", help="list supported 2.4 GHz channels")

    config_parser = subparsers.add_parser("config", help="validate and print receiver configuration")
    add_config_arguments(config_parser)

    inspect_parser = subparsers.add_parser("inspect", help="inspect a headerless fc32 IQ capture")
    inspect_parser.add_argument("capture", type=Path)
    inspect_parser.add_argument("--samp-rate", type=int, default=20_000_000)
    inspect_parser.add_argument("--max-samples", type=int, default=2_000_000)

    gen_parser = subparsers.add_parser(
        "generate-iq", help="generate a deterministic BPSK 1/2 test capture"
    )
    add_config_arguments(gen_parser)
    gen_parser.add_argument(
        "--output", type=Path, default=Path("data/iq/cdig_bpsk_half.fc32")
    )
    gen_parser.add_argument("--pdu-length", type=int, default=500)
    gen_parser.add_argument("--interval-ms", type=int, default=40)
    gen_parser.add_argument(
        "--encoding", choices=("bpsk", "qpsk"), default="bpsk", help="PHY encoding"
    )
    gen_parser.add_argument("--duration", type=float, default=0.15)
    gen_parser.add_argument("--noise-voltage", type=float, default=0.0)
    gen_parser.add_argument("--cfo", type=float, default=0.0, help="frequency offset in Hz")
    gen_parser.add_argument("--seed", type=int, default=0)

    run_parser = subparsers.add_parser("run", help="run the receiver from Pluto or an IQ file")
    add_config_arguments(run_parser)
    run_parser.add_argument(
        "--iq", type=Path, default=None, help="decode an offline fc32 IQ capture instead of Pluto"
    )
    run_parser.add_argument(
        "--repeat", action="store_true", help="loop an offline IQ capture until stopped"
    )
    run_parser.add_argument("--duration", type=float, default=None, help="stop after N seconds")
    run_parser.add_argument(
        "--realtime",
        action="store_true",
        help="request realtime (RT) scheduling before capturing from the Pluto",
    )
    run_parser.add_argument(
        "--replay-realtime",
        action="store_true",
        help="pace offline IQ playback at the nominal sample rate (simulates live capture)",
    )

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "channels":
        for channel, frequency in CHANNELS.items():
            print(f"{channel:2d}  {frequency / 1e6:.0f} MHz")
        return 0

    if args.command == "inspect":
        from .iq import inspect_iq

        info = inspect_iq(args.capture, args.samp_rate, args.max_samples)
        print(f"capture:          {info.path}")
        print(f"bytes:            {info.bytes}")
        print(f"complex samples:  {info.sample_count}")
        print(f"duration:         {info.duration_s:.6f} s")
        print(f"RMS magnitude:    {info.rms:.6f}")
        print(f"peak magnitude:   {info.peak:.6f}")
        print(f"inspected samples:{info.inspected_samples}")
        return 0

    config = config_from_args(args)
    try:
        config.validate()
    except ValueError as exc:
        parser.error(str(exc))

    if args.command == "config":
        print(json.dumps(config.to_dict(), indent=2))
        return 0

    if args.command == "generate-iq":
        from .generate_iq import generate_iq

        output = generate_iq(
            args.output,
            config,
            pdu_length=args.pdu_length,
            interval_ms=args.interval_ms,
            duration_s=args.duration,
            noise_voltage=args.noise_voltage,
            frequency_offset_hz=args.cfo,
            seed=args.seed,
            encoding=args.encoding,
        )
        print(output)
        return 0

    if args.command == "run":
        from .rx import run

        run(config, args.duration, iq_path=args.iq, repeat=args.repeat)
        return 0

    parser.error(f"unknown command: {args.command}")
    return 2


if __name__ == "__main__":
    sys.exit(main())
