from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from research.lifecycle_quality_cemetery_calibration_review import (
    DEATH_ENTRY_SCORE,
    DEATH_MICRO_RISK,
    READY_DECISION,
    create_cemetery_record,
    create_ready_quality_record,
    run_default_lifecycle_quality_cemetery_calibration_review,
    run_lifecycle_quality_cemetery_calibration_review,
)
from tools.audit_step_r13_1_lifecycle_quality_cemetery_calibration import run_audit


class LifecycleQualityCemeteryCalibrationReviewTests(unittest.TestCase):
    def test_ready_quality_calculates_mfe_mae(self):
        row = {
            "lifecycle_id": "L1",
            "source_decision_id": "D1",
            "symbol": "BTCUSDT",
            "timeframe": "1h",
            "market_state": "BREAKOUT_EXPANSION",
            "mfe_r": "1.60",
            "mae_r": "0.40",
        }
        record = create_ready_quality_record(row, {
            "quality_min_mfe_r": 1.0,
            "quality_max_mae_r": 0.75,
            "quality_min_mfe_mae_ratio": 1.25,
        })
        self.assertEqual(record.mfe_r, 1.6)
        self.assertEqual(record.mae_r, 0.4)
        self.assertTrue(record.hit_tp1)
        self.assertTrue(record.ready_quality_passed)

    def test_cemetery_record_assigns_entry_death(self):
        row = {
            "lifecycle_id": "L2",
            "source_decision_id": "D2",
            "lifecycle_replay_decision": "LIFECYCLE_WATCH_ONLY_REVIEW",
            "entry_stack_score": "0.60",
            "kelly_raw": "0.10",
            "final_risk_amount": "5",
            "final_activation_band": "MICRO_REVIEW",
        }
        record = create_cemetery_record(row, {
            "entry_threshold_current": 0.70,
            "micro_risk_min_amount": 1e-9,
        })
        self.assertEqual(record.death_reason_primary, DEATH_ENTRY_SCORE)

    def _write_source(self, root: Path, strong_starvation: bool = False) -> Path:
        source = root / "source"
        source.mkdir()
        (source / "virtual_trader_full_lifecycle_replay_report.json").write_text(
            json.dumps({
                "virtual_trader_lifecycle_decision": "VIRTUAL_TRADER_FULL_LIFECYCLE_REPLAY_READY_FOR_PAPERBROKER_SHADOW_REVIEW",
                "full_lifecycle_replay_created": True,
            }),
            encoding="utf-8",
        )
        rows = [
            {
                "lifecycle_id": "L1",
                "source_decision_id": "D1",
                "symbol": "BTCUSDT",
                "timeframe": "1h",
                "market_state": "BREAKOUT_EXPANSION",
                "lifecycle_replay_decision": READY_DECISION,
                "entry_stack_score": "0.82",
                "kelly_raw": "0.12",
                "final_risk_amount": "8",
                "final_activation_band": "MICRO_REVIEW",
                "portfolio_guard_decision": "RISK_APPROVED",
                "correlation_score": "0.10",
                "correlation_action": "ALLOW",
                "exit_contract_status": "MATURED",
                "arbitration_verdict": "NO_EXIT_REQUIRED",
                "mfe_r": "1.60",
                "mae_r": "0.40",
            },
            {
                "lifecycle_id": "L2",
                "source_decision_id": "D2",
                "symbol": "ETHUSDT",
                "timeframe": "1h",
                "market_state": "RANGE_ROTATION",
                "lifecycle_replay_decision": "LIFECYCLE_WATCH_ONLY_REVIEW",
                "entry_stack_score": "0.60",
                "kelly_raw": "0.12",
                "final_risk_amount": "8",
                "final_activation_band": "MICRO_REVIEW",
                "portfolio_guard_decision": "RISK_APPROVED",
                "correlation_score": "0.10",
                "correlation_action": "ALLOW",
                "exit_contract_status": "VALID",
                "arbitration_verdict": "NO_EXIT_REQUIRED",
            },
            {
                "lifecycle_id": "L3",
                "source_decision_id": "D3",
                "symbol": "SOLUSDT",
                "timeframe": "1h",
                "market_state": "BREAKOUT_EXPANSION" if strong_starvation else "RANGE_ROTATION",
                "lifecycle_replay_decision": "LIFECYCLE_WATCH_ONLY_REVIEW",
                "entry_stack_score": "0.75",
                "kelly_raw": "0.10",
                "final_risk_amount": "0",
                "final_activation_band": "MICRO_REVIEW",
                "portfolio_guard_decision": "RISK_APPROVED",
                "correlation_score": "0.10",
                "correlation_action": "ALLOW",
                "exit_contract_status": "VALID",
                "arbitration_verdict": "NO_EXIT_REQUIRED",
            },
        ]
        if strong_starvation:
            for i in range(4, 14):
                rows.append({
                    "lifecycle_id": f"L{i}",
                    "source_decision_id": f"D{i}",
                    "symbol": "BTCUSDT",
                    "timeframe": "1h",
                    "market_state": "TREND_CONTINUATION",
                    "lifecycle_replay_decision": "LIFECYCLE_WATCH_ONLY_REVIEW",
                    "entry_stack_score": "0.66",
                    "kelly_raw": "0.12",
                    "final_risk_amount": "4",
                    "final_activation_band": "MICRO_REVIEW",
                    "portfolio_guard_decision": "RISK_APPROVED",
                    "correlation_score": "0.10",
                    "correlation_action": "ALLOW",
                    "exit_contract_status": "VALID",
                    "arbitration_verdict": "NO_EXIT_REQUIRED",
                })
        with (source / "virtual_trader_full_lifecycle_replay_records.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)
        return source

    def test_review_creates_cemetery_and_quality_outputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = self._write_source(root)
            report = run_lifecycle_quality_cemetery_calibration_review(
                source_dir=source,
                output_dir=root / "out",
                overwrite=True,
                config={
                    "ready_share_low_warning_percent": 0.0,
                    "ready_share_target_min_percent": 1.0,
                    "ready_share_target_max_percent": 80.0,
                    "strong_market_starvation_threshold_percent": 100.0,
                },
            )
            self.assertTrue(report["lifecycle_quality_review_created"])
            self.assertTrue(report["ready_trade_mfe_mae_review_created"])
            self.assertTrue(report["cemetery_log_created"])
            self.assertTrue(report["dropoff_attribution_created"])
            self.assertEqual(report["ready_lifecycle_count"], 1)
            self.assertGreaterEqual(report["entry_threshold_death_count"], 1)
            self.assertGreaterEqual(report["micro_risk_death_count"], 1)
            self.assertTrue(report["ready_quality_passed"])
            self.assertTrue(report["no_execution_preserved"])

    def test_starvation_blocks_when_strong_market_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = self._write_source(root, strong_starvation=True)
            report = run_lifecycle_quality_cemetery_calibration_review(
                source_dir=source,
                output_dir=root / "out",
                overwrite=True,
                config={
                    "ready_share_low_warning_percent": 0.0,
                    "ready_share_target_min_percent": 1.0,
                    "ready_share_target_max_percent": 80.0,
                    "strong_market_starvation_threshold_percent": 50.0,
                },
            )
            self.assertTrue(report["strong_market_starvation_detected"])
            self.assertIn("CAPITAL_STARVATION_IN_STRONG_MARKET_DETECTED", report["blocker_summary"])

    def test_audit_passes(self):
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS", report)

    def test_default_runner_exists(self):
        self.assertTrue(callable(run_default_lifecycle_quality_cemetery_calibration_review))


if __name__ == "__main__":
    unittest.main()
