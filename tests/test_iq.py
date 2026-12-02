import struct
import tempfile
import unittest
from pathlib import Path

from cdig80211.iq import inspect_iq


class IQTests(unittest.TestCase):
    def test_inspect_fc32(self):
        samples = [(1.0, 0.0), (0.0, 1.0), (3.0, 4.0)]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "capture.fc32"
            with path.open("wb") as handle:
                for i, q in samples:
                    handle.write(struct.pack("<ff", i, q))
            info = inspect_iq(path, sample_rate_hz=20_000_000)
        self.assertEqual(info.sample_count, 3)
        self.assertAlmostEqual(info.duration_s, 3 / 20_000_000)
        self.assertAlmostEqual(info.rms, ((1 + 1 + 25) / 3) ** 0.5)
        self.assertAlmostEqual(info.peak, 5.0)
        self.assertEqual(info.inspected_samples, 3)

    def test_missing_capture(self):
        with self.assertRaises(FileNotFoundError):
            inspect_iq("/definitely/not/a/capture.fc32")


if __name__ == "__main__":
    unittest.main()
