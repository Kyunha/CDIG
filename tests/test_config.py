import unittest
from pathlib import Path

from cdig80211.config import ReceiverConfig, channel_to_hz


class ReceiverConfigTests(unittest.TestCase):
    def test_channel_frequency(self):
        self.assertEqual(channel_to_hz(1), 2_412_000_000)
        self.assertEqual(channel_to_hz(11), 2_462_000_000)
        with self.assertRaises(ValueError):
            channel_to_hz(36)

    def test_valid_defaults(self):
        config = ReceiverConfig()
        config.validate()
        self.assertEqual(config.centre_frequency_hz, 2_412_000_000)
        self.assertEqual(config.energy_window_size, 64)

    def test_frequency_override(self):
        config = ReceiverConfig(frequency_hz=2_437_000_000)
        config.validate()
        self.assertEqual(config.centre_frequency_hz, 2_437_000_000)

    def test_rejects_out_of_band_frequency(self):
        with self.assertRaises(ValueError):
            ReceiverConfig(frequency_hz=5_180_000_000).validate()

    def test_rejects_wrong_sample_rate(self):
        with self.assertRaises(ValueError):
            ReceiverConfig(samp_rate_hz=10_000_000).validate()

    def test_rejects_bad_threshold(self):
        with self.assertRaises(ValueError):
            ReceiverConfig(threshold=0.0).validate()
        with self.assertRaises(ValueError):
            ReceiverConfig(threshold=1.0).validate()

    def test_serializes_paths(self):
        values = ReceiverConfig(pcap_path=Path("out.pcap")).to_dict()
        self.assertEqual(values["pcap_path"], "out.pcap")
        self.assertEqual(values["centre_frequency_hz"], 2_412_000_000)


if __name__ == "__main__":
    unittest.main()
