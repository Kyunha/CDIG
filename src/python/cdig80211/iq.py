"""Small, dependency-free helpers for headerless complex-float IQ captures."""

from __future__ import annotations

import struct
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class IQInfo:
    path: Path
    bytes: int
    sample_count: int
    sample_rate_hz: int
    duration_s: float
    rms: float
    peak: float
    inspected_samples: int


def inspect_iq(
    path: str | Path,
    sample_rate_hz: int = 20_000_000,
    max_samples: int = 2_000_000,
) -> IQInfo:
    """Inspect an fc32 (interleaved little-endian float I/Q) capture."""
    capture = Path(path)
    if not capture.is_file():
        raise FileNotFoundError(capture)

    size = capture.stat().st_size
    sample_count = size // 8
    limit = min(sample_count, max_samples)
    power = 0.0
    peak = 0.0

    with capture.open("rb") as handle:
        remaining = limit
        while remaining:
            chunk_samples = min(remaining, 65_536)
            raw = handle.read(chunk_samples * 8)
            if not raw:
                break
            for i, q in struct.iter_unpack("<ff", raw):
                magnitude_sq = i * i + q * q
                power += magnitude_sq
                if magnitude_sq > peak:
                    peak = magnitude_sq
            remaining -= chunk_samples

    inspected = limit - remaining
    rms = (power / inspected) ** 0.5 if inspected else 0.0
    return IQInfo(
        path=capture,
        bytes=size,
        sample_count=sample_count,
        sample_rate_hz=sample_rate_hz,
        duration_s=sample_count / sample_rate_hz if sample_rate_hz else 0.0,
        rms=rms,
        peak=peak**0.5,
        inspected_samples=inspected,
    )
