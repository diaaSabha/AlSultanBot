from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from research.paperbroker_shadow_readiness_contract_freeze_mega import (
    run_default_paperbroker_shadow_readiness_contract_freeze_mega,
    run_paperbroker_shadow_readiness_contract_freeze_mega,
)
from tools.audit_step_r13_23_mega_paperbroker_shadow_readiness import run_audit


class PaperBrokerShadowReadinessContractFreezeMegaTests(unittest.TestCase):
    def _write_source(self, root: Path):
        lifecycle = root / "lifecycle"
        lifecycle.mkdir()
        report = {
            "virtual_lifecycle_shadow_readiness_mega_review_decision": "VIRTUAL_LIFECYCLE_SHADOW_READINESS_MEGA_REVIEW_READY_FOR_PAPERBROKER_SHADOW_READINESS_REVIEW",
            "candidate_count": 1500,
            "candidate_symbol_count": 6,
            "candidate_timeframe_count": 3,
            "candidate_state_count": 3,
            "lifecycle_group_count": 20,
            "positive_lifecycle_group_count": 12,
            "positive_outcome_share_percent": 80.0,
            "avg_virtual_r": 0.08,
            "exit_quality_pass_share_percent": 70.0,
            "stability_pass_share_percent": 75.0,
            "virtual_drawdown_proxy_percent": 5.0,
            "paper_execution_enabled": False,
            "paperbroker_shadow_execution_enabled": False,
            "paperbroker_record_created": False,
            "paper_order_request_created": False,
            "real_order_request_created": False,
            "real_order_submitted": False,
            "live_trading_enabled": False,
            "runtime_publish_allowed": False,
            "config_write_allowed": False,
            "risk_final_authority": True,
        }
        (lifecycle / "virtual_lifecycle_shadow_readiness_mega_review_report.json").write_text(json.dumps(report), encoding="utf-8")
        rows = []
        for i in range(1500):
            rows.append({
                "candidate_id": f"PB-{i}",
                "symbol": "BTCUSDT",
                "timeframe": "1h",
                "market_state": "BREAKOUT_EXPANSION",
                "virtual_r_multiple": "0.05",
            })
        for name in [
            "virtual_lifecycle_outcome_records.csv",
            "virtual_lifecycle_group_summary.csv",
            "virtual_lifecycle_distribution.csv",
            "virtual_lifecycle_shadow_readiness_gates.csv",
        ]:
            with (lifecycle / name).open("w", encoding="utf-8", newline="") as handle:
                writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
                writer.writeheader()
                writer.writerows(rows[:10] if "group" in name or "distribution" in name or "gates" in name else rows)
        return lifecycle

    def test_readiness_passes_and_freezes_contract(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            lifecycle = self._write_source(root)
            report = run_paperbroker_shadow_readiness_contract_freeze_mega(
                lifecycle_dir=lifecycle,
                output_dir=root / "out",
                overwrite=True,
                config={"minimum_candidate_count": 1000},
            )
            self.assertTrue(report["paperbroker_shadow_readiness_contract_freeze_mega_passed"], report)
            self.assertTrue(report["contract_frozen"])
            self.assertTrue(report["no_execution_dry_plan_created"])
            self.assertTrue(report["next_paperbroker_shadow_dry_run_no_orders_allowed"])
            self.assertFalse(report["next_paperbroker_shadow_execution_allowed"])
            self.assertFalse(report["paper_order_request_created"])

    def test_holds_when_source_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            lifecycle = root / "lifecycle"
            lifecycle.mkdir()
            report = run_paperbroker_shadow_readiness_contract_freeze_mega(
                lifecycle_dir=lifecycle,
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertFalse(report["paperbroker_shadow_readiness_contract_freeze_mega_passed"])
            self.assertIn("SOURCE_LIFECYCLE_REPORT_MISSING", report["blocker_summary"])

    def test_no_execution_flags_preserved(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            lifecycle = self._write_source(root)
            report = run_paperbroker_shadow_readiness_contract_freeze_mega(
                lifecycle_dir=lifecycle,
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertFalse(report["paperbroker_shadow_execution_enabled"])
            self.assertFalse(report["paperbroker_record_created"])
            self.assertFalse(report["paper_order_request_created"])
            self.assertFalse(report["real_order_request_created"])
            self.assertFalse(report["runtime_publish_allowed"])

    def test_audit_passes(self):
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS", report)

    def test_default_runner_exists(self):
        self.assertTrue(callable(run_default_paperbroker_shadow_readiness_contract_freeze_mega))


if __name__ == "__main__":
    unittest.main()
