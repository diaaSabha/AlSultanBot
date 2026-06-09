from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from research.paperbroker_shadow_dry_run_readback_reconciliation_mega import (
    run_default_paperbroker_shadow_dry_run_readback_reconciliation_mega,
    run_paperbroker_shadow_dry_run_readback_reconciliation_mega,
)
from tools.audit_step_r13_24_mega_paperbroker_shadow_dry_run import run_audit


class PaperBrokerShadowDryRunReadbackReconciliationMegaTests(unittest.TestCase):
    def _write_sources(self, root: Path):
        readiness = root / "readiness"
        lifecycle = root / "lifecycle"
        readiness.mkdir()
        lifecycle.mkdir()

        readiness_report = {
            "paperbroker_shadow_readiness_contract_freeze_mega_decision": "PAPERBROKER_SHADOW_READINESS_CONTRACT_FREEZE_MEGA_READY_FOR_PAPERBROKER_SHADOW_DRY_RUN_NO_ORDERS",
            "paper_execution_enabled": False,
            "paperbroker_shadow_execution_enabled": False,
            "runtime_publish_allowed": False,
            "config_write_allowed": False,
        }
        (readiness / "paperbroker_shadow_readiness_contract_freeze_mega_report.json").write_text(json.dumps(readiness_report), encoding="utf-8")

        rows = []
        symbols = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "AVAXUSDT", "XRPUSDT"]
        timeframes = ["15m", "1h", "4h"]
        states = ["RANGE_MEAN_REVERSION", "BREAKOUT_EXPANSION", "TRENDING_UP_ROTATION"]
        families = ["THRESHOLD_CONFIRMATION_CORE", "BREAKOUT_EXPANSION_REVIEW", "RANGE_MEAN_REVERSION_REVIEW"]
        for i in range(1200):
            rows.append({
                "candidate_id": f"SRC-{i}",
                "symbol": symbols[i % len(symbols)],
                "timeframe": timeframes[i % len(timeframes)],
                "market_state": states[i % len(states)],
                "attribution_rule_family": families[i % len(families)],
                "virtual_r_multiple": "0.08",
                "virtual_entry_quality": "0.05",
                "virtual_hold_quality": "0.04",
                "virtual_exit_quality": "0.03",
                "exit_quality_passed": "True",
                "stability_passed": "True",
            })
        with (lifecycle / "virtual_lifecycle_outcome_records.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)
        return readiness, lifecycle

    def test_shadow_dry_run_passes_with_readback(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            readiness, lifecycle = self._write_sources(root)
            report = run_paperbroker_shadow_dry_run_readback_reconciliation_mega(
                readiness_dir=readiness,
                lifecycle_dir=lifecycle,
                output_dir=root / "out",
                overwrite=True,
                config={"maximum_shadow_dry_records": 500, "minimum_shadow_dry_records": 100},
            )
            self.assertTrue(report["paperbroker_shadow_dry_run_readback_reconciliation_mega_passed"], report)
            self.assertEqual(report["shadow_dry_selection_mode"], "BALANCED_SYMBOL_TIMEFRAME_STATE_ROUND_ROBIN")
            self.assertEqual(report["readback_match_percent"], 100.0)
            self.assertEqual(report["reconciliation_diff_count"], 0)
            self.assertTrue(report["paperbroker_shadow_dry_records_created"])
            self.assertFalse(report["paper_order_request_created"])
            self.assertFalse(report["next_paperbroker_shadow_execution_allowed"])

    def test_holds_when_sources_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            readiness = root / "readiness"
            lifecycle = root / "lifecycle"
            readiness.mkdir()
            lifecycle.mkdir()
            report = run_paperbroker_shadow_dry_run_readback_reconciliation_mega(
                readiness_dir=readiness,
                lifecycle_dir=lifecycle,
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertFalse(report["paperbroker_shadow_dry_run_readback_reconciliation_mega_passed"])
            self.assertIn("SOURCE_READINESS_REPORT_MISSING", report["blocker_summary"])

    def test_no_order_flags_preserved(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            readiness, lifecycle = self._write_sources(root)
            report = run_paperbroker_shadow_dry_run_readback_reconciliation_mega(
                readiness_dir=readiness,
                lifecycle_dir=lifecycle,
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertFalse(report["paper_order_request_created"])
            self.assertFalse(report["paper_order_fill_created"])
            self.assertFalse(report["real_order_request_created"])
            self.assertFalse(report["runtime_publish_allowed"])

    def test_audit_passes(self):
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS", report)

    def test_default_runner_exists(self):
        self.assertTrue(callable(run_default_paperbroker_shadow_dry_run_readback_reconciliation_mega))


if __name__ == "__main__":
    unittest.main()
