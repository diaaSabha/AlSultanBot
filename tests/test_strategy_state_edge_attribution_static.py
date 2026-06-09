from __future__ import annotations

import ast
import unittest
from pathlib import Path


class StrategyStateEdgeAttributionStaticTests(unittest.TestCase):
    def test_engine_file_exists_and_parses(self) -> None:
        path = Path("research/strategy_state_edge_attribution_engine.py")
        self.assertTrue(path.exists())
        ast.parse(path.read_text(encoding="utf-8"))

    def test_constants_file_exists_and_parses(self) -> None:
        path = Path("research/strategy_state_edge_attribution_constants.py")
        self.assertTrue(path.exists())
        ast.parse(path.read_text(encoding="utf-8"))

    def test_required_tokens_present(self) -> None:
        text = Path("research/strategy_state_edge_attribution_engine.py").read_text(encoding="utf-8") + "\n" + Path("research/strategy_state_edge_attribution_constants.py").read_text(encoding="utf-8")
        for token in [
            "STRATEGY_STATE_EDGE_ATTRIBUTION_DISABLE_MATRIX_VIRTUAL_TRADER_ONLY",
            "build_strategy_state_edge_attribution",
            "build_disable_matrix",
            "apply_disable_matrix",
            "run_intraday_opportunity_virtual_trader",
            "data_driven_disable_matrix_used",
        ]:
            self.assertIn(token, text)

    def test_forbidden_execution_tokens_absent(self) -> None:
        combined = "\n".join(
            p.read_text(encoding="utf-8")
            for p in [
                Path("research/strategy_state_edge_attribution_engine.py"),
                Path("research/strategy_state_edge_attribution_constants.py"),
            ]
        )
        for token in ["send_order", "create_order", "real_order_request_created = True", "live_trading_enabled = True", "api_key_required = True"]:
            self.assertNotIn(token, combined)


if __name__ == "__main__":
    unittest.main()
