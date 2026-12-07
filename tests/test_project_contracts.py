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
        self.assertIn("sample_rate_hz: samp_rate", text)
        self.assertIn("use_sample_time: 'False'", text)

    def test_rx_passes_frequency_to_wireshark(self):
        text = (ROOT / "src" / "python" / "cdig80211" / "rx.py").read_text(
            encoding="utf-8"
        )
        self.assertIn("wireshark_connector(", text)
        self.assertIn("centre_frequency_hz", text)
        self.assertIn("0x00C0", text)
        self.assertIn("samp_rate_hz", text)
        self.assertIn("use_sample_time=iq_path is not None", text)

    def test_setup_applies_radiotap_and_timestamp_patches(self):
        setup = (ROOT / "environment" / "setup.sh").read_text(encoding="utf-8")
        self.assertIn("gr-foo-radiotap.patch", setup)
        self.assertIn("gr-ieee802-11-timestamps.patch", setup)
        for name in ("gr-foo-radiotap.patch", "gr-ieee802-11-timestamps.patch"):
            self.assertTrue((ROOT / "environment" / "patches" / name).is_file())

    def test_patches_propagate_sample_timestamps(self):
        foo = (ROOT / "environment" / "patches" / "gr-foo-radiotap.patch").read_text(
            encoding="utf-8"
        )
        ieee = (
            ROOT / "environment" / "patches" / "gr-ieee802-11-timestamps.patch"
        ).read_text(encoding="utf-8")
        self.assertIn("frame_sample", foo)
        self.assertIn("sample_rate_hz", foo)
        self.assertIn("use_sample_time", foo)
        self.assertIn("frame_sample", ieee)

    def test_flowgraphs_enable_realtime_scheduling(self):
        for name in ("wifi_rx_pluto_24.grc", "frontend_detector.grc"):
            self.assertIn("realtime_scheduling: '1'", self.read(name))

    def test_rx_probes_live_rate_and_paces_replay(self):
        text = (ROOT / "src" / "python" / "cdig80211" / "rx.py").read_text(
            encoding="utf-8"
        )
        self.assertIn("probe_rate", text)
        self.assertIn("rate_probe", text)
        self.assertIn("blocks.throttle", text)
        self.assertIn("replay_realtime", text)
        self.assertIn("enable_realtime_scheduling", text)

    def test_cli_exposes_capture_flags(self):
        text = (ROOT / "src" / "python" / "cdig80211" / "cli.py").read_text(
            encoding="utf-8"
        )
        self.assertIn("--realtime", text)
        self.assertIn("--replay-realtime", text)

    def test_receiver_has_rate_and_phy_telemetry_labels(self):
        text = self.read("wifi_rx_pluto_24.grc")
        self.assertIn("id: variable_qtgui_label", text)
        self.assertIn("pluto_rate_label", text)
        self.assertIn("last_phy_label", text)
        self.assertIn("blocks_probe_rate_0", text)
        self.assertIn("epy_rate_adapter", text)
        self.assertIn("rate_avg", text)
        self.assertIn("blocks_msg_pair_to_var_0", text)
        self.assertIn("blocks_msg_meta_to_pair_1", text)

    def test_rx_has_pluto_preflight_and_encoding_summary(self):
        text = (ROOT / "src" / "python" / "cdig80211" / "rx.py").read_text(
            encoding="utf-8"
        )
        self.assertIn("_preflight_pluto", text)
        self.assertIn("encoding_counter", text)
        self.assertIn("format_encoding_summary", text)
        self.assertIn("QAM64 3/4", text)


if __name__ == "__main__":
    unittest.main()
