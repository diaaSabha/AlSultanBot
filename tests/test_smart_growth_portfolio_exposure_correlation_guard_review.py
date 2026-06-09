from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from research.smart_growth_portfolio_exposure_correlation_guard_review import (
    DECISION_READY,
    RISK_APPROVED,
    RISK_BLOCKED_PORTFOLIO_HEAT,
    RISK_REDUCED_PORTFOLIO_EXPOSURE,
    run_portfolio_exposure_correlation_guard_review,
    run_default_portfolio_exposure_correlation_guard_review,
)
from tools.audit_step_r11_2_portfolio_exposure_correlation_guard import run_audit


class PortfolioExposureCorrelationGuardReviewTests(unittest.TestCase):
    def _write_source(self, root: Path, rows: list[dict]) -> tuple[Path, Path]:
        source = root / "risk"
        stress = root / "stress"
        source.mkdir()
        stress.mkdir()
        (source / "risk_capital_layer_report.json").write_text(
            json.dumps({
                "risk_capital_layer_decision": "DYNAMIC_RISK_CAPITAL_LAYER_READY_FOR_STRESS_TEST",
                "risk_decision_created": True,
                "capital_decision_created": True,
            }),
            encoding="utf-8",
        )
        (stress / "risk_capital_stress_test_report.json").write_text(
            json.dumps({
                "risk_capital_stress_test_decision": "RISK_CAPITAL_STRESS_TEST_READY_FOR_PORTFOLIO_GUARD_REVIEW",
                "risk_blocks_bad_conditions": True,
            }),
            encoding="utf-8",
        )
        with (source / "risk_capital_decisions.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=[
                "decision_id",
                "symbol",
                "timeframe",
                "market_state",
                "rule_family",
                "risk_decision",
                "capital_decision",
                "final_capital_allocation_percent",
            ])
            writer.writeheader()
            writer.writerows(rows)
        return source, stress

    def test_ready_when_portfolio_exposure_is_controlled(self):
        rows = [
            {"decision_id": "A", "symbol": "BTCUSDT", "timeframe": "1h", "market_state": "BREAKOUT_EXPANSION", "rule_family": "RSO_A", "risk_decision": "RISK_APPROVED", "capital_decision": "CAPITAL_APPROVED", "final_capital_allocation_percent": "0.40"},
            {"decision_id": "B", "symbol": "ETHUSDT", "timeframe": "4h", "market_state": "RANGE_ROTATION", "rule_family": "RSO_B", "risk_decision": "RISK_APPROVED", "capital_decision": "CAPITAL_APPROVED", "final_capital_allocation_percent": "0.35"},
            {"decision_id": "C", "symbol": "SOLUSDT", "timeframe": "15m", "market_state": "DEFENSIVE", "rule_family": "RSO_C", "risk_decision": "RISK_APPROVED", "capital_decision": "CAPITAL_APPROVED", "final_capital_allocation_percent": "0.25"},
        ]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source, stress = self._write_source(root, rows)
            report = run_portfolio_exposure_correlation_guard_review(
                source_dir=source,
                stress_dir=stress,
                output_dir=root / "out",
                overwrite=True,
                limits={
                    "max_portfolio_heat_percent": 5.0,
                    "max_symbol_share_percent": 100.0,
                    "max_timeframe_share_percent": 100.0,
                    "max_market_state_share_percent": 100.0,
                    "max_rule_family_share_percent": 100.0,
                    "max_correlation_proxy_score": 0.95,
                },
            )
            self.assertEqual(report["portfolio_guard_decision"], DECISION_READY)
            self.assertTrue(report["portfolio_exposure_guard_passed"])
            self.assertTrue(report["correlation_risk_guard_passed"])
            self.assertTrue(report["risk_final_authority"])
            self.assertFalse(report["paper_execution_enabled"])
            self.assertFalse(report["real_order_submitted"])
            self.assertEqual(report["blocker_summary"], [])

    def test_blocks_when_portfolio_heat_exceeds_limit(self):
        rows = [
            {"decision_id": "A", "symbol": "BTCUSDT", "timeframe": "1h", "market_state": "BREAKOUT_EXPANSION", "rule_family": "RSO_A", "risk_decision": "RISK_APPROVED", "capital_decision": "CAPITAL_APPROVED", "final_capital_allocation_percent": "2.0"},
            {"decision_id": "B", "symbol": "ETHUSDT", "timeframe": "1h", "market_state": "BREAKOUT_EXPANSION", "rule_family": "RSO_A", "risk_decision": "RISK_APPROVED", "capital_decision": "CAPITAL_APPROVED", "final_capital_allocation_percent": "2.0"},
        ]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source, stress = self._write_source(root, rows)
            report = run_portfolio_exposure_correlation_guard_review(
                source_dir=source,
                stress_dir=stress,
                output_dir=root / "out",
                overwrite=True,
                limits={"max_portfolio_heat_percent": 1.0, "max_symbol_share_percent": 100.0, "max_timeframe_share_percent": 100.0, "max_market_state_share_percent": 100.0, "max_rule_family_share_percent": 100.0, "max_correlation_proxy_score": 0.95},
            )
            self.assertIn("PORTFOLIO_EXPOSURE_GUARD_FAILED", report["blocker_summary"])

    def test_reduces_when_correlation_proxy_is_high(self):
        rows = [
            {"decision_id": "A", "symbol": "BTCUSDT", "timeframe": "15m", "market_state": "BREAKOUT_EXPANSION", "rule_family": "RSO_A", "risk_decision": "RISK_APPROVED", "capital_decision": "CAPITAL_APPROVED", "final_capital_allocation_percent": "0.20"},
            {"decision_id": "B", "symbol": "ETHUSDT", "timeframe": "15m", "market_state": "BREAKOUT_EXPANSION", "rule_family": "RSO_A", "risk_decision": "RISK_APPROVED", "capital_decision": "CAPITAL_APPROVED", "final_capital_allocation_percent": "0.20"},
        ]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source, stress = self._write_source(root, rows)
            report = run_portfolio_exposure_correlation_guard_review(
                source_dir=source,
                stress_dir=stress,
                output_dir=root / "out",
                overwrite=True,
                limits={
                    "max_portfolio_heat_percent": 10.0,
                    "max_symbol_share_percent": 100.0,
                    "max_timeframe_share_percent": 100.0,
                    "max_market_state_share_percent": 100.0,
                    "max_rule_family_share_percent": 100.0,
                    "reduce_correlation_proxy_score": 0.10,
                    "max_correlation_proxy_score": 0.95,
                },
            )
            decisions = list(csv.DictReader((root / "out" / "portfolio_guard_decisions.csv").open(encoding="utf-8")))
            self.assertTrue(any(row["portfolio_guard_decision"] == RISK_REDUCED_PORTFOLIO_EXPOSURE for row in decisions))
            self.assertTrue(report["correlation_risk_guard_passed"])

    def test_audit_passes(self):
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS", report)

    def test_default_runner_exists(self):
        self.assertTrue(callable(run_default_portfolio_exposure_correlation_guard_review))


if __name__ == "__main__":
    unittest.main()
