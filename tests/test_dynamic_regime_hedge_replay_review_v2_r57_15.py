from __future__ import annotations
import csv
import json
import tempfile
import unittest
from pathlib import Path

from data import dynamic_regime_hedge_replay_review_v2_r57_15 as mod


class R5715DynamicRegimeHedgeReplayReviewV2Tests(unittest.TestCase):
    def _write_sources(self, root: Path):
        mem = root / "memory" / "auto_edge_discovery_engine_r56"
        r13 = mem / "r57_13_early_stopped_portfolio_failure_attribution_review"
        r14 = mem / "r57_14_dynamic_regime_symbol_matched_hedge_repair"
        r13.mkdir(parents=True, exist_ok=True)
        r14.mkdir(parents=True, exist_ok=True)
        (mem / "r57_12_24h_controlled_paper_portfolio_observation_report.json").write_text(json.dumps({
            "total_session_pnl_usd": -2085.9466,
            "total_session_r": -20.859466,
            "r57_12_r1_passed": True,
        }), encoding="utf-8")
        (r13 / "r57_13_failure_attribution_report.json").write_text(json.dumps({
            "btc_observed_move_pct": 2.631434,
            "dynamic_hedge_required": True,
            "symbol_matched_hedge_required": True,
        }), encoding="utf-8")
        (r14 / "r57_14_dynamic_regime_symbol_matched_hedge_repair_report.json").write_text(json.dumps({
            "M_btc_pct": 0.101174,
            "breadth_percent": 100.0,
            "funding_divergence_pct": 0.0,
            "funding_divergence_source": "UNAVAILABLE_NEUTRAL_PROXY",
            "dynamic_replay_total_pnl_usd": -259.7836,
            "dynamic_replay_total_r": -2.597836,
        }), encoding="utf-8")
        with (r14 / "r57_14_regime_classification.csv").open("w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=["regime", "M_btc_pct", "breadth_percent", "symbol_moves_pct_json"])
            w.writeheader()
            w.writerow({
                "regime": "BULL",
                "M_btc_pct": "0.101174",
                "breadth_percent": "100.0",
                "symbol_moves_pct_json": json.dumps({"BTCUSDT": 2.631434, "BNBUSDT": 2.686318, "SOLUSDT": 5.251216}),
            })
        return mem

    def test_regime_v2_detects_extreme_bull_from_session_momentum(self):
        out = mod.classify_regime_v2(m_btc_short_pct=0.101174, m_btc_session_pct=2.631434, breadth_percent=100.0)
        self.assertEqual(out["regime_v2"], "EXTREME_BULL")
        self.assertEqual(out["bull_total_score"], 6)

    def test_build_report_improves_over_r57_14_and_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            self._write_sources(Path(tmp))
            rep = mod.build_report(Path(tmp))
            self.assertTrue(rep["r57_15_passed"])
            self.assertEqual(rep["selected_regime_v2"], "EXTREME_BULL")
            self.assertFalse(rep["activation_allowed"])
            self.assertFalse(rep["real_order_request_created"])
            self.assertFalse(rep["live_trading"])
            self.assertGreater(rep["v2_replay_vs_source_improvement_pnl_usd"], 0)
            self.assertGreater(rep["v2_replay_vs_r57_14_improvement_pnl_usd"], 0)
            self.assertTrue((Path(tmp) / mod.REPORT_JSON).exists() or (Path(tmp) / "memory" / "auto_edge_discovery_engine_r56" / "r57_15_dynamic_regime_hedge_replay_review_v2" / "r57_15_dynamic_regime_hedge_replay_review_v2_report.json").exists())

    def test_replay_no_short_in_extreme_bull(self):
        moves = {"BTCUSDT": 2.631434, "BNBUSDT": 2.686318, "SOLUSDT": 5.251216}
        rows, pnl, r = mod.replay_from_session_moves(moves, mod.BUDGETS_V2["EXTREME_BULL"])
        self.assertTrue(all(row["short_budget_usd"] == 0.0 for row in rows))
        self.assertGreater(pnl, 0.0)
        self.assertAlmostEqual(r, pnl / 100.0, places=6)

if __name__ == "__main__":
    unittest.main()
