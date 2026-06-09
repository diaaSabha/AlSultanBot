from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from data import controlled_regime_aware_paper_observation_runtime_monitor_r57_20 as mod


class R5720ControlledRegimeAwarePaperObservationRuntimeMonitorTests(unittest.TestCase):
    def _seed_r57_19(self, root: Path) -> Path:
        mem = root / "memory" / "auto_edge_discovery_engine_r56"
        src = mem / "r57_19_controlled_regime_aware_paper_observation_manual_start"
        src.mkdir(parents=True)
        report = {
            "r57_19_passed": True,
            "selected_regime_v2": "EXTREME_BULL",
            "selected_confidence_tier": "LOW",
            "selected_short_budget_usd": 0.0,
            "selected_long_budget_usd": 500.0,
        }
        (src / "r57_19_controlled_regime_aware_paper_observation_manual_start_report.json").write_text(json.dumps(report), encoding="utf-8")
        rows = [
            {"paper_position_id":"P1","operator_id":"LOCAL_OPERATOR","symbol":"BTCUSDT","direction":"LONG","regime_v2":"EXTREME_BULL","confidence_tier":"LOW","applied_budget_usd":"250","session_move_pct_at_start":"2.631434","diagnostic_preview_pnl_usd":"13.15717","position_state":"OPEN_PAPER_OBSERVATION","created_by_manual_start":"True","paper_order_request_created":"False","real_order_request_created":"False"},
            {"paper_position_id":"P2","operator_id":"LOCAL_OPERATOR","symbol":"BNBUSDT","direction":"LONG","regime_v2":"EXTREME_BULL","confidence_tier":"LOW","applied_budget_usd":"125","session_move_pct_at_start":"2.686318","diagnostic_preview_pnl_usd":"6.715795","position_state":"OPEN_PAPER_OBSERVATION","created_by_manual_start":"True","paper_order_request_created":"False","real_order_request_created":"False"},
            {"paper_position_id":"P3","operator_id":"LOCAL_OPERATOR","symbol":"SOLUSDT","direction":"LONG","regime_v2":"EXTREME_BULL","confidence_tier":"LOW","applied_budget_usd":"125","session_move_pct_at_start":"5.251216","diagnostic_preview_pnl_usd":"13.12804","position_state":"OPEN_PAPER_OBSERVATION","created_by_manual_start":"True","paper_order_request_created":"False","real_order_request_created":"False"},
        ]
        with (src / "r57_19_open_paper_observation_positions.csv").open("w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            w.writeheader(); w.writerows(rows)
        return mem

    def test_build_report_monitors_open_positions_no_orders(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self._seed_r57_19(root)
            out = root / "memory" / "auto_edge_discovery_engine_r56" / "r57_20_controlled_regime_aware_paper_observation_runtime_monitor"
            with patch.object(mod, "BASE_MEMORY", root / "memory" / "auto_edge_discovery_engine_r56"), \
                 patch.object(mod, "SOURCE_DIR", root / "memory" / "auto_edge_discovery_engine_r56" / "r57_19_controlled_regime_aware_paper_observation_manual_start"), \
                 patch.object(mod, "SOURCE_REPORT", root / "memory" / "auto_edge_discovery_engine_r56" / "r57_19_controlled_regime_aware_paper_observation_manual_start" / "r57_19_controlled_regime_aware_paper_observation_manual_start_report.json"), \
                 patch.object(mod, "SOURCE_POSITIONS", root / "memory" / "auto_edge_discovery_engine_r56" / "r57_19_controlled_regime_aware_paper_observation_manual_start" / "r57_19_open_paper_observation_positions.csv"), \
                 patch.object(mod, "OUTPUT_DIR", out), \
                 patch.object(mod, "REPORT_PATH", out / "r57_20_controlled_regime_aware_paper_observation_runtime_monitor_report.json"), \
                 patch.object(mod, "MONITOR_LEDGER_CSV", out / "r57_20_runtime_monitor_ledger.csv"), \
                 patch.object(mod, "POSITION_STATE_CSV", out / "r57_20_open_position_state.csv"), \
                 patch.object(mod, "PNL_SNAPSHOT_CSV", out / "r57_20_pnl_snapshot.csv"), \
                 patch.object(mod, "HWM_REVIEW_CSV", out / "r57_20_profit_locking_hwm_review.csv"), \
                 patch.object(mod, "CIRCUIT_BREAKER_REVIEW_CSV", out / "r57_20_regime_aware_circuit_breaker_review.csv"), \
                 patch.object(mod, "SAFETY_REVIEW_CSV", out / "r57_20_safety_boundary_review.csv"), \
                 patch.object(mod, "DASHBOARD_STATUS_JSON", out / "r57_20_dashboard_status.json"):
                rep = mod.build_report(output_dir=out, overwrite=True, cycles=3)
            self.assertTrue(rep["r57_20_passed"])
            self.assertEqual(rep["open_paper_position_count"], 3)
            self.assertGreater(rep["total_unrealized_pnl_usd"], 0)
            self.assertFalse(rep["paper_order_request_created"])
            self.assertFalse(rep["real_order_request_created"])
            self.assertFalse(rep["live_trading"])
            self.assertTrue((out / "r57_20_runtime_monitor_ledger.csv").exists())

    def test_missing_source_blocks(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            out = root / "memory" / "auto_edge_discovery_engine_r56" / "r57_20_controlled_regime_aware_paper_observation_runtime_monitor"
            with patch.object(mod, "SOURCE_REPORT", root / "missing.json"), \
                 patch.object(mod, "SOURCE_POSITIONS", root / "missing.csv"), \
                 patch.object(mod, "OUTPUT_DIR", out), \
                 patch.object(mod, "REPORT_PATH", out / "r57_20_controlled_regime_aware_paper_observation_runtime_monitor_report.json"), \
                 patch.object(mod, "MONITOR_LEDGER_CSV", out / "r57_20_runtime_monitor_ledger.csv"), \
                 patch.object(mod, "POSITION_STATE_CSV", out / "r57_20_open_position_state.csv"), \
                 patch.object(mod, "PNL_SNAPSHOT_CSV", out / "r57_20_pnl_snapshot.csv"), \
                 patch.object(mod, "HWM_REVIEW_CSV", out / "r57_20_profit_locking_hwm_review.csv"), \
                 patch.object(mod, "CIRCUIT_BREAKER_REVIEW_CSV", out / "r57_20_regime_aware_circuit_breaker_review.csv"), \
                 patch.object(mod, "SAFETY_REVIEW_CSV", out / "r57_20_safety_boundary_review.csv"), \
                 patch.object(mod, "DASHBOARD_STATUS_JSON", out / "r57_20_dashboard_status.json"):
                rep = mod.build_report(output_dir=out, overwrite=True, cycles=1)
            self.assertFalse(rep["r57_20_passed"])
            self.assertIn("SOURCE_R57_19_OR_OPEN_POSITIONS_MISSING", rep["blocker_summary"])

    def test_audit_passes(self):
        import tools.audit_r57_20_controlled_regime_aware_paper_observation_runtime_monitor as audit
        rep = audit.audit()
        self.assertEqual(rep["overall_status"], "PASS")


if __name__ == "__main__":
    unittest.main()
