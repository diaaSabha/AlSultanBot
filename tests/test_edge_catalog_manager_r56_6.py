import csv
import json
import tempfile
import unittest
from pathlib import Path

from research.edge_catalog_manager_r56_6 import (
    EDGE_1_SIGNAL_POLICY,
    EDGE_2_CATALOG,
    PORTFOLIO_MANIFEST,
    CORRELATION_MATRIX,
    TTL_LEDGER,
    SIGNAL_POLICY_DIR,
    REPORT_PATH,
    compute_kelly_from_avg_net_r,
    run_edge_catalog_manager,
)


def write_json(path: Path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload), encoding="utf-8")


def write_csv(path: Path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


class EdgeCatalogManagerR566Tests(unittest.TestCase):
    def make_root(self):
        root = Path(tempfile.mkdtemp())
        write_json(root / EDGE_1_SIGNAL_POLICY, {
            "edge_id": "EDGE_1_R55_VOLATILE_TRANSITION_FUNDING_EXTREME_SHORT",
            "direction": "SHORT",
            "mechanism": "LIQUIDATION_CASCADE",
            "family": "VOLATILE_TRANSITION_FUNDING_EXTREME_SHORT",
            "oos_win_rate": 0.52406417,
            "oos_avg_net_r": 0.02912672,
            "oos_profit_factor": 1.05245987,
            "oos_sample_count": 187,
        })
        write_csv(root / EDGE_2_CATALOG, [{
            "candidate_id": "R56_C_00999_SHORT",
            "features_used": json.dumps(["adx_14", "atr_pct", "bybit_funding_z"]),
            "bucket_ids": json.dumps(["ADX_MEDIUM", "ATR_HIGH", "FUNDING_HIGH_LONG"]),
            "direction": "SHORT",
            "mechanism_hint": "FUNDING_RATE_REVERSION",
            "rule_hash": "sha256:abc",
            "oos_passed": "True",
            "oos_win_rate": "0.549",
            "oos_avg_net_r": "0.1007",
            "oos_profit_factor": "1.25",
            "oos_sample_count": "328",
        }])
        return root

    def test_loads_edge1_and_edge2_into_single_portfolio(self):
        root = self.make_root()
        report = run_edge_catalog_manager(root, overwrite_output=True)
        self.assertTrue(report["r56_6_passed"])
        manifest = json.loads((root / PORTFOLIO_MANIFEST).read_text(encoding="utf-8"))
        self.assertEqual(manifest["edge_count"], 2)
        ids = {e["edge_id"] for e in manifest["edges"]}
        self.assertIn("EDGE_1_R55_VOLATILE_TRANSITION_FUNDING_EXTREME_SHORT", ids)
        self.assertIn("EDGE_2_R56_ADX_ATR_FUNDING_HIGH_SHORT", ids)

    def test_edge1_standard_edge2_strict_monitoring(self):
        root = self.make_root()
        run_edge_catalog_manager(root, overwrite_output=True)
        manifest = json.loads((root / PORTFOLIO_MANIFEST).read_text(encoding="utf-8"))
        tiers = {e["edge_id"]: e["monitoring_tier"] for e in manifest["edges"]}
        self.assertEqual(tiers["EDGE_1_R55_VOLATILE_TRANSITION_FUNDING_EXTREME_SHORT"], "STANDARD")
        self.assertEqual(tiers["EDGE_2_R56_ADX_ATR_FUNDING_HIGH_SHORT"], "STRICT")

    def test_correlation_defaults_to_short_short_estimate(self):
        root = self.make_root()
        run_edge_catalog_manager(root, overwrite_output=True)
        rows = list(csv.DictReader((root / CORRELATION_MATRIX).open(encoding="utf-8")))
        pair = [r for r in rows if r["edge_a"] != r["edge_b"]][0]
        self.assertEqual(float(pair["estimated_rho"]), 0.3)
        self.assertEqual(pair["concurrent_trading_allowed"], "True")

    def test_quarter_kelly_review_only(self):
        self.assertGreater(compute_kelly_from_avg_net_r(0.549, 0.1007), 0)
        root = self.make_root()
        run_edge_catalog_manager(root, overwrite_output=True)
        manifest = json.loads((root / PORTFOLIO_MANIFEST).read_text(encoding="utf-8"))
        for edge in manifest["edges"]:
            self.assertIn("quarter_kelly_fraction", edge)
            self.assertGreaterEqual(edge["quarter_kelly_fraction"], 0)

    def test_ttl_enrollment_created_for_each_edge(self):
        root = self.make_root()
        run_edge_catalog_manager(root, overwrite_output=True)
        rows = list(csv.DictReader((root / TTL_LEDGER).open(encoding="utf-8")))
        self.assertEqual(len(rows), 2)
        strict = [r for r in rows if r["monitoring_tier"] == "STRICT"][0]
        self.assertEqual(strict["breach_threshold"], "0.4")

    def test_signal_policies_written_for_each_edge(self):
        root = self.make_root()
        run_edge_catalog_manager(root, overwrite_output=True)
        policies = sorted((root / SIGNAL_POLICY_DIR).glob("*.json"))
        self.assertEqual(len(policies), 2)
        for p in policies:
            payload = json.loads(p.read_text(encoding="utf-8"))
            self.assertFalse(payload["activation_created"])
            self.assertFalse(payload["paper_start_allowed"])

    def test_no_activation_safety_flags(self):
        root = self.make_root()
        report = run_edge_catalog_manager(root, overwrite_output=True)
        self.assertFalse(report["paper_start_allowed"])
        self.assertFalse(report["real_order_request_created"])
        self.assertFalse(report["live_trading"])
        self.assertFalse(report["kelly_runtime_activated"])

    def test_blocks_if_edge1_missing(self):
        root = self.make_root()
        (root / EDGE_1_SIGNAL_POLICY).unlink()
        report = run_edge_catalog_manager(root, overwrite_output=True)
        self.assertFalse(report["r56_6_passed"])
        self.assertIn("EDGE_1_R55_SIGNAL_POLICY_MISSING", report["blocker_summary"])


if __name__ == "__main__":
    unittest.main()
