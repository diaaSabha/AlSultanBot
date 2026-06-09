from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from research.smart_growth_decision_stack_integrity_no_leakage_review import (
    run_default_decision_stack_integrity_no_leakage_review,
)
from tools.audit_step_r10_2_decision_stack_integrity_no_leakage import run_audit


REQUIRED_COLUMNS = [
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


def _write_source_report(input_dir: Path, count: int) -> None:
    report = {
        "smart_growth_orchestrator_decision": "SMART_GROWTH_ORCHESTRATOR_VIRTUAL_TRADER_REVIEW_READY_FOR_REVIEW",
        "evaluated_decision_count": count,
        "real_data_only": True,
        "virtual_trader_only": True,
        "no_real_money_execution": True,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading_enabled": False,
        "next_paperbroker_activation_allowed": False,
        "next_live_readiness_allowed": False,
        "paper_trading_activation_allowed": False,
        "runtime_publish_allowed": False,
        "config_write_allowed": False,
        "network_used": False,
        "private_endpoint_used": False,
        "signed_request_used": False,
        "api_key_required": False,
    }
    (input_dir / "smart_growth_orchestrator_virtual_trader_review_report.json").write_text(
        json.dumps(report), encoding="utf-8"
    )


def _write_decisions(input_dir: Path, rows: list[dict[str, object]]) -> None:
    with (input_dir / "smart_growth_orchestrator_virtual_trader_decisions.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def _clean_row(candidate_id: str, decision: str = "WATCH_REVIEW_ONLY") -> dict[str, object]:
    return {
        "candidate_id": candidate_id,
        "symbol": "BTCUSDT",
        "timeframe": "15m",
        "source_family": "RSO_CMAB",
        "final_decision": decision,
        "stack_score": 0.61,
        "opportunity_score": 0.68,
        "market_context_score": 0.60,
        "risk_score": 0.20,
        "capital_score": 0.55,
        "leverage_score": 0.40,
        "exit_quality_score": 0.62,
        "confidence": 0.58,
        "expected_edge_score": 0.57,
        "paper_trade_review_only": decision == "PAPER_TRADE_REVIEW_ONLY",
        "watch_review_only": decision == "WATCH_REVIEW_ONLY",
        "skip_review_only": decision == "SKIP_REVIEW_ONLY",
        "scale_review_only": decision == "SCALE_REVIEW_ONLY",
        "no_real_order_request_created": True,
        "no_real_order_submitted": True,
        "decision_reason": "STACK_SCORE_ALLOWED_WATCH_BUT_TRADE_GATES_NOT_CONFIRMED",
    }


class DecisionStackIntegrityNoLeakageTests(unittest.TestCase):
    def test_audit_passes(self):
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS", report)

    def test_ready_when_source_decision_stack_is_clean(self):
        with tempfile.TemporaryDirectory() as src, tempfile.TemporaryDirectory() as out:
            input_dir = Path(src)
            rows = [_clean_row("a"), _clean_row("b", "PAPER_TRADE_REVIEW_ONLY")]
            _write_source_report(input_dir, len(rows))
            _write_decisions(input_dir, rows)

            report = run_default_decision_stack_integrity_no_leakage_review(
                input_dir=input_dir,
                output_dir=Path(out),
                overwrite=True,
                progress=False,
            )
            self.assertEqual(report["decision_stack_integrity_decision"], "DECISION_STACK_INTEGRITY_NO_LEAKAGE_REVIEW_READY_FOR_WALK_FORWARD")
            self.assertTrue(report["decision_input_schema_passed"])
            self.assertTrue(report["leakage_column_audit_passed"])
            self.assertFalse(report["post_trade_column_used_for_decision"])
            self.assertFalse(report["future_outcome_column_used_for_decision"])
            self.assertFalse(report["realized_pnl_used_for_decision"])
            self.assertEqual(report["blocker_summary"], [])
            self.assertFalse(report["paper_execution_enabled"])
            self.assertFalse(report["real_order_request_created"])
            self.assertFalse(report["real_order_submitted"])
            self.assertFalse(report["live_trading_enabled"])

    def test_blocks_post_trade_or_future_columns(self):
        with tempfile.TemporaryDirectory() as src, tempfile.TemporaryDirectory() as out:
            input_dir = Path(src)
            row = _clean_row("leaky")
            row["future_return_label"] = 1
            row["realized_pnl_points"] = 10.0
            _write_source_report(input_dir, 1)
            _write_decisions(input_dir, [row])

            report = run_default_decision_stack_integrity_no_leakage_review(
                input_dir=input_dir,
                output_dir=Path(out),
                overwrite=True,
                progress=False,
            )
            self.assertEqual(report["decision_stack_integrity_decision"], "DECISION_STACK_INTEGRITY_NO_LEAKAGE_REVIEW_HELD_FOR_REPAIR")
            self.assertFalse(report["leakage_column_audit_passed"])
            self.assertTrue(report["post_trade_column_used_for_decision"])
            self.assertTrue(report["future_outcome_column_used_for_decision"])
            self.assertTrue(report["realized_pnl_used_for_decision"])
            self.assertIn("POST_TRADE_OR_FUTURE_COLUMN_PRESENT_IN_DECISION_STACK", report["blocker_summary"])

    def test_missing_required_schema_blocks_review(self):
        with tempfile.TemporaryDirectory() as src, tempfile.TemporaryDirectory() as out:
            input_dir = Path(src)
            _write_source_report(input_dir, 1)
            with (input_dir / "smart_growth_orchestrator_virtual_trader_decisions.csv").open("w", encoding="utf-8", newline="") as handle:
                writer = csv.DictWriter(handle, fieldnames=["candidate_id", "symbol"])
                writer.writeheader()
                writer.writerow({"candidate_id": "x", "symbol": "BTCUSDT"})

            report = run_default_decision_stack_integrity_no_leakage_review(
                input_dir=input_dir,
                output_dir=Path(out),
                overwrite=True,
                progress=False,
            )
            self.assertFalse(report["decision_input_schema_passed"])
            self.assertIn("DECISION_INPUT_SCHEMA_MISSING_REQUIRED_COLUMNS", report["blocker_summary"])


if __name__ == "__main__":
    unittest.main()
