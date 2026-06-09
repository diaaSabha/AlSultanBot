from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from data.legacy_24h_paper_observation_runner_r58_1_r4 import RuntimeConfig, run_legacy_observation, read_csv_rows, load_edge_book


class R581R4LegacyObservationRunnerTests(unittest.TestCase):
    def _price_book(self, root: Path) -> Path:
        path = root / "prices.json"
        path.write_text(json.dumps({
            "prices_by_cycle": [
                {"BTCUSDT": 100.0, "BNBUSDT": 50.0, "ETHUSDT": 200.0, "SOLUSDT": 25.0},
                {"BTCUSDT": 101.0, "BNBUSDT": 49.5, "ETHUSDT": 198.0, "SOLUSDT": 25.5},
                {"BTCUSDT": 102.0, "BNBUSDT": 50.5, "ETHUSDT": 201.0, "SOLUSDT": 25.2},
                {"BTCUSDT": 101.5, "BNBUSDT": 51.0, "ETHUSDT": 199.0, "SOLUSDT": 26.0},
                {"BTCUSDT": 103.0, "BNBUSDT": 51.5, "ETHUSDT": 197.0, "SOLUSDT": 26.4},
            ]
        }), encoding="utf-8")
        return path

    def _config(self, root: Path) -> RuntimeConfig:
        return RuntimeConfig(
            operator_id="TEST_OPERATOR",
            allow_public_network=False,
            hours=0.0833,
            cycles=5,
            sleep_seconds=0.0,
            total_budget_usd=500.0,
            max_open_observations=4,
            observation_ttl_cycles=1,
            risk_pct=0.01,
            cost_bps=0.0,
            close_at_end=True,
            output_dir=root / "out",
            latest_dashboard_dir=root / "latest",
            legacy_mirror_dir=root / "legacy",
            edge_book_path=None,
            offline_prices_path=self._price_book(root),
            overwrite=True,
            progress=False,
        )

    def test_default_edge_book_contains_three_edges(self) -> None:
        edges = load_edge_book(None, 4)
        edge_ids = {edge["edge_id"] for edge in edges}
        self.assertIn("Edge #1", edge_ids)
        self.assertIn("Edge #2", edge_ids)
        self.assertIn("Edge #3", edge_ids)

    def test_runner_accumulates_closed_observations_not_hold_positions(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            report = run_legacy_observation(self._config(root))
            self.assertTrue(report["r58_1_r4_passed"])
            self.assertEqual(report["open_observation_count"], 0)
            self.assertGreaterEqual(report["closed_observation_count"], 12)
            self.assertTrue(report["accounting_invariant_passed"])
            self.assertFalse(report["order_endpoint_used"])
            self.assertFalse(report["real_order_submitted"])
            closed = read_csv_rows(root / "latest" / "latest_closed_observations.csv")
            edge_ids = {row["edge_id"] for row in closed}
            self.assertIn("Edge #1", edge_ids)
            self.assertIn("Edge #2", edge_ids)
            self.assertIn("Edge #3", edge_ids)

    def test_dashboard_and_heartbeat_are_written_in_legacy_style(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            run_legacy_observation(self._config(root))
            html_path = root / "latest" / "dashboard_snapshot.html"
            self.assertTrue(html_path.exists())
            html = html_path.read_text(encoding="utf-8")
            self.assertIn("Closed Observations", html)
            self.assertIn("Win Rate", html)
            self.assertIn("Edge Breakdown", html)
            self.assertIn("Symbol Breakdown", html)
            self.assertIn("Pause Auto Refresh", html)
            heartbeat = json.loads((root / "latest" / "latest_supervised_heartbeat.json").read_text(encoding="utf-8"))
            self.assertEqual(heartbeat["heartbeat_state"], "FINAL")
            self.assertFalse(heartbeat["real_order_submitted"])

    def test_short_smoke_is_diagnostic_not_24h_approval(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            report = run_legacy_observation(self._config(Path(td)))
            self.assertFalse(report["approval_ready"])
            self.assertIn("SHORT_RUN_DIAGNOSTIC_ONLY_NOT_24H_EVIDENCE", report["blocker_summary"])


if __name__ == "__main__":
    unittest.main()
