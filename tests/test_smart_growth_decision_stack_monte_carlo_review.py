from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from research.smart_growth_decision_stack_monte_carlo_review import (
    READY_DECISION,
    run_default_decision_stack_monte_carlo_review,
)
from tools.audit_step_r10_4_decision_stack_monte_carlo import run_audit


def _write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload), encoding="utf-8")


def _write_decisions(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "symbol,timeframe,decision,stack_score,blocked_reason\n"
        "BTCUSDT,15m,PAPER_TRADE_CANDIDATE,0.78,NONE\n"
        "ETHUSDT,15m,WATCH,0.63,NONE\n"
        "SOLUSDT,1h,SKIP_NO_EDGE,0.34,LOW_SCORE\n"
        "BNBUSDT,1h,WATCH,0.61,NONE\n"
        "LINKUSDT,15m,PAPER_TRADE_CANDIDATE,0.76,NONE\n",
        encoding="utf-8",
    )


class DecisionStackMonteCarloReviewTests(unittest.TestCase):
    def test_audit_passes(self):
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS", report)
        self.assertFalse(report["real_order_request_created"])
        self.assertFalse(report["live_trading_enabled"])

    def test_ready_when_decision_stack_is_noise_robust(self):
        with tempfile.TemporaryDirectory() as src, tempfile.TemporaryDirectory() as wf, tempfile.TemporaryDirectory() as out:
            src_path = Path(src)
            wf_path = Path(wf)
            _write_json(src_path / "smart_growth_orchestrator_virtual_trader_review_report.json", {
                "smart_growth_orchestrator_decision": "SMART_GROWTH_ORCHESTRATOR_VIRTUAL_TRADER_REVIEW_READY_FOR_REVIEW",
                "smart_growth_orchestrator_integrated": True,
            })
            _write_decisions(src_path / "smart_growth_orchestrator_decisions.csv")
            _write_json(wf_path / "decision_stack_walk_forward_review_report.json", {
                "decision_stack_walk_forward_decision": "DECISION_STACK_WALK_FORWARD_REVIEW_READY_FOR_MONTE_CARLO",
                "decision_stability_passed": True,
            })
            result = run_default_decision_stack_monte_carlo_review(
                source_dir=src_path,
                walk_forward_dir=wf_path,
                output_dir=Path(out),
                overwrite=True,
                monte_carlo_runs=64,
            )
            self.assertEqual(result["decision_stack_monte_carlo_decision"], READY_DECISION)
            self.assertGreaterEqual(result["monte_carlo_pass_share_percent"], 80.0)
            self.assertTrue(result["candidate_survival_rate_created"])
            self.assertFalse(result["paper_execution_enabled"])
            self.assertFalse(result["real_order_submitted"])

    def test_blocks_when_walk_forward_report_missing(self):
        with tempfile.TemporaryDirectory() as src, tempfile.TemporaryDirectory() as wf, tempfile.TemporaryDirectory() as out:
            src_path = Path(src)
            _write_json(src_path / "smart_growth_orchestrator_virtual_trader_review_report.json", {
                "smart_growth_orchestrator_decision": "SMART_GROWTH_ORCHESTRATOR_VIRTUAL_TRADER_REVIEW_READY_FOR_REVIEW",
                "smart_growth_orchestrator_integrated": True,
            })
            _write_decisions(src_path / "smart_growth_orchestrator_decisions.csv")
            result = run_default_decision_stack_monte_carlo_review(
                source_dir=src_path,
                walk_forward_dir=Path(wf),
                output_dir=Path(out),
                overwrite=True,
                monte_carlo_runs=64,
            )
            self.assertIn("SOURCE_WALK_FORWARD_REPORT_NOT_READY", result["blocker_summary"])
            self.assertFalse(result["next_paperbroker_activation_allowed"])

    def test_blocks_when_run_count_below_minimum(self):
        with tempfile.TemporaryDirectory() as src, tempfile.TemporaryDirectory() as wf, tempfile.TemporaryDirectory() as out:
            src_path = Path(src)
            wf_path = Path(wf)
            _write_json(src_path / "smart_growth_orchestrator_virtual_trader_review_report.json", {
                "smart_growth_orchestrator_decision": "SMART_GROWTH_ORCHESTRATOR_VIRTUAL_TRADER_REVIEW_READY_FOR_REVIEW",
                "smart_growth_orchestrator_integrated": True,
            })
            _write_decisions(src_path / "smart_growth_orchestrator_decisions.csv")
            _write_json(wf_path / "decision_stack_walk_forward_review_report.json", {
                "decision_stack_walk_forward_decision": "DECISION_STACK_WALK_FORWARD_REVIEW_READY_FOR_MONTE_CARLO",
                "decision_stability_passed": True,
            })
            result = run_default_decision_stack_monte_carlo_review(
                source_dir=src_path,
                walk_forward_dir=wf_path,
                output_dir=Path(out),
                overwrite=True,
                monte_carlo_runs=5,
            )
            self.assertIn("MONTE_CARLO_RUN_COUNT_BELOW_MINIMUM", result["blocker_summary"])


if __name__ == "__main__":
    unittest.main()
