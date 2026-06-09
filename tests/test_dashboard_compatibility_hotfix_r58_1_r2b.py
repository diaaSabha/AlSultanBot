from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from data.dashboard_compatibility_mirror_r58_1_r2b import (
    DashboardHotfixConfig,
    SOURCE_FILES,
    run_dashboard_hotfix,
)


def write_csv(path: Path, rows: list[dict[str, object]], fieldnames: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


class DashboardCompatibilityHotfixTests(unittest.TestCase):
    def make_source(self, root: Path) -> Path:
        src = root / "source"
        src.mkdir(parents=True, exist_ok=True)
        report = {
            "r58_1_r2_passed": True,
            "approval_ready": False,
            "accounting_invariant_passed": True,
            "total_public_price_pnl_usd": 1.25,
            "return_on_allocated_percent": 0.25,
        }
        contract = {"paper_only": True, "public_data_only": True}
        (src / SOURCE_FILES["runner_report"]).write_text(json.dumps(report), encoding="utf-8")
        (src / SOURCE_FILES["runtime_contract"]).write_text(json.dumps(contract), encoding="utf-8")
        fields = [
            "paper_position_id", "symbol", "direction", "entry_cycle", "exit_cycle", "entry_price", "exit_price",
            "applied_budget_usd", "closed_paper_pnl_usd", "close_reason", "paper_order_request_created", "real_order_request_created",
        ]
        write_csv(src / SOURCE_FILES["open_positions"], [], fields)
        write_csv(src / SOURCE_FILES["closed_positions"], [
            {
                "paper_position_id": "P1", "symbol": "BTCUSDT", "direction": "LONG", "entry_cycle": 1,
                "exit_cycle": 2, "entry_price": 100, "exit_price": 101, "applied_budget_usd": 500,
                "closed_paper_pnl_usd": 5, "close_reason": "END", "paper_order_request_created": False,
                "real_order_request_created": False,
            }
        ], fields)
        pnl_fields = [
            "cycle_id", "timestamp_utc", "open_position_count", "closed_position_count", "valid_pnl_position_count",
            "total_allocated_budget_usd", "open_paper_pnl_usd", "closed_paper_pnl_usd", "total_public_price_pnl_usd",
            "return_on_allocated_percent", "session_hwm_usd", "drawdown_from_hwm_usd", "circuit_breaker_triggered",
            "paper_order_request_created", "real_order_request_created",
        ]
        write_csv(src / SOURCE_FILES["pnl_timeseries"], [
            {
                "cycle_id": 1, "timestamp_utc": "now", "open_position_count": 0, "closed_position_count": 1,
                "valid_pnl_position_count": 1, "total_allocated_budget_usd": 500, "open_paper_pnl_usd": 0,
                "closed_paper_pnl_usd": 5, "total_public_price_pnl_usd": 5, "return_on_allocated_percent": 1,
                "session_hwm_usd": 5, "drawdown_from_hwm_usd": 0, "circuit_breaker_triggered": False,
                "paper_order_request_created": False, "real_order_request_created": False,
            }
        ], pnl_fields)
        write_csv(src / SOURCE_FILES["public_fetch_manifest"], [{"cycle_id": 1, "symbol": "BTCUSDT", "route": "/api/v3/ticker/price", "status": "OK", "price": 100, "error": ""}], ["cycle_id", "symbol", "route", "status", "price", "error"])
        return src

    def test_hotfix_mirrors_latest_and_legacy_without_network_or_orders(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = self.make_source(root)
            latest = root / "latest"
            legacy = root / "legacy"
            status = run_dashboard_hotfix(DashboardHotfixConfig(src, legacy, latest, True, True, True, True, False))
            self.assertTrue(status["r58_1_r2b_passed"])
            self.assertFalse(status["network_used_by_hotfix"])
            self.assertFalse(status["order_endpoint_used"])
            self.assertFalse(status["real_order_submitted"])
            self.assertTrue((latest / "dashboard_compatibility_status.json").exists())
            self.assertTrue((latest / "latest_portfolio_pnl_timeseries.csv").exists())
            self.assertTrue((legacy / "r58_1_portfolio_pnl_timeseries.csv").exists())
            rows = read_csv(legacy / "r58_1_portfolio_pnl_timeseries.csv")
            self.assertEqual(rows[-1]["total_public_price_pnl_usd"], "5")
            self.assertIn("total_pnl_usd", rows[-1])
            self.assertTrue((latest / "dashboard_snapshot.html").exists())

    def test_missing_source_outputs_holds_cleanly(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            status = run_dashboard_hotfix(DashboardHotfixConfig(root / "missing", root / "legacy", root / "latest", True, True, True, True, False))
            self.assertFalse(status["r58_1_r2b_passed"])
            self.assertEqual(status["blocker_summary"], ["MISSING_R58_1_R2_SOURCE_OUTPUTS"])
            self.assertTrue((root / "latest" / "dashboard_compatibility_status.json").exists())

    def test_can_disable_legacy_mirror(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = self.make_source(root)
            status = run_dashboard_hotfix(DashboardHotfixConfig(src, root / "legacy", root / "latest", True, False, True, False, False))
            self.assertTrue(status["r58_1_r2b_passed"])
            self.assertFalse((root / "legacy").exists())
            self.assertTrue((root / "latest" / "latest_runner_report.json").exists())


if __name__ == "__main__":
    unittest.main()
