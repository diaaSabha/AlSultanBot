from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from research.limited_paper_observation_review_stability_metrics_mega_pack import (
    run_default_limited_paper_observation_review_stability_metrics_mega_pack,
    run_limited_paper_observation_review_stability_metrics_mega_pack,
)
from tools.audit_step_r14_6_limited_paper_observation import run_audit


class LimitedPaperObservationReviewStabilityMetricsMegaPackTests(unittest.TestCase):
    def _write_source(self, root: Path):
        pilot = root / "pilot"
        pilot.mkdir()
        (pilot / "limited_controlled_paper_mode_start_package_first_pilot_cycle_report.json").write_text(json.dumps({
            "limited_paper_mode_start_decision": "LIMITED_CONTROLLED_PAPER_MODE_FIRST_PILOT_CYCLE_COMPLETED_READY_FOR_OBSERVATION_REVIEW",
            "first_pilot_cycle_marker": "FIRST_LIMITED_CONTROLLED_PAPER_CYCLE_COMPLETED",
            "local_paper_runtime_only": True,
        }), encoding="utf-8")

        positions = []
        orders = []
        fills = []
        pnl = [0.417, 0.347, -0.183]
        for i in range(3):
            pos_id = f"POS-{i}"
            order_id = f"ORDER-{i}"
            fill_id = f"FILL-{i}"
            positions.append({"position_id": pos_id, "dry_notional_usd": "100.0"})
            orders.append({"position_id": pos_id, "paper_close_order_id": order_id, "external_broker_used": "False", "real_order_created": "False"})
            fills.append({
                "position_id": pos_id,
                "paper_close_order_id": order_id,
                "paper_close_fill_id": fill_id,
                "gross_pnl_usd": str(pnl[i] + 0.003),
                "fee_slippage_usd": "0.003",
                "net_pnl_usd": str(pnl[i]),
                "external_broker_used": "False",
                "real_order_created": "False",
            })
        events = [{"event_id": f"EVENT-{i}", "event_passed": "True"} for i in range(10)]
        metrics = [{"metric_id": f"METRIC-{i}", "metric_passed": "True"} for i in range(9)]

        for filename, rows in [
            ("limited_paper_pilot_position_records.csv", positions),
            ("limited_paper_pilot_close_order_records.csv", orders),
            ("limited_paper_pilot_close_fill_records.csv", fills),
            ("limited_paper_first_pilot_cycle_events.csv", events),
            ("limited_paper_first_pilot_observation_metrics.csv", metrics),
        ]:
            with (pilot / filename).open("w", encoding="utf-8", newline="") as handle:
                writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
                writer.writeheader()
                writer.writerows(rows)
        return pilot

    def test_observation_passes_with_first_pilot_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pilot = self._write_source(root)
            report = run_limited_paper_observation_review_stability_metrics_mega_pack(
                pilot_dir=pilot,
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertTrue(report["limited_paper_observation_review_passed"], report)
            self.assertEqual(report["target_candidate_id"], "COMBINED_BALANCED_BREATHING_ROOM")
            self.assertEqual(report["source_pilot_position_count"], 3)
            self.assertEqual(report["source_close_order_count"], 3)
            self.assertEqual(report["source_close_fill_count"], 3)
            self.assertEqual(report["ledger_integrity_pass_percent"], 100.0)
            self.assertEqual(report["pnl_reconciliation_pass_percent"], 100.0)
            self.assertEqual(report["position_close_fill_consistency_pass_percent"], 100.0)
            self.assertEqual(report["failed_close_diagnostic_pass_percent"], 100.0)
            self.assertEqual(report["governance_audit_pass_percent"], 100.0)
            self.assertEqual(report["observation_stability_marker"], "LIMITED_PAPER_OBSERVATION_STABLE_READY_FOR_EXTENDED_REVIEW")
            self.assertTrue(report["next_extended_limited_paper_observation_review_allowed"])
            self.assertFalse(report["next_expand_paper_position_count_allowed"])

    def test_holds_when_source_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            report = run_limited_paper_observation_review_stability_metrics_mega_pack(
                pilot_dir=root / "missing",
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertFalse(report["limited_paper_observation_review_passed"])
            self.assertIn("SOURCE_R14_5_FIRST_PILOT_REPORT_MISSING", report["blocker_summary"])

    def test_observation_review_no_expansion_no_real_orders(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pilot = self._write_source(root)
            report = run_limited_paper_observation_review_stability_metrics_mega_pack(
                pilot_dir=pilot,
                output_dir=root / "out",
                overwrite=True,
            )
            self.assertTrue(report["paper_observation_review_only"])
            self.assertTrue(report["no_expansion"])
            self.assertFalse(report["new_paper_positions_created_now"])
            self.assertFalse(report["new_paper_close_orders_created_now"])
            self.assertFalse(report["paper_position_count_expanded"])
            self.assertFalse(report["paper_close_external_submit_allowed"])
            self.assertFalse(report["real_order_request_created"])
            self.assertFalse(report["real_order_submitted"])
            self.assertFalse(report["live_trading_enabled"])
            self.assertFalse(report["private_endpoint_used"])
            self.assertFalse(report["signed_request_used"])
            self.assertFalse(report["order_endpoint_used"])
            self.assertFalse(report["network_used"])

    def test_audit_passes(self):
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS", report)

    def test_default_runner_exists(self):
        self.assertTrue(callable(run_default_limited_paper_observation_review_stability_metrics_mega_pack))


if __name__ == "__main__":
    unittest.main()
