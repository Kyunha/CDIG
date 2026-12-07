import io
import unittest
from contextlib import redirect_stderr

from cdig80211 import rx
from cdig80211.config import ReceiverConfig


class _FakeProbe:
    def __init__(self, rate):
        self._rate = rate

    def rate(self):
        return self._rate


class _FakeReceiver:
    def __init__(self, rate):
        self.rate_probe = _FakeProbe(rate)


class CaptureTelemetryTests(unittest.TestCase):
    def test_warns_when_below_target(self):
        err = io.StringIO()
        with redirect_stderr(err):
            rx._report_capture_rate(_FakeReceiver(4e6), ReceiverConfig(), 5.0)
        text = err.getvalue()
        self.assertIn("WARNING", text)
        self.assertIn("4.00 MSps", text)
        self.assertIn("80.0%", text)

    def test_reports_full_rate_without_warning(self):
        err = io.StringIO()
        with redirect_stderr(err):
            rx._report_capture_rate(_FakeReceiver(20e6), ReceiverConfig(), 5.0)
        text = err.getvalue()
        self.assertIn("capture rate", text)
        self.assertNotIn("WARNING", text)

    def test_skips_short_runs(self):
        err = io.StringIO()
        with redirect_stderr(err):
            rx._report_capture_rate(_FakeReceiver(4e6), ReceiverConfig(), 0.5)
        self.assertEqual(err.getvalue(), "")

    def test_no_probe_is_silent(self):
        err = io.StringIO()
        with redirect_stderr(err):
            rx._report_capture_rate(object(), ReceiverConfig(), 5.0)
        self.assertEqual(err.getvalue(), "")

    def test_replay_realtime_is_off_by_default(self):
        self.assertFalse(ReceiverConfig().replay_realtime)
        self.assertFalse(ReceiverConfig().realtime)


class EncodingSummaryTests(unittest.TestCase):
    def test_encoding_info_covers_all_80211g_rates(self):
        self.assertEqual(rx.ENCODING_INFO[0], ("BPSK 1/2", 6))
        self.assertEqual(rx.ENCODING_INFO[4], ("QAM16 1/2", 24))
        self.assertEqual(rx.ENCODING_INFO[6], ("QAM64 2/3", 48))
        self.assertEqual(len(rx.ENCODING_INFO), 8)

    def test_empty_summary(self):
        self.assertEqual(rx.format_encoding_summary({}, {}, 0), "decoded frames: 0")

    def test_summary_includes_qam_and_snr(self):
        text = rx.format_encoding_summary({0: 2, 4: 3}, {0: 20.0, 4: 54.0}, 5)
        self.assertIn("decoded frames: 5", text)
        self.assertIn("BPSK 1/2 (6 Mbps): 2, mean SNR 10.0 dB", text)
        self.assertIn("QAM16 1/2 (24 Mbps): 3, mean SNR 18.0 dB", text)


if __name__ == "__main__":
    unittest.main()
