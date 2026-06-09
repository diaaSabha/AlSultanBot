
import tempfile
import unittest
from pathlib import Path

from research.public_derivatives_feature_expansion_r54 import (
    FUNDING_RATE_PATH,
    GLOBAL_LONG_SHORT_RATIO_PATH,
    OPEN_INTEREST_HIST_PATH,
    TAKER_LONG_SHORT_RATIO_PATH,
    _parse_funding,
    _parse_oi,
    _parse_ls,
    _parse_taker,
    run_offline_fixture,
)

class R54PublicDerivativesFeatureExpansionTests(unittest.TestCase):
    def test_public_parsers_extract_expected_fields(self):
        funding = _parse_funding("BTCUSDT", [{"fundingTime": 1000, "fundingRate": "0.0001"}])
        oi = _parse_oi("BTCUSDT", [{"timestamp": 3600000, "sumOpenInterest": "10", "sumOpenInterestValue": "2000"}])
        ls = _parse_ls("BTCUSDT", [{"timestamp": 3600000, "longShortRatio": "1.2", "longAccount": "0.55", "shortAccount": "0.45"}])
        taker = _parse_taker("BTCUSDT", [{"timestamp": 3600000, "buyVol": "60", "sellVol": "40", "buySellRatio": "1.5"}])
        self.assertEqual(funding[0].endpoint, "fundingRate")
        self.assertAlmostEqual(funding[0].value_a, 0.0001)
        self.assertEqual(oi[0].endpoint, "openInterestHist")
        self.assertEqual(oi[0].value_a, 2000)
        self.assertEqual(ls[0].endpoint, "globalLongShortAccountRatio")
        self.assertAlmostEqual(ls[0].value_a, 1.2)
        self.assertEqual(taker[0].endpoint, "takerlongshortRatio")
        self.assertAlmostEqual(taker[0].value_a, 0.6)

    def test_offline_fixture_creates_no_activation_dataset(self):
        with tempfile.TemporaryDirectory() as td:
            report = run_offline_fixture(td)
            self.assertTrue(report.dataset_contract_passed)
            self.assertTrue(report.derivative_coverage_contract_passed)
            self.assertEqual(report.next_step_allowed, "R54_1_PUBLIC_DERIVATIVES_FEATURE_ATTRIBUTION_NO_ACTIVATION")
            self.assertFalse(report.paper_start_allowed)
            self.assertFalse(report.real_order_created)
            self.assertFalse(report.runtime_parameters_published)
            self.assertTrue(Path(report.augmented_dataset_path).exists())
            text = Path(report.augmented_dataset_path).read_text(encoding="utf-8")
            self.assertIn("funding_rate_8h", text)
            self.assertIn("oi_usd", text)
            self.assertIn("ls_ratio", text)
            self.assertIn("taker_buy_ratio", text)

    def test_endpoint_constants_are_public_derivatives_only(self):
        self.assertEqual(FUNDING_RATE_PATH, "/fapi/v1/fundingRate")
        self.assertEqual(OPEN_INTEREST_HIST_PATH, "/futures/data/openInterestHist")
        self.assertEqual(GLOBAL_LONG_SHORT_RATIO_PATH, "/futures/data/globalLongShortAccountRatio")
        self.assertEqual(TAKER_LONG_SHORT_RATIO_PATH, "/futures/data/takerlongshortRatio")
        forbidden = " ".join([FUNDING_RATE_PATH, OPEN_INTEREST_HIST_PATH, GLOBAL_LONG_SHORT_RATIO_PATH, TAKER_LONG_SHORT_RATIO_PATH])
        self.assertNotIn("order", forbidden.lower())
        self.assertNotIn("account?", forbidden.lower())

if __name__ == "__main__":
    unittest.main()
