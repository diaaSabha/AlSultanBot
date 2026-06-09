from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from data import controlled_regime_aware_paper_runner_review_r57_17 as mod


class R5717ControlledRegimeAwarePaperRunnerReviewTests(unittest.TestCase):
    def _seed_sources(self, root: Path) -> Path:
        mem = root / "memory" / "auto_edge_discovery_engine_r56"
        r16 = mem / "r57_16_dynamic_regime_contract_hardening_runner_readiness"
        r15 = mem / "r57_15_dynamic_regime_hedge_replay_review_v2"
        r16.mkdir(parents=True)
        r15.mkdir(parents=True)
        (r16 / "r57_16_dynamic_regime_contract_hardening_runner_readiness_report.json").write_text(json.dumps({
            "r57_16_passed": True,
            "source_selected_regime_v2": "EXTREME_BULL",
            "selected_confidence_tier_from_r57_15": "LOW",
        }), encoding="utf-8")
        (r16 / "r57_16_regime_v2_hardened_contract.json").write_text(json.dumps({
            "selected_readiness_tier_from_r57_15": {
                "regime_v2": "EXTREME_BULL",
                "confidence_tier": "LOW",
                "short_budget_usd": 0.0,
                "long_budget_usd": 500.0,
                "max_positions": 5,
            }
        }), encoding="utf-8")
        with (r16 / "r57_16_confidence_budget_tiers.csv").open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=["regime_v2", "confidence_tier", "min_score", "required_conditions", "short_budget_usd", "long_budget_usd", "max_positions", "activation_note"])
            writer.writeheader()
            writer.writerow({"regime_v2": "EXTREME_BULL", "confidence_tier": "LOW", "min_score": 6, "required_conditions": "session+breadth", "short_budget_usd": 0, "long_budget_usd": 500, "max_positions": 5, "activation_note": "review"})
        with (r15 / "r57_15_replay_comparison.csv").open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=["symbol", "session_move_pct", "short_budget_usd", "long_budget_usd", "short_pnl_usd", "long_pnl_usd", "net_pnl_usd", "net_r"])
            writer.writeheader()
            writer.writerow({"symbol": "BTCUSDT", "session_move_pct": 2.0})
            writer.writerow({"symbol": "BNBUSDT", "session_move_pct": 1.0})
            writer.writerow({"symbol": "SOLUSDT", "session_move_pct": 3.0})
        return mem

    def test_runner_review_blocks_shorts_before_orders(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            mem = self._seed_sources(root)
            out = root / "out"
            rep = mod.build_runner_review(output_dir=out, memory_dir=mem, overwrite=True, cycles=2)
            self.assertTrue(rep["r57_17_passed"])
            self.assertEqual(rep["selected_regime_v2"], "EXTREME_BULL")
            self.assertEqual(rep["selected_short_budget_usd"], 0.0)
            self.assertGreater(rep["short_blocked_count"], 0)
            self.assertFalse(rep["paper_order_request_created"])
            self.assertFalse(rep["real_order_request_created"])
            self.assertFalse(rep["live_trading"])

    def test_ledger_has_regime_before_candidate_selection(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            mem = self._seed_sources(root)
            out = root / "out"
            mod.build_runner_review(output_dir=out, memory_dir=mem, overwrite=True, cycles=1)
            with (out / mod.RUNNER_DECISION_LEDGER_CSV.name).open(encoding="utf-8") as f:
                rows = list(csv.DictReader(f))
            self.assertTrue(rows)
            self.assertTrue(all(row["regime_evaluated_before_candidate_selection"] == "True" for row in rows))
            blocked = [r for r in rows if r["candidate_direction"] == "SHORT"]
            self.assertTrue(blocked)
            self.assertTrue(all(r["decision"] == "BLOCKED" for r in blocked))

    def test_hwm_and_contract_are_review_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            mem = self._seed_sources(root)
            out = root / "out"
            mod.build_runner_review(output_dir=out, memory_dir=mem, overwrite=True, cycles=1)
            contract = json.loads((out / mod.RUNNER_REVIEW_CONTRACT_JSON.name).read_text(encoding="utf-8"))
            self.assertTrue(contract["profit_locking_hwm_evaluated_before_new_exposure"])
            self.assertFalse(contract["runner_start_allowed"])
            self.assertFalse(contract["activation_allowed"])
            self.assertFalse(contract["paper_order_request_created"])


if __name__ == "__main__":
    unittest.main()
