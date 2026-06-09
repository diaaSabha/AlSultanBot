from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from dashboard.r57_12_read_only_dashboard import collect_dashboard_payload, run_once


class R5712ReadOnlyDashboardTests(unittest.TestCase):
    def test_payload_is_read_only_and_safe_without_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            payload = collect_dashboard_payload(Path(tmp))
            self.assertTrue(payload["dashboard_read_only"])
            self.assertFalse(payload["payload_writer_enabled"])
            self.assertFalse(payload["market_data_fetch_enabled"])
            self.assertFalse(payload["order_endpoint_used"])
            self.assertFalse(payload["live_trading"])
            self.assertEqual(payload["max_paper_positions"], 5)

    def test_reads_r57_12_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            mem = root / "memory" / "auto_edge_discovery_engine_r56"
            mem.mkdir(parents=True)
            (mem / "r57_12_24h_controlled_paper_portfolio_observation_report.json").write_text(json.dumps({
                "r57_12_passed": True,
                "portfolio_edge_count": 3,
                "short_edge_count": 2,
                "long_edge_count": 1,
                "max_paper_positions": 5,
                "market_source": "BINANCE_PUBLIC_24HR_TICKER",
                "normalized_price_source_field": "lastPrice",
                "price_integrity_passed": True,
                "open_position_count": 4,
                "closed_position_count": 1,
                "total_unrealized_r": 0.5,
                "total_realized_r": 1.2,
            }), encoding="utf-8")
            payload = collect_dashboard_payload(root)
            self.assertEqual(payload["open_position_count"], 4)
            self.assertEqual(payload["closed_position_count"], 1)
            self.assertEqual(payload["market_source"], "BINANCE_PUBLIC_24HR_TICKER")
            self.assertTrue(payload["price_integrity_passed"])

    def test_reads_open_and_closed_csv(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            mem = root / "memory" / "auto_edge_discovery_engine_r56"
            mem.mkdir(parents=True)
            with (mem / "r57_12_open_positions.csv").open("w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=["symbol", "side", "entry_price"])
                writer.writeheader()
                writer.writerow({"symbol": "BTCUSDT", "side": "SELL_PAPER", "entry_price": "100"})
            with (mem / "r57_12_closed_positions.csv").open("w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=["symbol", "net_r"])
                writer.writeheader()
                writer.writerow({"symbol": "ETHUSDT", "net_r": "0.3"})
            payload = collect_dashboard_payload(root)
            self.assertEqual(len(payload["open_positions_tail"]), 1)
            self.assertEqual(len(payload["closed_positions_tail"]), 1)

    def test_run_once_writes_snapshot_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            out = root / "snapshot.json"
            payload = run_once(root, out, progress=False)
            self.assertTrue(out.exists())
            self.assertTrue(payload["dashboard_read_only"])


if __name__ == "__main__":
    unittest.main()
