from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from data import controlled_regime_aware_paper_observation_manual_start_r57_19 as mod
from tools.audit_r57_19_controlled_regime_aware_paper_observation_manual_start import run_audit


class R5719ControlledRegimeAwarePaperObservationManualStartTests(unittest.TestCase):
    def _write_json(self, path: Path, payload: dict) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload), encoding="utf-8")

    def _write_csv(self, path: Path, rows: list[dict], fieldnames: list[str]) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8", newline="") as fh:
            writer = csv.DictWriter(fh, fieldnames=fieldnames)
            writer.writeheader()
            for row in rows:
                writer.writerow(row)

    def _seed_r57_18(self, root: Path) -> Path:
        mem = root / "memory" / "auto_edge_discovery_engine_r56"
        src = mem / "r57_18_controlled_regime_aware_paper_observation_start_review"
        self._write_json(src / "r57_18_controlled_regime_aware_paper_observation_start_review_report.json", {
            "r57_18_passed": True,
            "observation_start_review_passed": True,
            "selected_regime_v2": "EXTREME_BULL",
            "selected_confidence_tier": "LOW",
            "selected_short_budget_usd": 0.0,
            "selected_long_budget_usd": 500.0,
            "max_positions": 5,
            "regime_evaluated_before_candidate_selection": True,
        })
        self._write_json(src / "r57_18_observation_start_contract.json", {
            "source_r57_17_passed": True,
            "paper_observation_runtime_started": False,
            "runner_start_allowed": False,
            "activation_allowed": False,
        })
        self._write_csv(src / "r57_18_accepted_position_preview.csv", [
            {"preview_position_id": "P1", "symbol": "BTCUSDT", "direction": "LONG", "regime_v2": "EXTREME_BULL", "confidence_tier": "LOW", "applied_budget_usd": "250.0", "session_move_pct": "2.631434", "preview_pnl_usd": "13.15717", "paper_order_request_created": "False", "real_order_request_created": "False"},
            {"preview_position_id": "P2", "symbol": "BNBUSDT", "direction": "LONG", "regime_v2": "EXTREME_BULL", "confidence_tier": "LOW", "applied_budget_usd": "125.0", "session_move_pct": "2.686318", "preview_pnl_usd": "6.715795", "paper_order_request_created": "False", "real_order_request_created": "False"},
            {"preview_position_id": "P3", "symbol": "SOLUSDT", "direction": "LONG", "regime_v2": "EXTREME_BULL", "confidence_tier": "LOW", "applied_budget_usd": "125.0", "session_move_pct": "5.251216", "preview_pnl_usd": "13.12804", "paper_order_request_created": "False", "real_order_request_created": "False"},
        ], ["preview_position_id", "symbol", "direction", "regime_v2", "confidence_tier", "applied_budget_usd", "session_move_pct", "preview_pnl_usd", "paper_order_request_created", "real_order_request_created"])
        safety_fields = ["check", "passed", "detail"]
        self._write_csv(src / "r57_18_safety_boundary_review.csv", [
            {"check": "SOURCE_R57_17_PASSED", "passed": "True", "detail": "ok"},
            {"check": "NO_ORDER_REQUESTS_CREATED", "passed": "True", "detail": "ok"},
        ], safety_fields)
        return mem

    def test_audit_passes(self) -> None:
        self.assertEqual(run_audit()["overall_status"], "PASS")

    def test_manual_start_creates_paper_positions_no_orders(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            mem = self._seed_r57_18(Path(tmp))
            rep = mod.build_report(memory_root=mem, operator_id="LOCAL_OPERATOR", max_positions=5)
            self.assertTrue(rep["r57_19_passed"])
            self.assertTrue(rep["paper_observation_runtime_started"])
            self.assertEqual(rep["paper_position_opened_count"], 3)
            self.assertEqual(rep["selected_regime_v2"], "EXTREME_BULL")
            self.assertEqual(rep["selected_short_budget_usd"], 0.0)
            self.assertFalse(rep["paper_order_request_created"])
            self.assertFalse(rep["real_order_request_created"])
            self.assertFalse(rep["live_trading"])

            out = mem / "r57_19_controlled_regime_aware_paper_observation_manual_start"
            self.assertTrue((out / "r57_19_open_paper_observation_positions.csv").exists())
            rows = list(csv.DictReader((out / "r57_19_open_paper_observation_positions.csv").open(encoding="utf-8")))
            self.assertEqual(len(rows), 3)
            self.assertTrue(all(row["direction"] == "LONG" for row in rows))

    def test_held_when_source_missing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            mem = Path(tmp) / "memory" / "auto_edge_discovery_engine_r56"
            rep = mod.build_report(memory_root=mem, operator_id="LOCAL_OPERATOR")
            self.assertFalse(rep["r57_19_passed"])
            self.assertIn("SOURCE_R57_18_REPORT_LOADED", rep["blocker_summary"])


if __name__ == "__main__":
    unittest.main()
