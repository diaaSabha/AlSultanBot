from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from tools.audit_step_r10_3_decision_stack_walk_forward import run_audit
from research.smart_growth_decision_stack_walk_forward_review import run_default_decision_stack_walk_forward_review


def _write_json(path: Path, payload: dict) -> None:
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def _write_decisions(path: Path, scores: list[float], decisions: list[str] | None = None) -> None:
    import csv

    decisions = decisions or ["PAPER_TRADE_REVIEW_ONLY" if i % 5 == 0 else "WATCH_REVIEW_ONLY" for i in range(len(scores))]
    fieldnames = [
        "candidate_id",
        "symbol",
        "timeframe",
        "source_family",
        "final_decision",
        "stack_score",
        "opportunity_score",
        "market_context_score",
        "risk_score",
        "capital_score",
        "leverage_score",
        "exit_quality_score",
        "confidence",
        "expected_edge_score",
        "paper_trade_review_only",
        "watch_review_only",
        "skip_review_only",
        "scale_review_only",
        "no_real_order_request_created",
        "no_real_order_submitted",
        "decision_reason",
    ]
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for i, score in enumerate(scores):
            final_decision = decisions[i]
            writer.writerow({
                "candidate_id": f"c{i}",
                "symbol": "BTCUSDT" if i % 2 == 0 else "ETHUSDT",
                "timeframe": "15m" if i % 3 else "1h",
                "source_family": "TEST",
                "final_decision": final_decision,
                "stack_score": score,
                "opportunity_score": score,
                "market_context_score": 0.7,
                "risk_score": 0.2,
                "capital_score": 0.5,
                "leverage_score": 0.0,
                "exit_quality_score": 0.7,
                "confidence": 0.8,
                "expected_edge_score": 0.6,
                "paper_trade_review_only": str(final_decision == "PAPER_TRADE_REVIEW_ONLY"),
                "watch_review_only": str(final_decision == "WATCH_REVIEW_ONLY"),
                "skip_review_only": str(final_decision == "SKIP_REVIEW_ONLY"),
                "scale_review_only": str(final_decision == "SCALE_REVIEW_ONLY"),
                "no_real_order_request_created": "True",
                "no_real_order_submitted": "True",
                "decision_reason": "TEST_REASON",
            })


class DecisionStackWalkForwardReviewTests(unittest.TestCase):
    def test_audit_passes(self):
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS", report)

    def test_ready_when_source_windows_are_stable(self):
        with tempfile.TemporaryDirectory() as src, tempfile.TemporaryDirectory() as integrity, tempfile.TemporaryDirectory() as out:
            src_path = Path(src)
            integrity_path = Path(integrity)
            _write_json(src_path / "smart_growth_orchestrator_virtual_trader_review_report.json", {
                "smart_growth_orchestrator_decision": "SMART_GROWTH_ORCHESTRATOR_VIRTUAL_TRADER_REVIEW_READY_FOR_REVIEW",
                "evaluated_decision_count": 16,
                "real_order_request_created": False,
                "real_order_submitted": False,
                "live_trading_enabled": False,
                "network_used": False,
                "api_key_required": False,
                "private_endpoint_used": False,
                "signed_request_used": False,
                "config_write_allowed": False,
                "runtime_publish_allowed": False,
                "next_paperbroker_activation_allowed": False,
                "next_live_readiness_allowed": False,
            })
            _write_decisions(src_path / "smart_growth_orchestrator_virtual_trader_decisions.csv", [0.74, 0.70, 0.69, 0.72] * 4)
            _write_json(integrity_path / "decision_stack_integrity_no_leakage_review_report.json", {
                "decision_stack_integrity_decision": "DECISION_STACK_INTEGRITY_NO_LEAKAGE_REVIEW_READY_FOR_WALK_FORWARD",
                "leakage_column_audit_passed": True,
                "post_trade_column_used_for_decision": False,
                "paper_execution_enabled": False,
                "paperbroker_activation_allowed": False,
                "paper_order_request_created": False,
                "real_order_request_created": False,
                "real_order_submitted": False,
                "live_trading_enabled": False,
                "network_used": False,
                "api_key_required": False,
                "private_endpoint_used": False,
                "signed_request_used": False,
                "config_write_allowed": False,
                "runtime_publish_allowed": False,
                "next_paperbroker_activation_allowed": False,
                "next_live_readiness_allowed": False,
            })
            result = run_default_decision_stack_walk_forward_review(src_path, integrity_path, Path(out), window_count=4)
            self.assertEqual(result["decision_stack_walk_forward_decision"], "DECISION_STACK_WALK_FORWARD_REVIEW_READY_FOR_MONTE_CARLO")
            self.assertTrue(result["decision_stability_review_created"])
            self.assertTrue(result["decision_stability_passed"])
            self.assertTrue(result["window_distribution_created"])
            self.assertTrue(result["oos_degradation_review_created"])
            self.assertFalse(result["real_order_request_created"])
            self.assertFalse(result["live_trading_enabled"])

    def test_blocks_when_integrity_report_is_missing(self):
        with tempfile.TemporaryDirectory() as src, tempfile.TemporaryDirectory() as integrity, tempfile.TemporaryDirectory() as out:
            src_path = Path(src)
            _write_json(src_path / "smart_growth_orchestrator_virtual_trader_review_report.json", {
                "smart_growth_orchestrator_decision": "SMART_GROWTH_ORCHESTRATOR_VIRTUAL_TRADER_REVIEW_READY_FOR_REVIEW",
            })
            _write_decisions(src_path / "smart_growth_orchestrator_virtual_trader_decisions.csv", [0.7] * 8)
            result = run_default_decision_stack_walk_forward_review(src_path, Path(integrity), Path(out), window_count=4)
            self.assertIn("SOURCE_INTEGRITY_REPORT_NOT_FOUND", result["blocker_summary"])
            self.assertEqual(result["decision_stack_walk_forward_decision"], "DECISION_STACK_WALK_FORWARD_REVIEW_HELD_FOR_REPAIR")

    def test_blocks_when_window_stability_fails(self):
        with tempfile.TemporaryDirectory() as src, tempfile.TemporaryDirectory() as integrity, tempfile.TemporaryDirectory() as out:
            src_path = Path(src)
            integrity_path = Path(integrity)
            _write_json(src_path / "smart_growth_orchestrator_virtual_trader_review_report.json", {
                "smart_growth_orchestrator_decision": "SMART_GROWTH_ORCHESTRATOR_VIRTUAL_TRADER_REVIEW_READY_FOR_REVIEW",
                "next_paperbroker_activation_allowed": False,
                "next_live_readiness_allowed": False,
            })
            _write_decisions(src_path / "smart_growth_orchestrator_virtual_trader_decisions.csv", [0.95] * 4 + [0.10] * 4)
            _write_json(integrity_path / "decision_stack_integrity_no_leakage_review_report.json", {
                "decision_stack_integrity_decision": "DECISION_STACK_INTEGRITY_NO_LEAKAGE_REVIEW_READY_FOR_WALK_FORWARD",
                "leakage_column_audit_passed": True,
                "post_trade_column_used_for_decision": False,
                "next_paperbroker_activation_allowed": False,
                "next_live_readiness_allowed": False,
            })
            result = run_default_decision_stack_walk_forward_review(src_path, integrity_path, Path(out), window_count=2)
            self.assertFalse(result["decision_stability_passed"])
            self.assertIn("DECISION_STACK_WINDOW_STABILITY_REVIEW_FAILED", result["blocker_summary"])


if __name__ == "__main__":
    unittest.main()
