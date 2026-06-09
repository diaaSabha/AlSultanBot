from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from research.dynamic_exit_plan_contract_arbitration_review import (
    CONTRACT_BREACHED_TIME_DECAY,
    CONTRACT_EMERGENCY_VOLATILITY,
    EXECUTION_REVIEW,
    VETO_EXIT,
)
from research.exit_contract_stress_test_review import (
    DECISION_READY,
    STRESS_SCENARIOS,
    evaluate_exit_stress_scenario,
    run_default_exit_contract_stress_test_review,
    run_exit_contract_stress_test_review,
)
from tools.audit_step_r12_1_exit_contract_stress_test import run_audit


class ExitContractStressTestReviewTests(unittest.TestCase):
    def test_time_decay_failure_scenario_passes(self):
        scenario = next(item for item in STRESS_SCENARIOS if item["stress_scenario_id"] == "TIME_DECAY_FAILURE")
        result = evaluate_exit_stress_scenario({"source_decision_id": "A"}, scenario)
        self.assertTrue(result.stress_passed)
        self.assertEqual(result.stressed_contract_status, CONTRACT_BREACHED_TIME_DECAY)
        self.assertEqual(result.arbitration_verdict, EXECUTION_REVIEW)
        self.assertTrue(result.no_market_close_created)
        self.assertFalse(result.real_order_submitted)

    def test_volatility_shock_scenario_passes(self):
        scenario = next(item for item in STRESS_SCENARIOS if item["stress_scenario_id"] == "VOLATILITY_SHOCK")
        result = evaluate_exit_stress_scenario({"source_decision_id": "A"}, scenario)
        self.assertTrue(result.stress_passed)
        self.assertEqual(result.stressed_contract_status, CONTRACT_EMERGENCY_VOLATILITY)

    def test_false_breach_whipsaw_veto_scenario_passes(self):
        scenario = next(item for item in STRESS_SCENARIOS if item["stress_scenario_id"] == "FALSE_BREACH_WHIPSAW")
        result = evaluate_exit_stress_scenario({"source_decision_id": "A"}, scenario)
        self.assertTrue(result.stress_passed)
        self.assertEqual(result.arbitration_verdict, VETO_EXIT)

    def _write_source(self, root: Path) -> Path:
        source = root / "source"
        source.mkdir()
        (source / "dynamic_exit_plan_contract_arbitration_report.json").write_text(
            json.dumps({
                "dynamic_exit_contract_decision": "DYNAMIC_EXIT_CONTRACT_READY_FOR_EXIT_STRESS_TEST",
                "exit_contract_created": True,
            }),
            encoding="utf-8",
        )
        rows = [
            {
                "exit_contract_id": "DEPC-A",
                "source_decision_id": "A",
                "symbol": "BTCUSDT",
                "timeframe": "1h",
                "market_state": "BREAKOUT_EXPANSION",
                "rule_family": "RSO_A",
                "entry_reference_price": "100",
            },
            {
                "exit_contract_id": "DEPC-B",
                "source_decision_id": "B",
                "symbol": "ETHUSDT",
                "timeframe": "4h",
                "market_state": "RANGE_ROTATION",
                "rule_family": "RSO_B",
                "entry_reference_price": "101",
            },
        ]
        with (source / "dynamic_exit_contracts.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)
        return source

    def test_full_review_ready_and_no_execution(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = self._write_source(root)
            report = run_exit_contract_stress_test_review(
                source_dir=source,
                output_dir=root / "out",
                overwrite=True,
                max_source_contracts=2,
            )
            self.assertEqual(report["exit_contract_stress_decision"], DECISION_READY)
            self.assertTrue(report["time_decay_failure_tested"])
            self.assertTrue(report["volatility_shock_tested"])
            self.assertTrue(report["liquidity_collapse_tested"])
            self.assertTrue(report["false_breach_whipsaw_tested"])
            self.assertTrue(report["conviction_drop_tested"])
            self.assertTrue(report["orderflow_reversal_proxy_tested"])
            self.assertTrue(report["arbitration_consistency_passed"])
            self.assertTrue(report["verdict_coverage_passed"])
            self.assertTrue(report["no_market_close_created"])
            self.assertFalse(report["paper_execution_enabled"])
            self.assertFalse(report["real_order_submitted"])

    def test_audit_passes(self):
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS", report)

    def test_default_runner_exists(self):
        self.assertTrue(callable(run_default_exit_contract_stress_test_review))


if __name__ == "__main__":
    unittest.main()
