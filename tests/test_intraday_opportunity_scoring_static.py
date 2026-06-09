from __future__ import annotations

import ast
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class IntradayOpportunityScoringStaticTests(unittest.TestCase):
    def test_required_files_exist(self) -> None:
        required = [
            ROOT / "research" / "intraday_opportunity_scoring_engine.py",
            ROOT / "research" / "intraday_opportunity_virtual_trader.py",
            ROOT / "research" / "intraday_opportunity_scoring_constants.py",
            ROOT / "tools" / "audit_intraday_opportunity_scoring.py",
            ROOT / "docs" / "INTRADAY_OPPORTUNITY_SCORING_ENGINE.md",
        ]
        for path in required:
            self.assertTrue(path.exists(), str(path))

    def test_python_files_parse(self) -> None:
        for rel in [
            "research/intraday_opportunity_scoring_engine.py",
            "research/intraday_opportunity_virtual_trader.py",
            "research/intraday_opportunity_scoring_constants.py",
            "tools/audit_intraday_opportunity_scoring.py",
        ]:
            ast.parse((ROOT / rel).read_text(encoding="utf-8"))

    def test_no_real_money_execution_language(self) -> None:
        text = (ROOT / "research" / "intraday_opportunity_scoring_engine.py").read_text(encoding="utf-8")
        self.assertIn('"real_money_execution_enabled": False', text)
        self.assertIn('"real_order_request_created": False', text)
        self.assertIn('"live_trading_enabled": False', text)

    def test_required_score_components_present(self) -> None:
        text = (ROOT / "research" / "intraday_opportunity_scoring_engine.py").read_text(encoding="utf-8")
        for token in [
            "setup_quality_score",
            "entry_quality_score",
            "volatility_quality_score",
            "liquidity_quality_score",
            "false_entry_risk_score",
            "reward_risk_score",
            "timing_quality_score",
            "opportunity_score",
        ]:
            self.assertIn(token, text)


if __name__ == "__main__":
    unittest.main()
