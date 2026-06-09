from __future__ import annotations

import ast
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
ENGINE = ROOT / "research" / "expanded_replay_coverage_validation_engine.py"
CONSTANTS = ROOT / "research" / "expanded_replay_coverage_validation_constants.py"


class ExpandedReplayCoverageValidationStaticTests(unittest.TestCase):
    def test_required_files_exist(self) -> None:
        self.assertTrue(ENGINE.exists())
        self.assertTrue(CONSTANTS.exists())
        self.assertTrue((ROOT / "tools" / "audit_expanded_replay_coverage_validation.py").exists())
        self.assertTrue((ROOT / "docs" / "EXPANDED_REPLAY_COVERAGE_VALIDATION.md").exists())

    def test_ast_parse(self) -> None:
        ast.parse(ENGINE.read_text(encoding="utf-8"))
        ast.parse(CONSTANTS.read_text(encoding="utf-8"))

    def test_required_tokens(self) -> None:
        text = ENGINE.read_text(encoding="utf-8") + "\n" + CONSTANTS.read_text(encoding="utf-8")
        for token in [
            "EXPANDED_REPLAY_COVERAGE_VALIDATION_REAL_DATA_ONLY_VIRTUAL_TRADER_ONLY",
            "prepared_real_data_sample",
            "run_professional_market_state_engine",
            "run_adaptive_strategy_selector",
            "run_intraday_opportunity_scoring",
            "run_strategy_state_edge_attribution",
            "synthetic_data_created",
            "real_money_execution_enabled",
            "live_trading_enabled",
        ]:
            self.assertIn(token, text)

    def test_forbidden_tokens_absent(self) -> None:
        text = ENGINE.read_text(encoding="utf-8") + "\n" + CONSTANTS.read_text(encoding="utf-8")
        for token in ["send_order", "create_order", "real_order_request_created = True", "live_trading_enabled = True", "api_key_required = True"]:
            self.assertNotIn(token, text)


if __name__ == "__main__":
    unittest.main()
