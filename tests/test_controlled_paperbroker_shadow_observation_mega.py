from __future__ import annotations
import csv, json, tempfile, unittest
from pathlib import Path
from research.controlled_paperbroker_shadow_observation_mega import run_controlled_paperbroker_shadow_observation_mega, run_default_controlled_paperbroker_shadow_observation_mega
from tools.audit_step_r13_25_mega_controlled_shadow_observation import run_audit

class ControlledPaperBrokerShadowObservationMegaTests(unittest.TestCase):
    def _write_source(self, root: Path):
        dry=root/"dry"; dry.mkdir()
        (dry/"paperbroker_shadow_dry_run_readback_reconciliation_mega_report.json").write_text(json.dumps({
            "paperbroker_shadow_dry_run_readback_reconciliation_mega_decision": "PAPERBROKER_SHADOW_DRY_RUN_READBACK_RECONCILIATION_MEGA_READY_FOR_CONTROLLED_PAPERBROKER_SHADOW_OBSERVATION_NO_ORDERS",
            "paper_execution_enabled": False, "paperbroker_shadow_execution_enabled": False,
            "runtime_publish_allowed": False, "config_write_allowed": False,
        }), encoding="utf-8")
        symbols=["BTCUSDT","ETHUSDT","SOLUSDT","BNBUSDT","AVAXUSDT","XRPUSDT"]
        tfs=["15m","1h","4h"]; states=["RANGE_MEAN_REVERSION","BREAKOUT_EXPANSION","TRENDING_UP_ROTATION"]
        rows=[]
        for i in range(600):
            rows.append({
                "shadow_dry_run_id": f"DRY-{i}", "source_candidate_id": f"SRC-{i}",
                "symbol": symbols[i % len(symbols)], "timeframe": tfs[i % len(tfs)],
                "market_state": states[i % len(states)], "rule_family": "THRESHOLD_CONFIRMATION_CORE",
                "shadow_action": "WATCH_ONLY", "shadow_decision": "SHADOW_DRY_ACCEPTED_FOR_OBSERVATION",
                "virtual_r_multiple": "0.08", "virtual_entry_quality": "0.05", "virtual_hold_quality": "0.04", "virtual_exit_quality": "0.03",
                "exit_quality_passed": "True", "stability_passed": "True",
                "paper_order_request_created": "False", "paper_order_fill_created": "False", "real_order_request_created": "False",
            })
        with (dry/"paperbroker_shadow_dry_run_records.csv").open("w", encoding="utf-8", newline="") as h:
            w=csv.DictWriter(h, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
        return dry
    def test_observation_passes_with_shadow_records(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); dry=self._write_source(root)
            report=run_controlled_paperbroker_shadow_observation_mega(dry_run_dir=dry, output_dir=root/"out", overwrite=True)
            self.assertTrue(report["controlled_paperbroker_shadow_observation_mega_passed"], report)
            self.assertTrue(report["shadow_observation_only"])
            self.assertTrue(report["shadow_records_only"])
            self.assertEqual(report["observation_readback_match_percent"], 100.0)
            self.assertEqual(report["observation_reconciliation_diff_count"], 0)
            self.assertEqual(report["order_violation_count"], 0)
            self.assertFalse(report["next_paperbroker_controlled_paper_order_execution_allowed"])
    def test_holds_when_source_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); dry=root/"dry"; dry.mkdir()
            report=run_controlled_paperbroker_shadow_observation_mega(dry_run_dir=dry, output_dir=root/"out", overwrite=True)
            self.assertFalse(report["controlled_paperbroker_shadow_observation_mega_passed"])
            self.assertIn("SOURCE_DRY_RUN_REPORT_MISSING", report["blocker_summary"])
    def test_no_order_flags_preserved(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); dry=self._write_source(root)
            report=run_controlled_paperbroker_shadow_observation_mega(dry_run_dir=dry, output_dir=root/"out", overwrite=True)
            self.assertFalse(report["paperbroker_controlled_paper_order_enabled"])
            self.assertFalse(report["paper_order_request_created"])
            self.assertFalse(report["paper_order_fill_created"])
            self.assertFalse(report["real_order_request_created"])
            self.assertFalse(report["runtime_publish_allowed"])
    def test_audit_passes(self):
        self.assertEqual(run_audit()["overall_status"], "PASS")
    def test_default_runner_exists(self):
        self.assertTrue(callable(run_default_controlled_paperbroker_shadow_observation_mega))
if __name__ == "__main__":
    unittest.main()
