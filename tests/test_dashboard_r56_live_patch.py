from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from dashboard.alsultan_r56_patch import build_r56_html_block, load_r56_data, patch_dashboard_html


class DashboardR56LivePatchTests(unittest.TestCase):
    def _write_csv(self, path: Path, rows: list[dict[str, object]]) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)

    def _fixture(self, root: Path) -> None:
        self._write_csv(
            root / "memory/bybit_derivatives_controlled_public_paper_observation_runner_r55_7/r55_7_controlled_paper_observation_ledger.csv",
            [
                {"timestamp": "2026-06-01T00:00:00Z", "symbol": "BTCUSDT", "direction": "SHORT", "entry_price": "100", "exit_price": "98", "net_r": "0.30"},
                {"timestamp": "2026-06-01T01:00:00Z", "symbol": "ETHUSDT", "direction": "SHORT", "entry_price": "100", "exit_price": "101", "net_r": "-0.20"},
            ],
        )
        self._write_csv(
            root / "memory/auto_edge_discovery_engine_r56/r56_paper_edge2_observation_ledger.csv",
            [
                {"timestamp": "2026-06-01T02:00:00Z", "symbol": "BNBUSDT", "direction": "SHORT", "entry_price": "100", "exit_price": "97", "short_net_r": "0.50"},
                {"timestamp": "2026-06-01T03:00:00Z", "symbol": "SOLUSDT", "direction": "SHORT", "entry_price": "100", "exit_price": "96", "short_net_r": "0.40"},
            ],
        )
        self._write_csv(
            root / "memory/auto_edge_discovery_engine_r56/r56_6_ttl_enrollment_ledger.csv",
            [
                {"edge_id": "EDGE_1_R55_VOLATILE", "alpha_remaining": "0.80", "breach_threshold": "0.25", "review_frequency_days": "30"},
                {"edge_id": "EDGE_2_R56_AUTO", "alpha_remaining": "0.60", "breach_threshold": "0.40", "review_frequency_days": "14"},
            ],
        )
        manifest = root / "memory/auto_edge_discovery_engine_r56/r56_6_portfolio_manifest.json"
        manifest.parent.mkdir(parents=True, exist_ok=True)
        manifest.write_text(json.dumps({"edge_count": 2, "portfolio_kelly_fraction": 0.03259594, "live_trading": False}), encoding="utf-8")

    def test_load_r56_data_reads_all_live_dashboard_sources(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._fixture(root)
            data = load_r56_data(root)
            self.assertEqual(len(data["edge1_signals"]), 2)
            self.assertEqual(len(data["edge2_signals"]), 2)
            self.assertEqual(len(data["ttl_rows"]), 2)
            self.assertEqual(data["portfolio_manifest"]["edge_count"], 2)

    def test_build_html_contains_complete_user_spec_sections(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._fixture(root)
            html = build_r56_html_block(load_r56_data(root))
            for marker in [
                "AlSultanBot Paper Trading Dashboard",
                "Paper Trading Dashboard v0.45.7",
                "● Paper Mode",
                "Total Signals",
                "Portfolio Win Rate",
                "Net R (total)",
                "P&L ($)",
                "Edge #1",
                "Edge #2",
                "Liquidation Cascade",
                "Funding Rate Reversion",
                "Cumulative Net R",
                "r56-line-e1",
                "r56-line-e2",
                "r56-line-combined",
                "TTL Health Bars",
                "ROI Projection",
                "System Alerts",
                "Recent Signals Table",
                "R56_LIVE_AUTO_REFRESH_MS = 5000",
            ]:
                self.assertIn(marker, html)
            self.assertNotIn("● Live Mode", html)

    def test_patch_injects_before_main_and_replaces_heartbeat_refresh(self) -> None:
        original = "<html><body><main><section>Base</section></main><script>setInterval(()=>{if(autoRefresh)fetch('/api/heartbeat').catch(()=>{});},5000);</script></body></html>"
        patched = patch_dashboard_html(original, {"edge1_signals": [], "edge2_signals": [], "ttl_rows": [], "portfolio_manifest": {}})
        self.assertIn('id="r56-live-dashboard"', patched)
        self.assertLess(patched.index('id="r56-live-dashboard"'), patched.index("</main>"))
        self.assertIn("location.reload()", patched)
        self.assertNotIn("fetch('/api/heartbeat').catch", patched)

    def test_recent_table_and_alerts_render_from_ledgers(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._fixture(root)
            html = build_r56_html_block(load_r56_data(root))
            self.assertIn("BTCUSDT", html)
            self.assertIn("BNBUSDT", html)
            self.assertIn("+1.00R", html)  # combined net R = 0.30 - 0.20 + 0.50 + 0.40
            self.assertIn("ALERT_TTL_WATCH", html)


if __name__ == "__main__":
    unittest.main()
