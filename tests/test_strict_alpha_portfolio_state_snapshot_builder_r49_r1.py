import csv
import json
import tempfile
import unittest
from pathlib import Path
from dataclasses import FrozenInstanceError

from research.strict_alpha_portfolio_state_snapshot_builder_r49_r1 import (
    StrictAlphaTriggerPayload,
    run_strict_alpha_portfolio_snapshot_builder,
)


def write_csv(path: Path, rows, fields=None):
    path.parent.mkdir(parents=True, exist_ok=True)
    if fields is None:
        fields = list(rows[0].keys()) if rows else []
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for r in rows:
            w.writerow(r)


def write_jsonl(path: Path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")


class StrictAlphaPortfolioR49R1Tests(unittest.TestCase):
    def make_sources(self, root: Path, static_weights=False, omit_full_l2=False):
        l2 = root / "l2.csv"
        full_l2 = root / "full_l2.jsonl"
        tca = root / "tca.csv"
        cand = root / "candidates.csv"
        geom = root / "geometry.csv"
        weights = root / "weights.csv"
        port = root / "portfolio.csv"
        positions = root / "positions.csv"
        write_csv(l2, [{
            "symbol":"ADAUSDT", "event_time_ms":"1000", "local_receive_ns":"1005000000",
            "available_liquidity_usd":"50000", "ofi_score":"1.2", "micro_price":"0.22", "spread_bps":"4.5",
            "proxy_used":"False", "public_data_only":"True", "websocket_delta_used":"True", "rest_snapshot_used_for_initialization":"True",
        }])
        if not omit_full_l2:
            write_jsonl(full_l2, [{
                "symbol":"ADAUSDT", "event_time_ms":1000, "local_receive_ns":1005000000, "last_update_id":1,
                "bids":[[0.2199,1000],[0.2198,2000],[0.2197,3000]],
                "asks":[[0.2201,1000],[0.2202,2000],[0.2203,3000]],
                "proxy_used":False, "public_data_only":True,
            }])
        write_csv(tca, [{
            "symbol":"ADAUSDT", "bar_type":"dollar_imbalance", "expected_slippage_bps":"2.5",
            "tca_confidence_score":"1.0", "tca_event_time_ms":"1000", "proxy_used":"False",
        }])
        write_csv(cand, [{
            "symbol":"ADAUSDT", "bar_type":"dollar_imbalance", "median_natr_adaptive_percent":"0.5",
            "median_effective_risk_pct":"0.5", "natr_source_event_time_ms":"1000",
            "information_bar_geometry_candidate_passed":"True",
        }])
        geom_rows = []
        for i in range(1, 8):
            geom_rows.append({
                "symbol":"ADAUSDT", "bar_type":"dollar_imbalance", "bar_id":str(i),
                "start_time_ms":str(900 + i*10), "end_time_ms":str(910 + i*10), "duration_ms":"10",
                "trade_count":"10", "open":"0.22", "high":"0.225", "low":"0.219", "close":str(0.22 + i*0.001),
                "volume":"1000", "dollar_value":"220", "warmup_complete":"True", "natr_adaptive_percent":"0.5",
            })
        write_csv(geom, geom_rows)
        write_csv(weights, [{
            "symbol":"ADAUSDT", "bar_type":"dollar_imbalance", "weight_ofi":"2.0", "weight_fracdiff":"1.0",
            "weight_speed":"0.2", "weight_volatility_compression":"0.2", "bias":"1.0", "tau_base":"0.60",
            "gamma_natr":"0.1", "trigger_min_threshold":"0.70", "ttl_decay_lambda":"0.0001",
            "ttl_floor_threshold":"0.60", "learned_weight_version":"LW-v1", 
            "training_source":"REGRESSION_WALK_FORWARD_LEARNED", "created_event_time_ms":"999", "proxy_used":"False" if not static_weights else "False",
        }])
        if static_weights:
            # Replace with forbidden source while keeping schema valid.
            with weights.open() as f:
                rows = list(csv.DictReader(f))
            rows[0]["training_source"] = "STATIC_DEFAULT"
            write_csv(weights, rows)
        write_csv(port, [{
            "portfolio_id":"P1", "timestamp_ms":"1002", "nav_usd":"10000", "total_equity_usd":"10000",
            "available_margin_usd":"9000", "high_water_mark_usd":"10100", "global_risk_limit_pct":"5",
            "base_risk_pct":"1", "max_drawdown_limit_pct":"5", "max_allowed_leverage":"2", "proxy_used":"False",
        }])
        write_csv(positions, [{
            "portfolio_id":"P1", "symbol":"BTCUSDT", "side":"LONG", "notional_usd":"2000", "beta":"1.0",
            "maintenance_margin_usd":"100", "distance_to_stop_pct":"2", "event_time_ms":"1002", "proxy_used":"False",
        },{
            "portfolio_id":"P1", "symbol":"ETHUSDT", "side":"LONG", "notional_usd":"1000", "beta":"1.1",
            "maintenance_margin_usd":"70", "distance_to_stop_pct":"2", "event_time_ms":"1002", "proxy_used":"False",
        }])
        return l2, full_l2, tca, cand, geom, weights, port, positions

    def test_complete_sources_create_full_frozen_outputs(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            l2, full_l2, tca, cand, geom, weights, port, positions = self.make_sources(root)
            report = run_strict_alpha_portfolio_snapshot_builder(
                l2_path=l2, full_l2_depth_path=full_l2, tca_path=tca, candidate_path=cand,
                geometry_rows_path=geom, alpha_weights_path=weights, portfolio_operator_path=port,
                portfolio_positions_path=positions, alpha_output_dir=root/"alpha", portfolio_output_dir=root/"portfolio")
            self.assertTrue(report["r49_4_r1_passed"])
            with (root/"alpha"/"r49_alpha_trigger_snapshot.csv").open() as f:
                alpha_rows = list(csv.DictReader(f))
            self.assertEqual(len(alpha_rows), 1)
            payload = json.loads(alpha_rows[0]["immutable_payload"])
            self.assertIn("full_l2_depth_snapshot", payload["state_snapshot"])
            self.assertIn("full_information_bar_state", payload["state_snapshot"])
            self.assertEqual(alpha_rows[0]["static_alpha_weights_used"], "False")
            self.assertGreaterEqual(float(alpha_rows[0]["ttl_delta_ms_actual"]), 0.0)
            with (root/"portfolio"/"r49_portfolio_state.csv").open() as f:
                port_rows = list(csv.DictReader(f))
            self.assertEqual(len(port_rows), 1)
            self.assertNotEqual(port_rows[0]["portfolio_beta_computed"], "")

    def test_static_weights_blocked(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            l2, full_l2, tca, cand, geom, weights, port, positions = self.make_sources(root, static_weights=True)
            report = run_strict_alpha_portfolio_snapshot_builder(
                l2_path=l2, full_l2_depth_path=full_l2, tca_path=tca, candidate_path=cand,
                geometry_rows_path=geom, alpha_weights_path=weights, portfolio_operator_path=port,
                portfolio_positions_path=positions, alpha_output_dir=root/"alpha", portfolio_output_dir=root/"portfolio")
            self.assertFalse(report["r49_4_r1_passed"])
            self.assertTrue(any("STATIC_OR_DEFAULT_ALPHA_WEIGHTS_BLOCKED" in b for b in report["source_blockers"]))

    def test_full_l2_depth_required(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            l2, full_l2, tca, cand, geom, weights, port, positions = self.make_sources(root, omit_full_l2=True)
            report = run_strict_alpha_portfolio_snapshot_builder(
                l2_path=l2, full_l2_depth_path=full_l2, tca_path=tca, candidate_path=cand,
                geometry_rows_path=geom, alpha_weights_path=weights, portfolio_operator_path=port,
                portfolio_positions_path=positions, alpha_output_dir=root/"alpha", portfolio_output_dir=root/"portfolio")
            self.assertFalse(report["r49_4_r1_passed"])
            self.assertIn("full_l2_depth_snapshot", ";".join(report["source_blockers"]))

    def test_portfolio_positions_required_for_beta(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            l2, full_l2, tca, cand, geom, weights, port, positions = self.make_sources(root)
            positions.unlink()
            report = run_strict_alpha_portfolio_snapshot_builder(
                l2_path=l2, full_l2_depth_path=full_l2, tca_path=tca, candidate_path=cand,
                geometry_rows_path=geom, alpha_weights_path=weights, portfolio_operator_path=port,
                portfolio_positions_path=positions, alpha_output_dir=root/"alpha", portfolio_output_dir=root/"portfolio")
            self.assertFalse(report["r49_4_r1_passed"])
            self.assertIn("portfolio_positions", ";".join(report["source_blockers"]))

    def test_signal_expires_with_real_ttl_delta(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            l2, full_l2, tca, cand, geom, weights, port, positions = self.make_sources(root)
            # increase receive time to force TTL expiry
            with l2.open() as f:
                rows = list(csv.DictReader(f))
            rows[0]["local_receive_ns"] = "100000000000"
            write_csv(l2, rows)
            report = run_strict_alpha_portfolio_snapshot_builder(
                l2_path=l2, full_l2_depth_path=full_l2, tca_path=tca, candidate_path=cand,
                geometry_rows_path=geom, alpha_weights_path=weights, portfolio_operator_path=port,
                portfolio_positions_path=positions, alpha_output_dir=root/"alpha", portfolio_output_dir=root/"portfolio")
            self.assertFalse(report["r49_4_r1_passed"])
            with (root/"alpha"/"r49_4_r1_alpha_signal_decay_review.csv").open() as f:
                feats = list(csv.DictReader(f))
            self.assertEqual(feats[0]["fixed_ttl_shortcut_used"], "False")
            self.assertEqual(feats[0]["signal_expired"], "True")

    def test_frozen_payload_blocks_mutation(self):
        p = StrictAlphaTriggerPayload(
            trigger_id="A", timestamp_ms=1, processing_event_time_ms=1, ttl_delta_ms_actual=0,
            alpha_score_raw=1.0, probability_edge=0.9, signal_direction="LONG", ttl_decay_lambda=0.1,
            alpha_after_ttl_actual=0.9, trigger_threshold=0.7, state_snapshot={}, source_hash_bundle_sha256="x"
        ).sealed()
        with self.assertRaises(FrozenInstanceError):
            p.trigger_id = "B"

    def test_no_runtime_or_order_flags(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            l2, full_l2, tca, cand, geom, weights, port, positions = self.make_sources(root)
            report = run_strict_alpha_portfolio_snapshot_builder(
                l2_path=l2, full_l2_depth_path=full_l2, tca_path=tca, candidate_path=cand,
                geometry_rows_path=geom, alpha_weights_path=weights, portfolio_operator_path=port,
                portfolio_positions_path=positions, alpha_output_dir=root/"alpha", portfolio_output_dir=root/"portfolio")
            self.assertFalse(report["private_endpoint_used"])
            self.assertFalse(report["order_endpoint_used"])
            self.assertFalse(report["paper_order_created"])
            self.assertFalse(report["runtime_parameters_published"])

    def test_templates_are_created_when_blocked(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            report = run_strict_alpha_portfolio_snapshot_builder(
                l2_path=root/"missing.csv", full_l2_depth_path=root/"missing.jsonl", tca_path=root/"missing_tca.csv",
                candidate_path=root/"missing_cand.csv", geometry_rows_path=root/"missing_geom.csv", alpha_weights_path=root/"weights.csv",
                portfolio_operator_path=root/"portfolio.csv", portfolio_positions_path=root/"positions.csv",
                alpha_output_dir=root/"alpha", portfolio_output_dir=root/"portfolio")
            self.assertFalse(report["r49_4_r1_passed"])
            self.assertTrue((root/"alpha"/"r49_alpha_weight_matrix_TEMPLATE.csv").exists())
            self.assertTrue((root/"portfolio"/"r49_portfolio_positions_TEMPLATE.csv").exists())

if __name__ == "__main__":
    unittest.main()
