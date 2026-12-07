import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class FlowgraphContractTests(unittest.TestCase):
    def read(self, name):
        return (ROOT / "src" / "grc" / name).read_text(encoding="utf-8")

    def test_receiver_uses_canonical_parameters(self):
        text = self.read("wifi_rx_pluto_24.grc")
        self.assertIn("value: '2412000000'", text)
        self.assertIn("value: '20000000'", text)
        self.assertIn("value: '320'", text)
        self.assertIn("length: window_size  + 16", text)
        self.assertIn("threshold: '0.56'", text)
        self.assertIn("delay: '16'", text)

    def test_receiver_writes_pcap(self):
        text = self.read("wifi_rx_pluto_24.grc")
        self.assertIn("file: pcap_path", text)
        self.assertIn("data/captures", text)
        self.assertIn("mkdir(parents=True, exist_ok=True)", text)
        self.assertIn("foo_wireshark_connector_0", text)

    def test_detector_is_independent_of_ieee80211(self):
        text = self.read("frontend_detector.grc")
        self.assertIn("id: cdig_frontend_detector", text)
        self.assertNotIn("ieee802_11_sync_short", text)
        self.assertIn("value: '2412000000'", text)

    def test_test_generator_is_included(self):
        self.assertTrue((ROOT / "src" / "grc" / "wifi_phy_hier.grc").is_file())
        self.assertTrue((ROOT / "src" / "python" / "cdig80211" / "generate_iq.py").is_file())

    def test_receiver_passes_channel_to_pcap(self):
        text = self.read("wifi_rx_pluto_24.grc")
        self.assertIn("freq_hz: freq", text)
        self.assertIn("chan_flags: '192'", text)

    def test_rx_passes_frequency_to_wireshark(self):
        text = (ROOT / "src" / "python" / "cdig80211" / "rx.py").read_text(
            encoding="utf-8"
        )
        self.assertIn("wireshark_connector(", text)
        self.assertIn("centre_frequency_hz", text)
        self.assertIn("0x00C0", text)

    def test_setup_applies_radiotap_patch(self):
        setup = (ROOT / "environment" / "setup.sh").read_text(encoding="utf-8")
        self.assertIn("gr-foo-radiotap.patch", setup)
        self.assertTrue(
            (ROOT / "environment" / "patches" / "gr-foo-radiotap.patch").is_file()
        )


if __name__ == "__main__":
    unittest.main()
