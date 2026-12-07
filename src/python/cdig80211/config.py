"""Validated receiver configuration shared by the CLI, flowgraphs, and tests."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

CHANNELS: dict[int, int] = {
    1: 2_412_000_000,
    2: 2_417_000_000,
    3: 2_422_000_000,
    4: 2_427_000_000,
    5: 2_432_000_000,
    6: 2_437_000_000,
    7: 2_442_000_000,
    8: 2_447_000_000,
    9: 2_452_000_000,
    10: 2_457_000_000,
    11: 2_462_000_000,
    12: 2_467_000_000,
    13: 2_472_000_000,
}

STANDARD_SAMPLE_RATE_HZ = 20_000_000
PLUTO_MIN_FREQ_HZ = 325_000_000
PLUTO_MAX_FREQ_HZ = 3_800_000_000


def channel_to_hz(channel: int) -> int:
    """Return the centre frequency for a 2.4 GHz Wi-Fi channel."""
    try:
        return CHANNELS[channel]
    except KeyError as exc:
        valid = ", ".join(str(value) for value in sorted(CHANNELS))
        raise ValueError(f"unsupported 2.4 GHz channel {channel}; choose one of {valid}") from exc


@dataclass(frozen=True)
class ReceiverConfig:
    """Configuration for the PlutoSDR 802.11g receiver.

    The defaults intentionally follow the paper and the canonical upstream
    gr-ieee802-11 receiver: lag 16, a 48-sample correlation window, a
    48+16 sample energy window, and a 320-sample long-sync lookback.
    """

    channel: int = 1
    samp_rate_hz: int = STANDARD_SAMPLE_RATE_HZ
    rf_gain_db: float = 60.0
    threshold: float = 0.56
    min_plateau: int = 2
    window_size: int = 48
    sync_length: int = 320
    chan_est: int = 0
    uri: str = ""
    buffer_size: int = 32768 * 3
    pcap_path: Path = field(default_factory=lambda: Path("data/captures/wifi.pcap"))
    frequency_hz: int | None = None
    realtime: bool = False
    replay_realtime: bool = False

    @property
    def centre_frequency_hz(self) -> int:
        return self.frequency_hz if self.frequency_hz is not None else channel_to_hz(self.channel)

    @property
    def energy_window_size(self) -> int:
        return self.window_size + 16

    @property
    def sample_duration_us(self) -> float:
        return 1_000_000.0 / self.samp_rate_hz

    def validate(self) -> None:
        channel_to_hz(self.channel)
        if self.samp_rate_hz != STANDARD_SAMPLE_RATE_HZ:
            raise ValueError(
                "802.11g requires 20 MSps; 802.11p/10 MSps is outside this receiver's scope"
            )
        if not PLUTO_MIN_FREQ_HZ <= self.centre_frequency_hz <= PLUTO_MAX_FREQ_HZ:
            raise ValueError(
                "frequency is outside the stock ADALM-Pluto tuning range "
                f"({PLUTO_MIN_FREQ_HZ}..{PLUTO_MAX_FREQ_HZ} Hz)"
            )
        if not 0.0 < self.threshold < 1.0:
            raise ValueError("threshold must be strictly between 0 and 1")
        if self.min_plateau < 1:
            raise ValueError("min_plateau must be at least 1")
        if self.window_size != 48:
            raise ValueError("this project fixes window_size at 48 for 802.11g")
        if self.sync_length < 64:
            raise ValueError("sync_length must be large enough to hold the long preamble")
        if self.chan_est not in (0, 1, 2, 3):
            raise ValueError("chan_est must be one of 0=LS, 1=LMS, 2=Linear Comb, 3=STA")
        if self.rf_gain_db < 0 or self.rf_gain_db > 80:
            raise ValueError("rf_gain_db must be between 0 and 80 dB")
        if self.buffer_size < 1024:
            raise ValueError("buffer_size is too small for the receiver")

    def to_dict(self) -> dict[str, Any]:
        values = asdict(self)
        values["pcap_path"] = str(self.pcap_path)
        values["centre_frequency_hz"] = self.centre_frequency_hz
        values["energy_window_size"] = self.energy_window_size
        values["sample_duration_us"] = self.sample_duration_us
        return values
