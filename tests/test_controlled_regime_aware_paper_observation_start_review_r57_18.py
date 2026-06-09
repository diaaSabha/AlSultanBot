from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from data import controlled_regime_aware_paper_observation_start_review_r57_18 as mod
from tools.audit_r57_18_controlled_regime_aware_paper_observation_start_review import run_audit


class R5718ControlledRegimeAwarePaperObservationStartReviewTests(unittest.TestCase):
    def _seed_r57_17(self, root: Path) -> Path:
        mem = root / "r57_17_controlled_regime_aware_paper_runner_review"
        mem.mkdir(parents=True, exist_ok=True)
        report = {
            "r57_17_passed": True,
            "selected_regime_v2": "EXTREME_BULL",
            "selected_confidence_tier": "LOW",
            "selected_short_budget_usd": 0.0,
            "selected_long_budget_usd": 500.0,
            "max_positions": 5,
            "regime_evaluated_before_candidate_selection": True,
            "profit_locking_hwm_evaluated": True,
            "regime_aware_circuit_breaker_applied": True,
            "private_endpoint_used": False,
            "signed_request_used": False,
            "order_endpoint_used": False,
        }
        (mem / "r57_17_controlled_regime_aware_paper_runner_review_report.json").write_text(json.dumps(report), encoding="utf-8")
        ledger_rows = [
            {"cycle_id": "1", "symbol": "BTCUSDT", "regime_v2": "EXTREME_BULL", "confidence_tier": "LOW", "regime_evaluated_before_candidate_selection": "True", "candidate_direction": "SHORT", "decision": "BLOCKED", "reason": "EXTREME_BULL_NO_NEW_SHORT_RULE", "applied_budget_usd": "0", "session_move_pct": "2.63", "preview_pnl_usd": "0", "hwm_multiplier": "1", "cycle_loss_limit_r": "-0.5", "paper_order_request_created": "False", "real_order_request_created": "False"},
            {"cycle_id": "1", "symbol": "BTCUSDT", "regime_v2": "EXTREME_BULL", "confidence_tier": "LOW", "regime_evaluated_before_candidate_selection": "True", "candidate_direction": "LONG", "decision": "PREVIEW_ACCEPTED_NO_ORDER", "reason": "REGIME_CONFIDENCE_BUDGET_PREVIEW_ONLY", "applied_budget_usd": "250", "session_move_pct": "2.63", "preview_pnl_usd": "13.15", "hwm_multiplier": "1", "cycle_loss_limit_r": "-0.5", "paper_order_request_created": "False", "real_order_request_created": "False"},
            {"cycle_id": "1", "symbol": "BNBUSDT", "regime_v2": "EXTREME_BULL", "confidence_tier": "LOW", "regime_evaluated_before_candidate_selection": "True", "candidate_direction": "LONG", "decision": "PREVIEW_ACCEPTED_NO_ORDER", "reason": "REGIME_CONFIDENCE_BUDGET_PREVIEW_ONLY", "applied_budget_usd": "125", "session_move_pct": "2.68", "preview_pnl_usd": "6.71", "hwm_multiplier": "1", "cycle_loss_limit_r": "-0.5", "paper_order_request_created": "False", "real_order_request_created": "False"},
            {"cycle_id": "1", "symbol": "SOLUSDT", "regime_v2": "EXTREME_BULL", "confidence_tier": "LOW", "regime_evaluated_before_candidate_selection": "True", "candidate_direction": "LONG", "decision": "PREVIEW_ACCEPTED_NO_ORDER", "reason": "REGIME_CONFIDENCE_BUDGET_PREVIEW_ONLY", "applied_budget_usd": "125", "session_move_pct": "5.25", "preview_pnl_usd": "13.12", "hwm_multiplier": "1", "cycle_loss_limit_r": "-0.5", "paper_order_request_created": "False", "real_order_request_created": "False"},
        ]
        with (mem / "r57_17_runner_decision_ledger.csv").open("w", encoding="utf-8", newline="") as fh:
            writer = csv.DictWriter(fh, fieldnames=list(ledger_rows[0].keys()))
            writer.writeheader(); writer.writerows(ledger_rows)
        safety_rows = [
            {"check": "PUBLIC_DATA_PAPER_ONLY", "passed": "True", "detail": "review-only"},
            {"check": "REGIME_BEFORE_CANDIDATE_SELECTION", "passed": "True", "detail": "ok"},
        ]
        with (mem / "r57_17_safety_boundary_review.csv").open("w", encoding="utf-8", newline="") as fh:
            writer = csv.DictWriter(fh, fieldnames=["check", "passed", "detail"])
            writer.writeheader(); writer.writerows(safety_rows)
        return root

    def test_audit_passes(self):
        self.assertEqual(run_audit(Path("."))["overall_status"], "PASS")

    def test_build_report_creates_review_without_starting_runner(self):
        with tempfile.TemporaryDirectory() as tmp:
            memory_root = self._seed_r57_17(Path(tmp) / "memory" / "auto_edge_discovery_engine_r56")
            rep = mod.build_report(memory_root, cycles=3, operator_id="TEST_OPERATOR")
            self.assertTrue(rep["r57_18_passed"])
            self.assertTrue(rep["observation_start_review_passed"])
            self.assertFalse(rep["runner_start_allowed"])
            self.assertFalse(rep["paper_order_request_created"])
            self.assertFalse(rep["real_order_request_created"])
            self.assertEqual(rep["selected_regime_v2"], "EXTREME_BULL")
            self.assertEqual(rep["accepted_preview_position_count"], 3)
            self.assertLessEqual(rep["preview_budget_total_usd"], 500.0)

    def test_missing_source_holds(self):
        with tempfile.TemporaryDirectory() as tmp:
            rep = mod.build_report(Path(tmp) / "memory" / "auto_edge_discovery_engine_r56", cycles=1)
            self.assertFalse(rep["r57_18_passed"])
            self.assertIn("SOURCE_R57_17_LOADED", rep["blocker_summary"])
            self.assertFalse(rep["runner_start_allowed"])


if __name__ == "__main__":
    unittest.main()
