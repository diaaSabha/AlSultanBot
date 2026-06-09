import json
import tempfile
import unittest
from pathlib import Path

from research.public_l2_ofi_liquidity_snapshot_builder_r49 import (
    L2BuilderConfig,
    LocalL2LedgerSynchronizer,
    build_offline_l2_snapshots,
    validate_l2_output_schema,
)
from data.public_l2_ofi_liquidity_snapshot_builder_r49 import run_public_l2_ofi_builder


SNAPSHOT = {
    "lastUpdateId": 100,
    "bids": [["99.99", "120"], ["99.98", "90"], ["99.95", "70"], ["99.50", "50"]],
    "asks": [["100.01", "80"], ["100.02", "65"], ["100.05", "70"], ["100.50", "50"]],
}

EVENTS = [
    {"e": "depthUpdate", "E": 1000, "U": 101, "u": 101, "b": [["99.99", "150"]], "a": [["100.01", "60"]], "local_receive_ns": 1_000_000_000},
    {"e": "depthUpdate", "E": 1010, "U": 102, "u": 102, "b": [["99.97", "1100"]], "a": [], "local_receive_ns": 1_010_000_000},
    {"e": "depthUpdate", "E": 1050, "U": 103, "u": 103, "b": [["99.97", "0"]], "a": [], "local_receive_ns": 1_050_000_000},
    {"e": "depthUpdate", "E": 1120, "U": 104, "u": 104, "b": [["99.98", "130"]], "a": [["100.02", "40"]], "local_receive_ns": 1_120_000_000},
    {"e": "depthUpdate", "E": 1200, "U": 105, "u": 105, "b": [["99.99", "180"]], "a": [["100.01", "55"]], "local_receive_ns": 1_200_000_000},
]


class PublicL2OFITests(unittest.TestCase):
    def test_micro_price_and_liquidity_density_are_created(self) -> None:
        cfg = L2BuilderConfig(snapshot_interval_events=1, spoof_large_notional_usd=50_000)
        rows = build_offline_l2_snapshots(symbol="TESTUSDT", snapshot_payload=SNAPSHOT, depth_events=EVENTS, config=cfg)
        self.assertGreater(len(rows), 1)
        latest = rows[-1]
        self.assertIn("micro_price", latest)
        self.assertIn("bid_depth_10bps_usd", latest)
        self.assertIn("ask_depth_10bps_usd", latest)
        self.assertGreater(float(latest["available_liquidity_usd"]), 0.0)
        self.assertFalse(latest["proxy_used"])

    def test_exponential_ofi_is_bounded_and_signal_created(self) -> None:
        cfg = L2BuilderConfig(snapshot_interval_events=1)
        rows = build_offline_l2_snapshots(symbol="TESTUSDT", snapshot_payload=SNAPSHOT, depth_events=EVENTS, config=cfg)
        scores = [float(row["ofi_score"]) for row in rows]
        self.assertTrue(all(-1.0 <= score <= 1.0 for score in scores))
        self.assertTrue(any(row["ofi_signal"] in {"POSITIVE_BUY_PRESSURE_REVIEW_ONLY", "NEGATIVE_SELL_PRESSURE_REVIEW_ONLY", "NEUTRAL_REVIEW_ONLY"} for row in rows))

    def test_spoofing_filter_excludes_fast_large_transient_level(self) -> None:
        cfg = L2BuilderConfig(snapshot_interval_events=1, spoof_min_rest_ms=100, spoof_large_notional_usd=50_000)
        rows = build_offline_l2_snapshots(symbol="TESTUSDT", snapshot_payload=SNAPSHOT, depth_events=EVENTS, config=cfg)
        self.assertGreaterEqual(max(int(row["spoof_exclusion_count"]) for row in rows), 1)
        self.assertGreater(max(float(row["spoof_excluded_notional_usd"]) for row in rows), 0.0)

    def test_schema_validation_rejects_proxy_rows(self) -> None:
        cfg = L2BuilderConfig(snapshot_interval_events=1)
        rows = build_offline_l2_snapshots(symbol="TESTUSDT", snapshot_payload=SNAPSHOT, depth_events=EVENTS, config=cfg)
        self.assertEqual(validate_l2_output_schema(rows), [])
        bad = dict(rows[-1])
        bad["proxy_used"] = True
        self.assertTrue(any("PROXY_USED" in failure for failure in validate_l2_output_schema([bad])))

    def test_sequence_gap_is_detected(self) -> None:
        cfg = L2BuilderConfig(snapshot_interval_events=1)
        ledger = LocalL2LedgerSynchronizer("TESTUSDT", cfg)
        ledger.load_snapshot(SNAPSHOT["bids"], SNAPSHOT["asks"], 100)
        ledger.apply_depth_delta({"U": 105, "u": 105, "b": [["99.99", "130"]], "a": []}, local_receive_ns=1_000_000_000)
        row = ledger.derive_snapshot_row(event_time_ms=2000, local_receive_ns=1_100_000_000)
        self.assertTrue(row["sequence_gap_detected"])

    def test_offline_diagnostic_writes_strict_l2_artifact(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            snapshot_path = root / "snapshot.json"
            events_path = root / "events.jsonl"
            out = root / "out"
            snapshot_path.write_text(json.dumps(SNAPSHOT), encoding="utf-8")
            events_path.write_text("\n".join(json.dumps(event) for event in EVENTS), encoding="utf-8")
            report = run_public_l2_ofi_builder(
                symbols=["TESTUSDT"],
                output_dir=out,
                overwrite_output=True,
                source_snapshot_json=snapshot_path,
                source_depth_events_jsonl=events_path,
                source_symbol="TESTUSDT",
                config=L2BuilderConfig(snapshot_interval_events=1),
            )
            self.assertTrue(report["r49_1_passed"])
            self.assertTrue((out / "r49_l2_ofi_liquidity_snapshot.csv").exists())
            self.assertEqual(report["proxy_used_count"], 0)
            self.assertEqual(report["contract_audit_failure_count"], 0)
            self.assertTrue(report["public_websocket_delta_used"])

    def test_live_failure_blocks_without_proxy_fallback(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "out"
            cfg = L2BuilderConfig(public_ws_base_url="wss://127.0.0.1:1/ws", public_rest_base_url="https://127.0.0.1:1", websocket_timeout_seconds=0.05)
            report = run_public_l2_ofi_builder(symbols=["TESTUSDT"], output_dir=out, overwrite_output=True, config=cfg)
            self.assertFalse(report["r49_1_passed"])
            self.assertEqual(report["proxy_used_count"], 0)
            self.assertTrue(any("PUBLIC_L2_SYNC_FAILED" in item for item in report["blocker_summary"]))


if __name__ == "__main__":
    unittest.main()
