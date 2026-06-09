from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from research.dynamic_exit_plan_contract_arbitration_review import (
    CONTRACT_BREACHED_TIME_DECAY,
    CONTRACT_EMERGENCY_VOLATILITY,
    DECISION_READY,
    EXECUTION_REVIEW,
    PROBATION_TRAILING,
    VETO_EXIT,
    create_exit_contract,
    run_default_dynamic_exit_plan_contract_arbitration_review,
    run_dynamic_exit_plan_contract_arbitration_review,
)
from tools.audit_step_r12_dynamic_exit_plan_contract_arbitration import run_audit


class DynamicExitPlanContractArbitrationReviewTests(unittest.TestCase):
    def test_time_decay_clause_breaches_after_15_candles_without_1r(self):
        row = {
            "decision_id": "A",
            "elapsed_candle_count": "15",
            "current_unrealized_r": "0.25",
            "baseline_sigma": "0.02",
            "current_sigma": "0.02",
            "liquidity_wall_proxy": "0.8",
        }
        contract = create_exit_contract(row)
        self.assertEqual(contract.contract_status, CONTRACT_BREACHED_TIME_DECAY)
        self.assertTrue(contract.time_decay_breached)

    def test_volatility_clause_enters_emergency_above_2sigma(self):
        row = {
            "decision_id": "A",
            "elapsed_candle_count": "3",
            "current_unrealized_r": "0.2",
            "baseline_sigma": "0.02",
            "current_sigma": "0.05",
            "liquidity_wall_proxy": "0.8",
        }
        contract = create_exit_contract(row)
        self.assertEqual(contract.contract_status, CONTRACT_EMERGENCY_VOLATILITY)
        self.assertTrue(contract.volatility_emergency_breached)

    def test_arbitrator_vetoes_exit_when_conviction_and_orderflow_are_strong(self):
        row = {
            "decision_id": "A",
            "elapsed_candle_count": "18",
            "current_unrealized_r": "0.10",
            "conviction_score_proxy": "0.95",
            "orderflow_imbalance_proxy": "0.95",
            "baseline_sigma": "0.02",
            "current_sigma": "0.02",
            "liquidity_wall_proxy": "0.8",
        }
        contract = create_exit_contract(row)
        self.assertEqual(contract.arbitration_verdict, VETO_EXIT)
        self.assertTrue(contract.no_market_close_created)
        self.assertFalse(contract.order_created)

    def test_arbitrator_probation_when_score_is_middle(self):
        row = {
            "decision_id": "A",
            "elapsed_candle_count": "18",
            "current_unrealized_r": "0.10",
            "conviction_score_proxy": "0.55",
            "orderflow_imbalance_proxy": "0.55",
            "baseline_sigma": "0.02",
            "current_sigma": "0.02",
            "liquidity_wall_proxy": "0.8",
        }
        contract = create_exit_contract(row)
        self.assertEqual(contract.arbitration_verdict, PROBATION_TRAILING)
        self.assertEqual(contract.trailing_aggressiveness, "AGGRESSIVE")

    def test_arbitrator_execution_review_when_score_is_weak(self):
        row = {
            "decision_id": "A",
            "elapsed_candle_count": "18",
            "current_unrealized_r": "0.10",
            "conviction_score_proxy": "0.10",
            "orderflow_imbalance_proxy": "0.10",
            "baseline_sigma": "0.02",
            "current_sigma": "0.02",
            "liquidity_wall_proxy": "0.8",
        }
        contract = create_exit_contract(row)
        self.assertEqual(contract.arbitration_verdict, EXECUTION_REVIEW)
        self.assertEqual(contract.exit_action_review, "EXECUTION_REVIEW_NO_MARKET_CLOSE_CREATED")
        self.assertFalse(contract.real_order_submitted)

    def _write_source(self, root: Path) -> Path:
        source = root / "source"
        source.mkdir()
        (source / "institutional_risk_formula_compliance_report.json").write_text(
            json.dumps({
                "institutional_risk_formula_decision": "INSTITUTIONAL_RISK_FORMULA_COMPLIANCE_READY_FOR_EXIT_CONTRACT_REVIEW",
                "formula_compliance_passed": True,
            }),
            encoding="utf-8",
        )
        rows = [
            {"decision_id": "A", "symbol": "BTCUSDT", "timeframe": "1h", "market_state": "BREAKOUT_EXPANSION", "rule_family": "RSO_A", "current_unrealized_r": "0.20", "elapsed_candle_count": "16", "baseline_sigma": "0.02", "current_sigma": "0.02", "liquidity_wall_proxy": "0.8", "conviction_score_proxy": "0.95", "orderflow_imbalance_proxy": "0.95"},
            {"decision_id": "B", "symbol": "ETHUSDT", "timeframe": "4h", "market_state": "RANGE_ROTATION", "rule_family": "RSO_B", "current_unrealized_r": "1.20", "elapsed_candle_count": "6", "baseline_sigma": "0.02", "current_sigma": "0.02", "liquidity_wall_proxy": "0.8", "conviction_score_proxy": "0.50", "orderflow_imbalance_proxy": "0.50"},
        ]
        with (source / "institutional_risk_formula_compliance_decisions.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)
        return source

    def test_review_ready_and_no_execution(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = self._write_source(root)
            report = run_dynamic_exit_plan_contract_arbitration_review(
                source_dir=source,
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertEqual(report["dynamic_exit_contract_decision"], DECISION_READY)
            self.assertTrue(report["exit_contract_created"])
            self.assertTrue(report["time_decay_clause_created"])
            self.assertTrue(report["volatility_clause_created"])
            self.assertTrue(report["liquidity_clause_proxy_created"])
            self.assertTrue(report["exit_state_machine_created"])
            self.assertTrue(report["exit_arbitration_created"])
            self.assertTrue(report["liquidation_score_created"])
            self.assertTrue(report["no_market_close_created"])
            self.assertFalse(report["real_order_submitted"])
            self.assertFalse(report["paper_execution_enabled"])

    def test_audit_passes(self):
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS", report)

    def test_default_runner_exists(self):
        self.assertTrue(callable(run_default_dynamic_exit_plan_contract_arbitration_review))


if __name__ == "__main__":
    unittest.main()
