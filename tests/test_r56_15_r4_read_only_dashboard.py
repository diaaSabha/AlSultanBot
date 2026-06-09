from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from dashboard.r56_15_r3_read_only_dashboard import (
    DEFAULT_PORT,
    VERSION,
    build_dashboard_payload,
    build_once_report,
    load_r56_15_r3_dashboard_data,
    render_dashboard_html,
)


class R5615R4ReadOnlyDashboardTests(unittest.TestCase):
    def _write_csv(self, path: Path, rows: list[dict[str, object]]) -> None:
        if not rows:
            path.write_text("", encoding="utf-8")
            return
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)

    def _make_memory(self) -> Path:
        tmp = Path(tempfile.mkdtemp())
        mem = tmp / "memory" / "auto_edge_discovery_engine_r56"
        mem.mkdir(parents=True, exist_ok=True)
        status = {
            "market_source": "BINANCE_PUBLIC_24HR_TICKER",
            "network_used": True,
            "normalized_price_source_field": "lastPrice",
            "entry_exit_same_source_required": True,
            "price_integrity_passed": True,
            "portfolio_net_r_total": 0.75,
            "portfolio_paper_pnl_usd": 150.0,
            "paper_order_request_created": False,
            "real_order_request_created": False,
            "real_order_submitted": False,
            "live_trading": False,
            "rejected_abnormal_jump_count": 0,
            "rejected_price_source_mismatch_count": 0,
            "rejected_same_snapshot_close_count": 0,
        }
        (mem / "r56_15_r3_dashboard_status.json").write_text(json.dumps(status), encoding="utf-8")
        self._write_csv(mem / "r56_15_r3_open_observations.csv", [
            {
                "observation_id": "OBS-OPEN", "opened_at": "2026-06-05T10:00:00+00:00", "last_update_at": "2026-06-05T10:01:00+00:00",
                "open_cycle": 1, "last_cycle": 2, "edge": "Edge #1", "edge_id": "EDGE_1", "mechanism": "LIQUIDATION_CASCADE",
                "symbol": "ADAUSDT", "direction": "SELL_PAPER", "entry_price": 0.16, "latest_price": 0.159, "score": 0.74,
                "status": "OPEN", "age_cycles": 1, "ttl_cycles_remaining": 4, "entry_source_field": "lastPrice", "latest_source_field": "lastPrice",
                "entry_snapshot_time_utc": "2026-06-05T10:00:00+00:00", "latest_snapshot_time_utc": "2026-06-05T10:01:00+00:00",
                "source_file": "BINANCE_PUBLIC_24HR_TICKER", "market_source": "BINANCE_PUBLIC_24HR_TICKER",
            }
        ])
        self._write_csv(mem / "r56_15_r3_closed_observations.csv", [
            {
                "observation_id": "OBS-WIN", "opened_at": "2026-06-05T10:00:00+00:00", "closed_at": "2026-06-05T10:05:00+00:00",
                "open_cycle": 1, "close_cycle": 6, "edge": "Edge #1", "edge_id": "EDGE_1", "mechanism": "LIQUIDATION_CASCADE",
                "symbol": "ADAUSDT", "direction": "SELL_PAPER", "entry_price": 0.16, "exit_price": 0.158, "score": 0.74,
                "close_reason": "TAKE_PROFIT_OBSERVED_NORMALIZED_LAST_PRICE", "outcome": "PAPER_OBSERVATION_CLOSED_WIN",
                "net_r": 1.0, "paper_pnl_usd": 200.0, "age_cycles": 5, "entry_source_field": "lastPrice", "exit_source_field": "lastPrice",
                "entry_snapshot_time_utc": "2026-06-05T10:00:00+00:00", "exit_snapshot_time_utc": "2026-06-05T10:05:00+00:00",
                "source_file": "BINANCE_PUBLIC_24HR_TICKER", "market_source": "BINANCE_PUBLIC_24HR_TICKER",
            },
            {
                "observation_id": "OBS-LOSS", "opened_at": "2026-06-05T10:06:00+00:00", "closed_at": "2026-06-05T10:08:00+00:00",
                "open_cycle": 7, "close_cycle": 9, "edge": "Edge #2", "edge_id": "EDGE_2", "mechanism": "FUNDING_RATE_REVERSION",
                "symbol": "BTCUSDT", "direction": "SELL_PAPER", "entry_price": 60000, "exit_price": 60100, "score": 0.65,
                "close_reason": "STOP_LOSS_OBSERVED_NORMALIZED_LAST_PRICE", "outcome": "PAPER_OBSERVATION_CLOSED_LOSS",
                "net_r": -0.25, "paper_pnl_usd": -50.0, "age_cycles": 2, "entry_source_field": "lastPrice", "exit_source_field": "lastPrice",
                "entry_snapshot_time_utc": "2026-06-05T10:06:00+00:00", "exit_snapshot_time_utc": "2026-06-05T10:08:00+00:00",
                "source_file": "BINANCE_PUBLIC_24HR_TICKER", "market_source": "BINANCE_PUBLIC_24HR_TICKER",
            },
        ])
        self._write_csv(mem / "r56_15_r3_price_integrity_rejections.csv", [
            {"time": "2026-06-05T10:01:00+00:00", "cycle_count": 2, "rejection_code": "MIN_AGE_OR_SAME_SNAPSHOT_CLOSE_BLOCKED", "observation_id": "OBS-OPEN", "symbol": "ADAUSDT", "edge_id": "EDGE_1", "detail": "age_cycles=1|min_age=2"}
        ])
        self._write_csv(mem / "r56_15_r3_raw_ticker_price_source_audit.csv", [
            {"time": "2026-06-05T10:00:00+00:00", "cycle_count": 1, "symbol": "ADAUSDT", "lastPrice": 0.16, "openPrice": 0.17, "highPrice": 0.18, "lowPrice": 0.15, "weightedAvgPrice": 0.165, "priceChangePercent": -2.0, "normalized_price_source_field": "lastPrice", "market_source": "BINANCE_PUBLIC_24HR_TICKER"}
        ])
        return mem

    def test_payload_computes_summary_from_r56_15_r3_files_only(self) -> None:
        mem = self._make_memory()
        data = load_r56_15_r3_dashboard_data(mem)
        payload = build_dashboard_payload(data)
        summary = payload["summary"]
        self.assertEqual(VERSION, "0.45.7.56-r56.15-r4")
        self.assertEqual(DEFAULT_PORT, 8182)
        self.assertEqual(summary["market_source"], "BINANCE_PUBLIC_24HR_TICKER")
        self.assertEqual(summary["normalized_price_source_field"], "lastPrice")
        self.assertTrue(summary["price_integrity_passed"])
        self.assertEqual(summary["closed_observation_count"], 2)
        self.assertEqual(summary["open_observation_count"], 1)
        self.assertEqual(summary["realized_win_count"], 1)
        self.assertEqual(summary["realized_loss_count"], 1)
        self.assertAlmostEqual(summary["computed_net_r_total"], 0.75)
        self.assertAlmostEqual(summary["computed_paper_pnl_usd"], 150.0)
        self.assertFalse(summary["dashboard_public_network_used"])

    def test_html_is_read_only_and_contains_no_unsafe_controls(self) -> None:
        mem = self._make_memory()
        payload = build_dashboard_payload(load_r56_15_r3_dashboard_data(mem))
        page = render_dashboard_html(payload)
        self.assertIn("Read-Only Dashboard", page)
        self.assertIn("No orders / no live trading", page)
        self.assertIn("BINANCE_PUBLIC_24HR_TICKER", page)
        self.assertIn("lastPrice", page)
        self.assertNotIn("Start Trading", page)
        self.assertNotIn("Submit Order", page)
        self.assertNotIn("API Key", page)
        self.assertNotIn("dashboard_api_payload", page)
        self.assertNotIn("fetch('https://", page)

    def test_once_report_passes_and_does_not_create_order_flags(self) -> None:
        mem = self._make_memory()
        report = build_once_report(mem)
        self.assertTrue(report["r56_15_r4_passed"])
        self.assertEqual(report["r56_15_r4_decision"], "R56_15_R4_READ_ONLY_DASHBOARD_READY_NO_PAYLOAD_WRITER_NO_MARKET_OVERRIDE")
        self.assertFalse(report["payload_writer_enabled"])
        self.assertFalse(report["market_data_fetch_enabled"])
        self.assertFalse(report["market_source_override_enabled"])
        self.assertFalse(report["paper_order_request_created"])
        self.assertFalse(report["real_order_request_created"])
        self.assertFalse(report["real_order_submitted"])
        self.assertFalse(report["live_trading"])
        self.assertFalse(report["network_used"])

    def test_source_code_has_no_file_writer_or_market_fetch(self) -> None:
        source = Path("dashboard/r56_15_r3_read_only_dashboard.py").read_text(encoding="utf-8")
        self.assertNotIn("requests.get", source)
        self.assertNotIn("requests.post", source)
        self.assertNotIn("urllib.request.urlopen", source)
        self.assertNotIn("csv.DictWriter", source)
        self.assertNotIn(".write_text", source)
        self.assertNotIn("dashboard_api_payload.json", source)
        self.assertIn("def do_POST", source)
        self.assertIn("method_not_allowed", source)


if __name__ == "__main__":
    unittest.main()
