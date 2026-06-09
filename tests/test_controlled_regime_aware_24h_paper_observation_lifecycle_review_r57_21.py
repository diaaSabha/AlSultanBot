from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from data import controlled_regime_aware_24h_paper_observation_lifecycle_review_r57_21 as mod
from tools.audit_r57_21_controlled_regime_aware_24h_paper_observation_lifecycle_review import run_audit


class R57_21ControlledRegimeAware24HLifecycleReviewTests(unittest.TestCase):
    def _seed_source(self, root: Path) -> None:
        source_dir = root / "memory" / "auto_edge_discovery_engine_r56" / "r57_20_controlled_regime_aware_paper_observation_runtime_monitor"
        source_dir.mkdir(parents=True, exist_ok=True)
        report = {
            "r57_20_passed": True,
            "selected_regime_v2": "EXTREME_BULL",
            "selected_confidence_tier": "LOW",
            "selected_short_budget_usd": 0.0,
            "selected_long_budget_usd": 500.0,
            "session_hwm_usd": 33.001005,
        }
        (source_dir / "r57_20_controlled_regime_aware_paper_observation_runtime_monitor_report.json").write_text(json.dumps(report), encoding="utf-8")
        rows = [
            ["R57_19_PAPER_01_BTCUSDT", "LOCAL_OPERATOR", "BTCUSDT", "LONG", "EXTREME_BULL", "LOW", "250.0", "OPEN_PAPER_OBSERVATION", "13.15717", "False", "False"],
            ["R57_19_PAPER_02_BNBUSDT", "LOCAL_OPERATOR", "BNBUSDT", "LONG", "EXTREME_BULL", "LOW", "125.0", "OPEN_PAPER_OBSERVATION", "6.715795", "False", "False"],
            ["R57_19_PAPER_03_SOLUSDT", "LOCAL_OPERATOR", "SOLUSDT", "LONG", "EXTREME_BULL", "LOW", "125.0", "OPEN_PAPER_OBSERVATION", "13.12804", "False", "False"],
        ]
        with (source_dir / "r57_20_open_position_state.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(["paper_position_id", "operator_id", "symbol", "direction", "regime_v2", "confidence_tier", "applied_budget_usd", "position_state", "paper_unrealized_pnl_usd", "paper_order_request_created", "real_order_request_created"])
            writer.writerows(rows)

    def test_audit_passes(self) -> None:
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS")
        self.assertEqual(report["fail_count"], 0)

    def test_lifecycle_review_outputs_public_paper_only(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._seed_source(root)
            out = root / "memory" / "auto_edge_discovery_engine_r56" / mod.OUTPUT_DIR_NAME
            with patch.object(mod, "MEMORY_ROOT", root / "memory" / "auto_edge_discovery_engine_r56"), \
                 patch.object(mod, "SOURCE_R57_20_DIR", root / "memory" / "auto_edge_discovery_engine_r56" / "r57_20_controlled_regime_aware_paper_observation_runtime_monitor"), \
                 patch.object(mod, "SOURCE_R57_20_REPORT", root / "memory" / "auto_edge_discovery_engine_r56" / "r57_20_controlled_regime_aware_paper_observation_runtime_monitor" / "r57_20_controlled_regime_aware_paper_observation_runtime_monitor_report.json"), \
                 patch.object(mod, "SOURCE_R57_20_OPEN_POSITIONS", root / "memory" / "auto_edge_discovery_engine_r56" / "r57_20_controlled_regime_aware_paper_observation_runtime_monitor" / "r57_20_open_position_state.csv"), \
                 patch.object(mod, "REPORT_FILE", out / "r57_21_controlled_regime_aware_24h_paper_observation_lifecycle_review_report.json"), \
                 patch.object(mod, "LIFECYCLE_LEDGER_CSV", out / "r57_21_lifecycle_monitor_ledger.csv"), \
                 patch.object(mod, "PNL_TIMESERIES_CSV", out / "r57_21_pnl_timeseries.csv"), \
                 patch.object(mod, "OPEN_POSITION_STATE_CSV", out / "r57_21_open_position_state.csv"), \
                 patch.object(mod, "INTERIM_REVIEW_JSON", out / "r57_21_interim_review.json"), \
                 patch.object(mod, "FINAL_REVIEW_JSON", out / "r57_21_final_review.json"), \
                 patch.object(mod, "DASHBOARD_STATUS_JSON", out / "r57_21_dashboard_status.json"), \
                 patch.object(mod, "SAFETY_BOUNDARY_REVIEW_CSV", out / "r57_21_safety_boundary_review.csv"):
                report = mod.run(output_dir=out, overwrite=True, operator_id="LOCAL_OPERATOR", cycles=24, hours=24)

            self.assertTrue(report["r57_21_passed"])
            self.assertEqual(report["runtime_lifecycle_cycle_count"], 24)
            self.assertEqual(report["open_paper_position_count"], 3)
            self.assertAlmostEqual(report["total_unrealized_pnl_usd"], 33.001005)
            self.assertFalse(report["paper_order_request_created"])
            self.assertFalse(report["real_order_request_created"])
            self.assertFalse(report["live_trading"])
            self.assertTrue((out / "r57_21_dashboard_status.json").exists())
            with (out / "r57_21_lifecycle_monitor_ledger.csv").open(encoding="utf-8") as handle:
                rows = list(csv.DictReader(handle))
            self.assertEqual(len(rows), 72)

    def test_missing_source_is_blocked(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            out = root / "memory" / "auto_edge_discovery_engine_r56" / mod.OUTPUT_DIR_NAME
            with patch.object(mod, "SOURCE_R57_20_REPORT", root / "missing.json"), \
                 patch.object(mod, "SOURCE_R57_20_OPEN_POSITIONS", root / "missing.csv"), \
                 patch.object(mod, "REPORT_FILE", out / "r57_21_controlled_regime_aware_24h_paper_observation_lifecycle_review_report.json"), \
                 patch.object(mod, "LIFECYCLE_LEDGER_CSV", out / "r57_21_lifecycle_monitor_ledger.csv"), \
                 patch.object(mod, "PNL_TIMESERIES_CSV", out / "r57_21_pnl_timeseries.csv"), \
                 patch.object(mod, "OPEN_POSITION_STATE_CSV", out / "r57_21_open_position_state.csv"), \
                 patch.object(mod, "INTERIM_REVIEW_JSON", out / "r57_21_interim_review.json"), \
                 patch.object(mod, "FINAL_REVIEW_JSON", out / "r57_21_final_review.json"), \
                 patch.object(mod, "DASHBOARD_STATUS_JSON", out / "r57_21_dashboard_status.json"), \
                 patch.object(mod, "SAFETY_BOUNDARY_REVIEW_CSV", out / "r57_21_safety_boundary_review.csv"):
                report = mod.run(output_dir=out, overwrite=True, operator_id="LOCAL_OPERATOR", cycles=3, hours=24)
            self.assertFalse(report["r57_21_passed"])
            self.assertIn("SOURCE_R57_20_REPORT_NOT_LOADED", report["blocker_summary"])


if __name__ == "__main__":
    unittest.main()
