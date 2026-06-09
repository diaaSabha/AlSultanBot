from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from data.legacy_style_dashboard_snapshot_r58_1_r3c import compute_metrics, load_latest_bundle, render_once


class R581R3CLegacyStyleDashboardTests(unittest.TestCase):
    def _write_csv(self, path: Path, rows):
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", newline="", encoding="utf-8") as fh:
            if not rows:
                fh.write("")
                return
            writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)

    def _fixture(self, root: Path) -> tuple[Path, Path, Path]:
        latest = root / "latest"
        out = root / "out"
        legacy = root / "legacy"
        latest.mkdir(parents=True, exist_ok=True)
        (latest / "dashboard_compatibility_status.json").write_text(json.dumps({
            "runner_status": "RUNNING_SUPERVISED_HEARTBEAT_ACTIVE",
            "paper_only": True,
            "public_data_only": True,
            "live_public_market_data_used": True,
            "dashboard_accounting_invariant_passed": True,
            "private_endpoint_used": False,
            "signed_request_used": False,
            "order_endpoint_used": False,
            "real_order_submitted": False,
            "live_trading": False,
        }), encoding="utf-8")
        (latest / "latest_supervised_heartbeat.json").write_text(json.dumps({
            "cycle_id": 3,
            "heartbeat_state": "ACTIVE",
            "heartbeat_utc": "2026-06-07T00:00:00+00:00",
        }), encoding="utf-8")
        self._write_csv(latest / "latest_portfolio_pnl_timeseries.csv", [
            {"cycle_id": 1, "open_paper_pnl_usd": 0, "closed_paper_pnl_usd": 0, "total_public_price_pnl_usd": 0, "return_on_allocated_percent": 0},
            {"cycle_id": 2, "open_paper_pnl_usd": 0.1, "closed_paper_pnl_usd": 0, "total_public_price_pnl_usd": 0.1, "return_on_allocated_percent": 0.02},
            {"cycle_id": 3, "open_paper_pnl_usd": 0.0, "closed_paper_pnl_usd": 0.05, "total_public_price_pnl_usd": 0.05, "return_on_allocated_percent": 0.01},
        ])
        self._write_csv(latest / "latest_closed_paper_positions.csv", [
            {"paper_position_id": "P1", "symbol": "BTCUSDT", "direction": "LONG", "entry_price": 100, "exit_price": 101, "closed_paper_pnl_usd": 0.1, "real_order_request_created": False},
            {"paper_position_id": "P2", "symbol": "SOLUSDT", "direction": "LONG", "entry_price": 10, "exit_price": 9, "closed_paper_pnl_usd": -0.05, "real_order_request_created": False},
        ])
        self._write_csv(latest / "latest_open_paper_positions.csv", [])
        return latest, out, legacy

    def test_metrics_are_computed_from_local_files(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            latest, out, legacy = self._fixture(Path(td))
            bundle = load_latest_bundle(latest, out)
            metrics = compute_metrics(bundle)
            self.assertEqual(metrics["closed_count"], 2)
            self.assertEqual(metrics["wins"], 1)
            self.assertEqual(metrics["losses"], 1)
            self.assertAlmostEqual(metrics["win_rate"], 50.0)
            self.assertTrue(metrics["accounting_ok"])
            self.assertTrue(metrics["locks_clean"])

    def test_render_writes_legacy_style_dashboard_snapshot(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            latest, out, legacy = self._fixture(Path(td))
            report = render_once(latest, out, legacy, overwrite=True)
            self.assertTrue(report["dashboard_fresh"])
            html = (latest / "dashboard_snapshot.html").read_text(encoding="utf-8")
            self.assertIn("Closed Observations", html)
            self.assertIn("Win Rate", html)
            self.assertIn("Recent Net PnL Curve", html)
            self.assertIn("Edge Breakdown", html)
            self.assertIn("Symbol Breakdown", html)
            self.assertIn("Pause Auto Refresh", html)
            self.assertIn("no private endpoints", html)
            self.assertTrue((legacy / "dashboard_snapshot.html").exists())
            self.assertFalse(report["dashboard_network_used"])
            self.assertFalse(report["runner_logic_changed"])
            self.assertFalse(report["real_order_submitted"])

    def test_no_source_rows_holds_but_still_writes_placeholder_dashboard(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            report = render_once(root / "latest", root / "out", root / "legacy", overwrite=True)
            self.assertFalse(report["dashboard_fresh"])
            self.assertEqual(report["blocker_summary"], ["NO_R58_1_R3_SOURCE_ROWS_YET"])
            self.assertTrue((root / "latest" / "dashboard_snapshot.html").exists())


if __name__ == "__main__":
    unittest.main()
