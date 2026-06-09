from __future__ import annotations
import csv
import json
import tempfile
import unittest
from pathlib import Path

from data import dynamic_regime_contract_hardening_runner_readiness_r57_16 as mod


class R5716DynamicRegimeContractHardeningTests(unittest.TestCase):
    def _write_sources(self, root: Path):
        out = root / "memory" / "auto_edge_discovery_engine_r56" / "r57_15_dynamic_regime_hedge_replay_review_v2"
        out.mkdir(parents=True, exist_ok=True)
        (out / "r57_15_dynamic_regime_hedge_replay_review_v2_report.json").write_text(json.dumps({
            "r57_15_passed": True,
            "selected_regime_v2": "EXTREME_BULL",
            "m_btc_short_pct": 0.101174,
            "m_btc_session_pct": 2.631434,
            "breadth_percent": 100.0,
            "bull_total_score": 6,
            "funding_available": False,
            "short_momentum_score": 0,
            "selected_long_budget_usd": 500.0,
            "v2_replay_total_pnl_usd": 26.400804,
            "v2_replay_total_r": 0.264008,
            "v2_replay_profit_positive": True,
        }), encoding="utf-8")
        with (out / "r57_15_regime_v2_classification.csv").open("w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=["regime_v2","m_btc_session_pct","breadth_percent"])
            w.writeheader(); w.writerow({"regime_v2":"EXTREME_BULL","m_btc_session_pct":"2.631434","breadth_percent":"100"})
        with (out / "r57_15_replay_comparison.csv").open("w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=["symbol","net_pnl_usd"])
            w.writeheader(); w.writerow({"symbol":"BTCUSDT","net_pnl_usd":"10.5"})

    def test_contract_hardens_extreme_bull_without_activation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write_sources(root)
            cwd = Path.cwd()
            try:
                import os
                os.chdir(root)
                rep = mod.build_report(overwrite=True, progress=False)
            finally:
                os.chdir(cwd)
            self.assertTrue(rep["r57_16_passed"])
            self.assertEqual(rep["source_selected_regime_v2"], "EXTREME_BULL")
            self.assertTrue(rep["no_breadth_only_rule_created"])
            self.assertTrue(rep["extreme_bull_no_short_rule_created"])
            self.assertTrue(rep["profit_locking_hwm_created"])
            self.assertTrue(rep["runner_readiness_contract_created"])
            self.assertFalse(rep["activation_allowed"])
            self.assertFalse(rep["runner_start_allowed"])
            self.assertFalse(rep["real_order_request_created"])
            contract = json.loads((root / mod.REGIME_CONTRACT_JSON).read_text(encoding="utf-8"))
            self.assertFalse(contract["runner_start_allowed"])
            self.assertIn("breadth must never classify EXTREME_BULL", contract["regime_v2_rules"]["no_breadth_only"]["hard_rule"])

    def test_low_confidence_extreme_bull_keeps_500_long_ceiling(self):
        source = {"selected_regime_v2":"EXTREME_BULL","bull_total_score":6,"funding_available":False,"short_momentum_score":0}
        budget = mod.selected_budget_for(source)
        self.assertEqual(budget["confidence_tier"], "LOW")
        self.assertEqual(budget["short_budget_usd"], 0.0)
        self.assertEqual(budget["long_budget_usd"], 500.0)

    def test_high_confidence_requires_more_than_breadth(self):
        source = {"selected_regime_v2":"EXTREME_BULL","bull_total_score":8,"funding_available":True,"short_momentum_score":3}
        budget = mod.selected_budget_for(source)
        self.assertEqual(budget["confidence_tier"], "HIGH")
        self.assertEqual(budget["long_budget_usd"], 1500.0)

if __name__ == "__main__":
    unittest.main()
