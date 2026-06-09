from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from data.paper_lifecycle_observation_review_r56_16 import run_review


class R56_16PaperLifecycleObservationReviewTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)
        self.input_dir = self.base / "input"
        self.output_dir = self.base / "output"
        self.input_dir.mkdir(parents=True)
        self.output_dir.mkdir(parents=True)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def _write_status(self, **overrides):
        status = {
            "api_key_required": False,
            "private_endpoint_used": False,
            "signed_request_used": False,
            "order_endpoint_used": False,
            "paper_order_request_created": False,
            "real_order_request_created": False,
            "real_order_submitted": False,
            "live_trading": False,
            "runtime_publish_allowed": False,
            "config_write_allowed": False,
            "market_source": "BINANCE_PUBLIC_24HR_TICKER",
            "normalized_price_source_field": "lastPrice",
            "entry_exit_same_source_required": True,
            "price_integrity_passed": True,
            "rejected_abnormal_jump_count": 0,
            "rejected_price_source_mismatch_count": 0,
            "network_used": True,
            "public_market_data_read": True,
            "version": "0.45.7.56-r56.15-r3",
            "dashboard_status_created_utc": "2026-06-06T10:44:18+00:00",
            "portfolio_net_r_total": 0.0,
            "portfolio_paper_pnl_usd": 0.0,
        }
        status.update(overrides)
        (self.input_dir / "r56_15_r3_dashboard_status.json").write_text(json.dumps(status), encoding="utf-8")

    def _write_closed(self, rows):
        fields = [
            "observation_id", "opened_at", "closed_at", "open_cycle", "close_cycle", "edge", "edge_id", "mechanism",
            "symbol", "direction", "entry_price", "exit_price", "score", "close_reason", "outcome", "net_r", "pnl_usd",
            "age_cycles", "entry_source_field", "latest_source_field", "entry_snapshot_time_utc", "latest_snapshot_time_utc",
            "source_file", "market_source",
        ]
        with (self.input_dir / "r56_15_r3_closed_observations.csv").open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fields)
            writer.writeheader(); writer.writerows(rows)

    def _write_open(self):
        fields = [
            "observation_id", "opened_at", "last_update_at", "open_cycle", "last_cycle", "edge", "edge_id", "mechanism",
            "symbol", "direction", "entry_price", "latest_price", "score", "status", "age_cycles", "ttl_cycles_remaining",
            "entry_source_field", "latest_source_field", "entry_snapshot_time_utc", "latest_snapshot_time_utc", "source_file", "market_source",
        ]
        with (self.input_dir / "r56_15_r3_open_observations.csv").open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fields)
            writer.writeheader()
            writer.writerow({
                "observation_id": "OPEN1", "opened_at": "2026-06-06T10:42:16+00:00", "last_update_at": "2026-06-06T10:44:18+00:00",
                "open_cycle": 1, "last_cycle": 2, "edge": "Edge #1", "edge_id": "EDGE_1", "mechanism": "LIQUIDATION_CASCADE",
                "symbol": "ETHUSDT", "direction": "SELL_PAPER", "entry_price": 1540.0, "latest_price": 1545.0,
                "score": 0.67, "status": "OPEN", "age_cycles": 2, "ttl_cycles_remaining": 3,
                "entry_source_field": "lastPrice", "latest_source_field": "lastPrice", "entry_snapshot_time_utc": "2026-06-06T10:42:16+00:00",
                "latest_snapshot_time_utc": "2026-06-06T10:44:18+00:00", "source_file": "BINANCE_PUBLIC_24HR_TICKER", "market_source": "BINANCE_PUBLIC_24HR_TICKER",
            })

    def _write_rejections(self):
        (self.input_dir / "r56_15_r3_price_integrity_rejections.csv").write_text(
            "2026-06-06T10:44:18+00:00,1448,OPEN_SYMBOL_OBSERVATION_EXISTS_CROSS_EDGE_LOCK,,ETHUSDT,EDGE_1,Same symbol already open\n",
            encoding="utf-8",
        )

    def _base_rows(self):
        rows = []
        net = [0.8, -0.4, 0.3, -0.7, 1.0, -0.2, 0.5, 0.4, -0.3, 0.6]
        for i, r in enumerate(net):
            is_win = r > 0
            symbol = ["BTCUSDT", "ETHUSDT", "ADAUSDT", "SOLUSDT", "BNBUSDT"][i % 5]
            entry = 100.0
            exit_price = 99.0 if is_win else 101.0
            rows.append({
                "observation_id": f"OBS{i}",
                "opened_at": f"2026-06-06T0{i}:00:00+00:00",
                "closed_at": f"2026-06-06T0{i}:05:00+00:00",
                "open_cycle": i,
                "close_cycle": i + 5,
                "edge": "Edge #1" if i % 2 == 0 else "Edge #2",
                "edge_id": "EDGE_1" if i % 2 == 0 else "EDGE_2",
                "mechanism": "LIQUIDATION_CASCADE" if i % 2 == 0 else "FUNDING_RATE_REVERSION",
                "symbol": symbol,
                "direction": "SELL_PAPER",
                "entry_price": entry,
                "exit_price": exit_price,
                "score": 0.6,
                "close_reason": "TAKE_PROFIT_OBSERVED_NORMALIZED_LAST_PRICE" if is_win else "STOP_LOSS_OBSERVED_NORMALIZED_LAST_PRICE",
                "outcome": "PAPER_OBSERVATION_CLOSED_WIN" if is_win else "PAPER_OBSERVATION_CLOSED_LOSS",
                "net_r": r,
                "pnl_usd": r * 200,
                "age_cycles": 5,
                "entry_source_field": "lastPrice",
                "latest_source_field": "lastPrice",
                "entry_snapshot_time_utc": f"2026-06-06T0{i}:00:00+00:00",
                "latest_snapshot_time_utc": f"2026-06-06T0{i}:05:00+00:00",
                "source_file": "BINANCE_PUBLIC_24HR_TICKER",
                "market_source": "BINANCE_PUBLIC_24HR_TICKER",
            })
        return rows

    def test_review_passes_and_detects_short_delta_exposure(self):
        rows = self._base_rows()
        net_total = sum(float(r["net_r"]) for r in rows)
        self._write_status(portfolio_net_r_total=net_total, portfolio_paper_pnl_usd=net_total * 200)
        self._write_closed(rows); self._write_open(); self._write_rejections()
        report = run_review(self.input_dir, self.output_dir, overwrite=True, minimum_closed_observations=10)
        self.assertTrue(report["r56_16_passed"])
        self.assertTrue(report["short_delta_exposure_review"]["short_delta_exposure_detected"])
        self.assertTrue(report["short_delta_exposure_review"]["long_counter_edge_required"])
        self.assertEqual(report["open_exposure_snapshot_count"], 1)
        self.assertTrue(report["open_exposure_not_in_realized_pnl"])

    def test_price_integrity_failure_blocks_review(self):
        rows = self._base_rows()
        net_total = sum(float(r["net_r"]) for r in rows)
        self._write_status(portfolio_net_r_total=net_total, portfolio_paper_pnl_usd=net_total * 200, price_integrity_passed=False)
        self._write_closed(rows); self._write_open(); self._write_rejections()
        report = run_review(self.input_dir, self.output_dir, overwrite=True, minimum_closed_observations=10)
        self.assertFalse(report["r56_16_passed"])
        self.assertIn("PRICE_INTEGRITY_NOT_PASSED", report["blocker_summary"])

    def test_minimum_closed_gate_blocks_small_sample(self):
        rows = self._base_rows()[:2]
        net_total = sum(float(r["net_r"]) for r in rows)
        self._write_status(portfolio_net_r_total=net_total, portfolio_paper_pnl_usd=net_total * 200)
        self._write_closed(rows); self._write_open(); self._write_rejections()
        report = run_review(self.input_dir, self.output_dir, overwrite=True, minimum_closed_observations=10)
        self.assertFalse(report["r56_16_passed"])
        self.assertIn("MINIMUM_CLOSED_OBSERVATION_GATE_FAILED", report["blocker_summary"])

    def test_output_artifacts_created(self):
        rows = self._base_rows()
        net_total = sum(float(r["net_r"]) for r in rows)
        self._write_status(portfolio_net_r_total=net_total, portfolio_paper_pnl_usd=net_total * 200)
        self._write_closed(rows); self._write_open(); self._write_rejections()
        run_review(self.input_dir, self.output_dir, overwrite=True, minimum_closed_observations=10)
        expected = [
            "r56_16_24h_paper_lifecycle_observation_review_report.json",
            "r56_16_edge_summary.csv",
            "r56_16_symbol_summary.csv",
            "r56_16_hourly_summary.csv",
            "r56_16_drawdown_events.csv",
            "r56_16_rejection_summary.csv",
            "r56_16_long_counter_edge_readiness.csv",
            "r56_16_open_exposure_snapshot.csv",
        ]
        for name in expected:
            self.assertTrue((self.output_dir / name).exists(), name)


if __name__ == "__main__":
    unittest.main()
