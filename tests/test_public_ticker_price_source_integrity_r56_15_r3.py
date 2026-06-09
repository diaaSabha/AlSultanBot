from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from research.public_ticker_price_source_normalization_lifecycle_pnl_integrity_r56_15_r3 import (
    MEMORY_DIR,
    R56_15_R2_DASHBOARD,
    R56_15_R3_DASHBOARD,
    R56_15_R3_OPEN,
    R56_15_R3_RAW_TICKER_AUDIT,
    R56_15_R3_REJECTIONS,
    VERSION,
    run_default_public_ticker_price_source_normalization_lifecycle_pnl_integrity,
)
from tools.audit_r56_15_r3_public_ticker_price_source_integrity import run_audit


def _seed_r2_state(root: Path) -> None:
    path = root / R56_15_R2_DASHBOARD
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({
        "r56_15_r2_status": "PAPER_SIGNAL_LIFECYCLE_DEDUP_COMPLETED",
        "r56_15_r2_decision": "PAPER_SIGNAL_LIFECYCLE_DEDUP_READY_FOR_24H_OBSERVATION_REVIEW_NO_ORDERS",
        "paper_runtime_started": True,
        "pilot_runtime_started": True,
    }), encoding="utf-8")


def _read_csv(path: Path):
    with path.open("r", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


class R5615R3PriceSourceIntegrityTests(unittest.TestCase):
    def test_raw_ticker_audit_uses_last_price_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _seed_r2_state(root)
            report = run_default_public_ticker_price_source_normalization_lifecycle_pnl_integrity(
                root=root, overwrite_output=True, allow_public_network=False, progress=True
            )
            self.assertTrue(report["r56_15_r3_passed"])
            self.assertEqual(report["normalized_price_source_field"], "lastPrice")
            rows = _read_csv(root / R56_15_R3_RAW_TICKER_AUDIT)
            self.assertGreaterEqual(len(rows), 5)
            self.assertTrue(all(row["normalized_price_source_field"] == "lastPrice" for row in rows))

    def test_same_snapshot_or_min_age_close_is_blocked(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _seed_r2_state(root)
            run_default_public_ticker_price_source_normalization_lifecycle_pnl_integrity(root=root, overwrite_output=True, allow_public_network=False)
            report = run_default_public_ticker_price_source_normalization_lifecycle_pnl_integrity(root=root, overwrite_output=False, allow_public_network=False)
            self.assertTrue(report["r56_15_r3_passed"])
            self.assertGreater(report["rejected_same_snapshot_close_count"], 0)
            self.assertEqual(report["closed_observation_count_this_cycle"], 0)
            dashboard = json.loads((root / R56_15_R3_DASHBOARD).read_text(encoding="utf-8"))
            self.assertTrue(dashboard["same_snapshot_close_blocked"])

    def test_abnormal_jump_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _seed_r2_state(root)
            mem = root / MEMORY_DIR
            mem.mkdir(parents=True, exist_ok=True)
            (root / MEMORY_DIR / "r56_15_r3_price_source_integrity_report.json").write_text(json.dumps({"cycle_count": 10}), encoding="utf-8")
            fields = [
                "observation_id", "opened_at", "last_update_at", "open_cycle", "last_cycle", "edge", "edge_id", "mechanism", "symbol", "direction",
                "entry_price", "latest_price", "score", "status", "age_cycles", "ttl_cycles_remaining", "entry_source_field", "latest_source_field",
                "entry_snapshot_time_utc", "latest_snapshot_time_utc", "source_file", "market_source",
            ]
            with (root / R56_15_R3_OPEN).open("w", encoding="utf-8", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=fields)
                writer.writeheader()
                writer.writerow({
                    "observation_id": "OBS3-ABNORMAL",
                    "opened_at": "2026-06-05T10:00:00+00:00",
                    "last_update_at": "2026-06-05T10:00:00+00:00",
                    "open_cycle": 1,
                    "last_cycle": 1,
                    "edge": "Edge #2",
                    "edge_id": "EDGE_2_R56_ADX_ATR_FUNDING_HIGH_SHORT",
                    "mechanism": "FUNDING_RATE_REVERSION",
                    "symbol": "ADAUSDT",
                    "direction": "SELL_PAPER",
                    "entry_price": "10.0",
                    "latest_price": "10.0",
                    "score": "0.7",
                    "status": "OPEN",
                    "age_cycles": "10",
                    "ttl_cycles_remaining": "1",
                    "entry_source_field": "lastPrice",
                    "latest_source_field": "lastPrice",
                    "entry_snapshot_time_utc": "2026-06-05T10:00:00+00:00",
                    "latest_snapshot_time_utc": "2026-06-05T10:00:00+00:00",
                    "source_file": "BINANCE_PUBLIC_24HR_TICKER",
                    "market_source": "BINANCE_PUBLIC_24HR_TICKER",
                })
            report = run_default_public_ticker_price_source_normalization_lifecycle_pnl_integrity(root=root, allow_public_network=False)
            self.assertTrue(report["r56_15_r3_passed"])
            self.assertGreater(report["rejected_abnormal_jump_count"], 0)
            rejection_rows = _read_csv(root / R56_15_R3_REJECTIONS)
            self.assertTrue(any(row["rejection_code"] == "ABNORMAL_PRICE_JUMP_REJECTED" for row in rejection_rows))

    def test_lifecycle_outputs_no_orders(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _seed_r2_state(root)
            report = run_default_public_ticker_price_source_normalization_lifecycle_pnl_integrity(root=root, overwrite_output=True, allow_public_network=False)
            self.assertEqual(report["version"], VERSION)
            self.assertFalse(report["paper_order_request_created"])
            self.assertFalse(report["real_order_request_created"])
            self.assertFalse(report["real_order_submitted"])
            self.assertFalse(report["live_trading"])
            self.assertFalse(report["runtime_publish_allowed"])
            self.assertFalse(report["config_write_allowed"])

    def test_audit_passes(self):
        self.assertEqual(run_audit()["overall_status"], "PASS")


if __name__ == "__main__":
    unittest.main()
