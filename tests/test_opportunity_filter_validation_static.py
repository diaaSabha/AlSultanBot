from __future__ import annotations

import ast
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class OpportunityFilterValidationStaticTests(unittest.TestCase):
    def test_engine_ast_parses(self):
        path = ROOT / "research" / "opportunity_filter_validation_engine.py"
        ast.parse(path.read_text(encoding="utf-8"))

    def test_constants_ast_parses(self):
        path = ROOT / "research" / "opportunity_filter_validation_constants.py"
        ast.parse(path.read_text(encoding="utf-8"))

    def test_required_strings_present(self):
        text = (ROOT / "research" / "opportunity_filter_validation_engine.py").read_text(encoding="utf-8")
        required = [
            "run_opportunity_filter_validation",
            "evaluate_thresholds",
            "build_score_band_attribution",
            "run_intraday_opportunity_virtual_trader",
            "real_money_execution_enabled",
            "live_trading_enabled",
            "threshold_sweep_count",
        ]
        for token in required:
            self.assertIn(token, text)

    def test_output_filenames_declared(self):
        text = (ROOT / "research" / "opportunity_filter_validation_constants.py").read_text(encoding="utf-8")
        required = [
            "opportunity_filter_threshold_sweep.csv",
            "opportunity_score_band_attribution.csv",
            "calibrated_opportunity_filter_decisions.csv",
            "calibrated_opportunity_virtual_trader_decisions.csv",
            "opportunity_filter_validation_report.json",
        ]
        for token in required:
            self.assertIn(token, text)


if __name__ == "__main__":
    unittest.main()
