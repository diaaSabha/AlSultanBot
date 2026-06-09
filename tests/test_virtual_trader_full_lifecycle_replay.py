from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from research.virtual_trader_full_lifecycle_replay import (
    DECISION_READY,
    LIFECYCLE_READY,
    build_lifecycle_record,
    run_default_virtual_trader_full_lifecycle_replay,
    run_virtual_trader_full_lifecycle_replay,
)
from tools.audit_step_r13_virtual_trader_full_lifecycle_replay import run_audit


class VirtualTraderFullLifecycleReplayTests(unittest.TestCase):
    def test_build_lifecycle_record_integrates_entry_risk_portfolio_exit(self):
        row = {
            "decision_id": "A",
            "symbol": "BTCUSDT",
            "timeframe": "1h",
            "market_state": "BREAKOUT_EXPANSION",
            "rule_family": "RSO_A",
            "stack_score": "0.82",
            "opportunity_score": "85",
            "win_probability": "0.62",
            "reward_risk": "2.0",
            "sigma_current": "0.02",
            "correlation_score": "0.10",
            "portfolio_guard_decision": "RISK_APPROVED",
            "portfolio_guard_reason": "PORTFOLIO_GUARD_APPROVED",
            "current_unrealized_r": "1.20",
            "elapsed_candle_count": "6",
            "baseline_sigma": "0.02",
            "current_sigma": "0.02",
            "liquidity_wall_proxy": "0.8",
            "conviction_score_proxy": "0.80",
            "orderflow_imbalance_proxy": "0.80",
        }
        record = build_lifecycle_record(row, {"entry_candidate_score_threshold": 0.70})
        self.assertTrue(record.entry_candidate_review)
        self.assertGreater(record.final_risk_amount, 0.0)
        self.assertEqual(record.portfolio_guard_decision, "RISK_APPROVED")
        self.assertTrue(record.exit_contract_status)
        self.assertTrue(record.arbitration_verdict)
        self.assertEqual(record.lifecycle_replay_decision, LIFECYCLE_READY)
        self.assertFalse(record.order_created)
        self.assertFalse(record.market_close_order_created)
        self.assertFalse(record.real_order_submitted)

    def _write_sources(self, root: Path) -> dict[str, Path]:
        decision = root / "decision"
        risk = root / "risk"
        portfolio = root / "portfolio"
        exit_contract = root / "exit"
        exit_stress = root / "exit_stress"
        for path in [decision, risk, portfolio, exit_contract, exit_stress]:
            path.mkdir()

        (decision / "smart_growth_orchestrator_virtual_trader_report.json").write_text(
            json.dumps({"smart_growth_orchestrator_status": "SMART_GROWTH_ORCHESTRATOR_VIRTUAL_TRADER_REVIEW_COMPLETED"}),
            encoding="utf-8",
        )
        (risk / "institutional_risk_formula_compliance_report.json").write_text(
            json.dumps({"institutional_risk_formula_decision": "INSTITUTIONAL_RISK_FORMULA_COMPLIANCE_READY_FOR_EXIT_CONTRACT_REVIEW", "formula_compliance_passed": True}),
            encoding="utf-8",
        )
        (portfolio / "portfolio_exposure_correlation_guard_report.json").write_text(
            json.dumps({"portfolio_guard_decision": "PORTFOLIO_EXPOSURE_CORRELATION_GUARD_READY_FOR_EXIT_CONTRACT_REVIEW", "portfolio_exposure_guard_passed": True}),
            encoding="utf-8",
        )
        (exit_contract / "dynamic_exit_plan_contract_arbitration_report.json").write_text(
            json.dumps({"dynamic_exit_contract_decision": "DYNAMIC_EXIT_CONTRACT_READY_FOR_EXIT_STRESS_TEST", "exit_contract_created": True}),
            encoding="utf-8",
        )
        (exit_stress / "exit_contract_stress_test_report.json").write_text(
            json.dumps({"exit_contract_stress_decision": "EXIT_CONTRACT_STRESS_TEST_READY_FOR_FULL_LIFECYCLE_REPLAY", "arbitration_consistency_passed": True}),
            encoding="utf-8",
        )

        rows = [
            {
                "decision_id": "A",
                "symbol": "BTCUSDT",
                "timeframe": "1h",
                "market_state": "BREAKOUT_EXPANSION",
                "rule_family": "RSO_A",
                "stack_score": "0.82",
                "opportunity_score": "85",
                "win_probability": "0.62",
                "reward_risk": "2.0",
                "sigma_current": "0.02",
                "correlation_score": "0.10",
                "portfolio_guard_decision": "RISK_APPROVED",
                "portfolio_guard_reason": "PORTFOLIO_GUARD_APPROVED",
                "current_unrealized_r": "1.20",
                "elapsed_candle_count": "6",
                "baseline_sigma": "0.02",
                "current_sigma": "0.02",
                "liquidity_wall_proxy": "0.8",
                "conviction_score_proxy": "0.80",
                "orderflow_imbalance_proxy": "0.80",
            },
            {
                "decision_id": "B",
                "symbol": "ETHUSDT",
                "timeframe": "4h",
                "market_state": "RANGE_ROTATION",
                "rule_family": "RSO_B",
                "stack_score": "0.74",
                "opportunity_score": "75",
                "win_probability": "0.58",
                "reward_risk": "1.8",
                "sigma_current": "0.03",
                "correlation_score": "0.20",
                "portfolio_guard_decision": "RISK_APPROVED",
                "portfolio_guard_reason": "PORTFOLIO_GUARD_APPROVED",
                "current_unrealized_r": "0.70",
                "elapsed_candle_count": "7",
                "baseline_sigma": "0.02",
                "current_sigma": "0.02",
                "liquidity_wall_proxy": "0.8",
                "conviction_score_proxy": "0.60",
                "orderflow_imbalance_proxy": "0.60",
            },
        ]
        with (decision / "smart_growth_orchestrator_virtual_trader_decisions.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)

        return {
            "decision": decision,
            "risk": risk,
            "portfolio": portfolio,
            "exit": exit_contract,
            "exit_stress": exit_stress,
        }

    def test_full_lifecycle_replay_ready_and_no_execution(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            paths = self._write_sources(root)
            report = run_virtual_trader_full_lifecycle_replay(
                decision_stack_dir=paths["decision"],
                risk_formula_dir=paths["risk"],
                portfolio_guard_dir=paths["portfolio"],
                exit_contract_dir=paths["exit"],
                exit_stress_dir=paths["exit_stress"],
                output_dir=root / "out",
                overwrite=True,
                config={"minimum_ready_share_percent": 1.0},
            )
            self.assertEqual(report["virtual_trader_lifecycle_decision"], DECISION_READY)
            self.assertTrue(report["entry_integration_created"])
            self.assertTrue(report["risk_formula_integration_created"])
            self.assertTrue(report["portfolio_guard_integration_created"])
            self.assertTrue(report["exit_contract_integration_created"])
            self.assertTrue(report["exit_arbitration_integration_created"])
            self.assertTrue(report["full_lifecycle_replay_created"])
            self.assertTrue(report["no_execution_preserved"])
            self.assertGreater(report["ready_lifecycle_count"], 0)
            self.assertFalse(report["paper_execution_enabled"])
            self.assertFalse(report["real_order_submitted"])

    def test_blocks_when_ready_share_too_low(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            paths = self._write_sources(root)
            report = run_virtual_trader_full_lifecycle_replay(
                decision_stack_dir=paths["decision"],
                risk_formula_dir=paths["risk"],
                portfolio_guard_dir=paths["portfolio"],
                exit_contract_dir=paths["exit"],
                exit_stress_dir=paths["exit_stress"],
                output_dir=root / "out",
                overwrite=True,
                config={"minimum_ready_share_percent": 99.0, "entry_candidate_score_threshold": 0.95},
            )
            self.assertIn("READY_LIFECYCLE_SHARE_TOO_LOW", report["blocker_summary"])

    def test_audit_passes(self):
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS", report)

    def test_default_runner_exists(self):
        self.assertTrue(callable(run_default_virtual_trader_full_lifecycle_replay))


if __name__ == "__main__":
    unittest.main()
