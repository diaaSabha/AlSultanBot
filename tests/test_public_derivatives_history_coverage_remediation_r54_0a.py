import tempfile
import unittest
from pathlib import Path

from research.public_derivatives_history_coverage_remediation_r54_0a import (
    DERIVATIVE_CHUNK_HOURS,
    OPEN_INTEREST_HIST_PATH,
    run_offline_fixture,
    fetch_derivative_points_chunked_by_time,
)
import research.public_derivatives_history_coverage_remediation_r54_0a as r54a


class R54PublicDerivativesHistoryCoverageRemediationTests(unittest.TestCase):
    def test_offline_fixture_creates_recent_window_no_activation_dataset(self):
        with tempfile.TemporaryDirectory() as td:
            report = run_offline_fixture(td)
            self.assertTrue(report.dataset_contract_passed)
            self.assertTrue(report.derivative_coverage_contract_passed)
            self.assertTrue(report.recent_derivatives_window_mode)
            self.assertFalse(report.full_10000h_derivative_coverage_required)
            self.assertTrue(report.chunked_derivative_pagination_used)
            self.assertEqual(report.next_step_allowed, "R54_1_PUBLIC_DERIVATIVES_FEATURE_ATTRIBUTION_RECENT_WINDOW_NO_ACTIVATION")
            self.assertFalse(report.paper_start_allowed)
            self.assertFalse(report.real_order_created)
            self.assertFalse(report.runtime_parameters_published)
            self.assertTrue(Path(report.augmented_dataset_path).exists())
            text = Path(report.augmented_dataset_path).read_text(encoding="utf-8")
            self.assertIn("funding_rate_8h", text)
            self.assertIn("oi_usd", text)
            self.assertIn("ls_ratio", text)
            self.assertIn("taker_buy_ratio", text)

    def test_chunked_fetch_uses_bounded_time_windows(self):
        calls = []
        original = r54a._public_get_json

        def fake_public_get_json(path, params, base_urls=None):
            calls.append(dict(params))
            start = int(params["startTime"])
            end = int(params["endTime"])
            out = []
            ts = start - (start % r54a.ONE_HOUR_MS)
            if ts < start:
                ts += r54a.ONE_HOUR_MS
            while ts <= end:
                out.append({
                    "timestamp": ts,
                    "sumOpenInterest": "1000",
                    "sumOpenInterestValue": "1000000",
                })
                ts += r54a.ONE_HOUR_MS
            return out

        try:
            r54a._public_get_json = fake_public_get_json
            start = 1_700_000_000_000
            end = start + 719 * r54a.ONE_HOUR_MS
            points, manifest = fetch_derivative_points_chunked_by_time(
                "BTCUSDT", OPEN_INTEREST_HIST_PATH, start, end, sleep_seconds=0, chunk_hours=240
            )
            self.assertEqual(manifest.fetch_failure_count, 0)
            self.assertGreaterEqual(len(calls), 3)
            self.assertGreater(len(points), 700)
            self.assertLessEqual(max(int(c["endTime"]) - int(c["startTime"]) for c in calls), DERIVATIVE_CHUNK_HOURS * r54a.ONE_HOUR_MS)
        finally:
            r54a._public_get_json = original

    def test_no_private_or_order_boundaries(self):
        with tempfile.TemporaryDirectory() as td:
            report = run_offline_fixture(td)
            self.assertFalse(report.api_key_required)
            self.assertFalse(report.api_key_used)
            self.assertFalse(report.private_endpoint_used)
            self.assertFalse(report.signed_request_used)
            self.assertFalse(report.order_endpoint_used)
            self.assertFalse(report.paper_trading_started)
            self.assertFalse(report.live_trading)


if __name__ == "__main__":
    unittest.main()
