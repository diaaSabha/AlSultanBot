from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from dashboard.alsultan_r56_patch import load_r56_data, patch_dashboard_html


class DashboardR56PatchTests(unittest.TestCase):
    def _write_csv(self, path: Path, rows: list[dict[str, object]]) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)

    def test_load_r56_data_reads_all_expected_sources(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write_csv(
                root / "memory/bybit_derivatives_controlled_public_paper_observation_runner_r55_7/r55_7_controlled_paper_observation_ledger.csv",
                [{"timestamp": "2026-06-05T00:00:00Z", "symbol": "BTCUSDT", "net_r": "0.10"}],
            )
            self._write_csv(
                root / "memory/auto_edge_discovery_engine_r56/r56_paper_edge2_observation_ledger.csv",
                [{"timestamp": "2026-06-05T00:01:00Z", "symbol": "ETHUSDT", "net_r": "-0.20"}],
            )
            self._write_csv(
                root / "memory/auto_edge_discovery_engine_r56/r56_6_ttl_enrollment_ledger.csv",
                [{"edge_id": "EDGE_1_X", "breach_threshold": "0.25", "monitoring_review_frequency_days": "30"}],
            )
            manifest_path = root / "memory/auto_edge_discovery_engine_r56/r56_6_portfolio_manifest.json"
            manifest_path.parent.mkdir(parents=True, exist_ok=True)
            manifest_path.write_text(json.dumps({"edge_count": 2, "portfolio_kelly_fraction": 0.03259594}), encoding="utf-8")

            data = load_r56_data(root)
            self.assertEqual(len(data["e1_signals"]), 1)
            self.assertEqual(len(data["e2_signals"]), 1)
            self.assertEqual(len(data["ttl"]), 1)
            self.assertEqual(data["manifest"]["edge_count"], 2)

    def test_patch_dashboard_html_injects_block_before_main_close(self) -> None:
        original = "<html><body><main><section>Base</section></main></body></html>"
        patched = patch_dashboard_html(original, {"e1_signals": [], "e2_signals": [], "ttl": [], "manifest": {}})
        self.assertIn('id="r56-portfolio"', patched)
        self.assertLess(patched.index('id="r56-portfolio"'), patched.index("</main>"))
        self.assertIn("Portfolio — Edge Performance (r56)", patched)

    def test_patch_replaces_heartbeat_refresh_with_location_reload(self) -> None:
        original = "<main></main><script>setInterval(()=>{if(autoRefresh)fetch('/api/heartbeat').catch(()=>{});},5000);</script>"
        patched = patch_dashboard_html(original, {"e1_signals": [], "e2_signals": [], "ttl": [], "manifest": {}})
        self.assertIn("location.reload()", patched)
        self.assertNotIn("fetch('/api/heartbeat').catch", patched)

    def test_patch_empty_ledgers_are_safe_pending_state(self) -> None:
        original = "<main></main>"
        patched = patch_dashboard_html(original, {"e1_signals": [], "e2_signals": [], "ttl": [], "manifest": {}})
        self.assertIn("No signals yet", patched)
        self.assertIn("TTL Alpha", patched)
        self.assertIn("Kelly fraction", patched)


if __name__ == "__main__":
    unittest.main()
