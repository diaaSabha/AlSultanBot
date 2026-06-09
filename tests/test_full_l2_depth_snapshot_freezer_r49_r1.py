import json
import math
import tempfile
import unittest
from pathlib import Path

from research.full_l2_depth_snapshot_freezer_r49_r1 import (
    AsyncJsonlSerializer,
    build_full_depth_snapshot,
    compute_liquidity_density,
    compute_order_book_imbalance,
    predict_vwap_slippage,
    parse_depth_levels,
)
from data.full_l2_depth_snapshot_freezer_r49_r1 import run_full_l2_depth_snapshot_freezer


def sample_depth(levels=60):
    bids = [[str(100.0 - i * 0.01), str(10 + i)] for i in range(levels)]
    asks = [[str(100.01 + i * 0.01), str(5 + i)] for i in range(levels)]
    return {"lastUpdateId": 123456, "bids": bids, "asks": asks}


class FullL2DepthSnapshotFreezerTests(unittest.TestCase):
    def test_build_snapshot_freezes_50_levels_and_hashes(self):
        snap = build_full_depth_snapshot(symbol="ADAUSDT", raw_depth=sample_depth(), max_levels=50, local_receive_ns=1700000000300000000)
        self.assertEqual(snap.depth_level_count_bid, 50)
        self.assertEqual(snap.depth_level_count_ask, 50)
        self.assertTrue(snap.deep_book_aggregator_used)
        self.assertEqual(len(snap.cryptographic_hash), 64)
        self.assertFalse(snap.proxy_used)
        self.assertFalse(snap.order_creation_allowed)

    def test_order_book_imbalance_formula(self):
        bids = parse_depth_levels([[100, 10], [99, 10]], 2)
        asks = parse_depth_levels([[101, 5], [102, 5]], 2)
        obi = compute_order_book_imbalance(bids, asks, depth_levels=2)
        self.assertAlmostEqual(obi, (20 - 10) / (20 + 10))

    def test_liquidity_density_buckets(self):
        bids = parse_depth_levels([[99.99, 10], [99.8, 10]], 10)
        asks = parse_depth_levels([[100.01, 5], [100.8, 5]], 10)
        density = compute_liquidity_density(bids, asks, 100.0, [5, 10, 50])
        self.assertGreater(density["bid_5bps_usd"], 0)
        self.assertGreater(density["ask_5bps_usd"], 0)
        self.assertGreaterEqual(density["bid_50bps_usd"], density["bid_5bps_usd"])

    def test_vwap_slippage_predictor_buy_and_sell(self):
        asks = parse_depth_levels([[100.01, 5], [100.02, 5]], 10)
        pred = predict_vwap_slippage(asks, "BUY", 750.0, 100.0)
        self.assertTrue(pred.fillable)
        self.assertGreater(pred.vwap_price, 100.0)
        self.assertGreater(pred.slippage_bps, 0)

    def test_async_jsonl_serializer_writes_payload(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "out.jsonl"
            snap = build_full_depth_snapshot(symbol="ADAUSDT", raw_depth=sample_depth(), max_levels=50)
            with AsyncJsonlSerializer(path) as writer:
                writer.enqueue(snap)
            rows = path.read_text(encoding="utf-8").strip().splitlines()
            self.assertEqual(len(rows), 1)
            self.assertEqual(json.loads(rows[0])["symbol"], "ADAUSDT")

    def test_cli_run_with_fixtures_creates_required_artifact(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fixture = root / "fixture"
            fixture.mkdir()
            (fixture / "ADAUSDT_depth.json").write_text(json.dumps(sample_depth()), encoding="utf-8")
            out = root / "out"
            report = run_full_l2_depth_snapshot_freezer(
                symbols=["ADAUSDT"],
                output_dir=out,
                overwrite_output=True,
                fixture_dir=fixture,
                max_levels=50,
            )
            self.assertTrue(report["r49_1_r1_passed"])
            self.assertEqual(report["snapshot_count"], 1)
            self.assertTrue((out / "r49_l2_full_depth_snapshot.jsonl").exists())
            self.assertEqual(report["proxy_used_count"], 0)

    def test_blocks_if_no_symbols_and_no_candidate_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "out"
            report = run_full_l2_depth_snapshot_freezer(symbols=None, output_dir=out, overwrite_output=True, fixture_dir=Path(tmp))
            self.assertFalse(report["r49_1_r1_passed"])
            self.assertGreater(report["source_blocker_count"], 0)

    def test_snapshot_payload_contains_required_json_contract_fields(self):
        snap = build_full_depth_snapshot(symbol="LINKUSDT", raw_depth=sample_depth(), max_levels=50)
        payload = json.loads(snap.to_json_line())
        self.assertIn("liquidity_density", payload)
        self.assertIn("l2_state", payload)
        self.assertIn("bids", payload["l2_state"])
        self.assertIn("asks", payload["l2_state"])
        self.assertIn("slippage_predictions", payload)
        self.assertTrue(payload["async_jsonl_serializer_required"])


if __name__ == "__main__":
    unittest.main()
