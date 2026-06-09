import csv
import json
import tempfile
import unittest
from pathlib import Path

from research.institutional_tca_cost_model_builder_r49 import (
    TCAConfig,
    delay_cost_long_bps,
    execution_slippage_long_bps,
    implementation_shortfall_long_bps,
    run_institutional_tca_cost_model_builder,
    square_root_market_impact_bps,
)


def write_csv(path: Path, rows, fieldnames=None):
    path.parent.mkdir(parents=True, exist_ok=True)
    if fieldnames is None:
        fieldnames = list(rows[0].keys()) if rows else []
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


class R49InstitutionalTCATests(unittest.TestCase):
    def make_sources(self, root: Path, include_fills: bool = False):
        candidates = root / "candidates.csv"
        l2 = root / "l2.csv"
        tape = root / "tape.csv"
        fills = root / "fills.csv"
        write_csv(candidates, [
            {"symbol": "ADAUSDT", "bar_type": "dollar_imbalance", "median_natr_adaptive_percent": "0.50", "median_effective_risk_pct": "0.50"},
            {"symbol": "LINKUSDT", "bar_type": "volume_imbalance", "median_natr_adaptive_percent": "0.42", "median_effective_risk_pct": "0.42"},
        ])
        write_csv(l2, [
            {"symbol": "ADAUSDT", "snapshot_sequence": "1", "available_liquidity_usd": "25000", "ofi_score": "0.10", "spread_bps": "4.5", "micro_price": "0.22", "proxy_used": "False"},
            {"symbol": "LINKUSDT", "snapshot_sequence": "1", "available_liquidity_usd": "40000", "ofi_score": "-0.20", "spread_bps": "1.2", "micro_price": "8.60", "proxy_used": "False"},
        ])
        rows = []
        for i in range(120):
            rows.append({"symbol": "ADAUSDT", "timestamp_ms": str(1000000 + i * 1000), "price": "0.22", "quantity": "1000"})
            rows.append({"symbol": "LINKUSDT", "timestamp_ms": str(1000000 + i * 1000), "price": "8.6", "quantity": "100"})
        write_csv(tape, rows)
        if include_fills:
            write_csv(fills, [
                {"symbol": "ADAUSDT", "bar_type": "dollar_imbalance", "order_id": "R1", "side": "BUY", "decision_price": "0.2200", "arrival_price": "0.2201", "requested_quantity": "10000", "fill_quantity": "6000", "fill_price": "0.2202", "fee_bps": "10"},
                {"symbol": "ADAUSDT", "bar_type": "dollar_imbalance", "order_id": "R1", "side": "BUY", "decision_price": "0.2200", "arrival_price": "0.2201", "requested_quantity": "10000", "fill_quantity": "4000", "fill_price": "0.2203", "fee_bps": "10"},
            ])
        return candidates, l2, tape, fills

    def test_square_root_market_impact_formula(self):
        result = square_root_market_impact_bps(1.2, 80.0, 10_000.0, 1_000_000.0)
        self.assertAlmostEqual(result, 1.2 * 80.0 * (0.01 ** 0.5))

    def test_implementation_shortfall_decomposition_identity(self):
        fills = [
            {"fill_quantity": "5", "fill_price": "101"},
            {"fill_quantity": "5", "fill_price": "102"},
        ]
        is_bps = implementation_shortfall_long_bps(fills, 10, 100)
        delay = delay_cost_long_bps(10, 100, 100.5)
        slippage = execution_slippage_long_bps(fills, 10, 100, 100.5)
        self.assertAlmostEqual(delay + slippage, is_bps)
        self.assertAlmostEqual(is_bps, 150.0)

    def test_missing_l2_blocks_without_proxy_pass(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            candidates, l2, tape, fills = self.make_sources(root)
            l2.unlink()
            report = run_institutional_tca_cost_model_builder(candidates, l2, tape, fills, root / "out")
            self.assertFalse(report["r49_2_pre_trade_passed"])
            self.assertEqual(report["r49_2_decision"], "INSTITUTIONAL_TCA_BLOCKED_REQUIRED_SOURCE_ARTIFACTS_NO_PROXY_PASS")
            self.assertEqual(report["proxy_used_count"], 0)

    def test_pretrade_cost_model_ready_without_fills_but_full_tca_blocked(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            candidates, l2, tape, fills = self.make_sources(root, include_fills=False)
            report = run_institutional_tca_cost_model_builder(candidates, l2, tape, fills, root / "out")
            self.assertTrue(report["r49_2_pre_trade_passed"])
            self.assertFalse(report["r49_2_full_tca_passed"])
            self.assertIn("POST_TRADE_CALIBRATION_BLOCKED", report["r49_2_decision"])
            cost_model = root / "out" / "r49_tca_cost_model.csv"
            self.assertTrue(cost_model.exists())
            with cost_model.open("r", encoding="utf-8") as f:
                rows = list(csv.DictReader(f))
            self.assertGreater(len(rows), 0)
            self.assertEqual(rows[0]["proxy_used"], "False")

    def test_full_tca_with_fills_creates_is_and_calibration(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            candidates, l2, tape, fills = self.make_sources(root, include_fills=True)
            report = run_institutional_tca_cost_model_builder(candidates, l2, tape, fills, root / "out")
            self.assertTrue(report["r49_2_pre_trade_passed"])
            self.assertTrue(report["r49_2_full_tca_passed"])
            self.assertGreater(report["posttrade_decomposition_row_count"], 0)
            self.assertGreater(report["adaptive_calibration_row_count"], 0)
            state = json.loads((root / "out" / "r49_2_tca_calibration_state_review.json").read_text())
            self.assertTrue(state["adaptive_calibration_executed"])
            self.assertFalse(state["runtime_publish_allowed"])

    def test_safety_flags_hold(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            candidates, l2, tape, fills = self.make_sources(root)
            report = run_institutional_tca_cost_model_builder(candidates, l2, tape, fills, root / "out")
            self.assertFalse(report["private_endpoint_used"])
            self.assertFalse(report["order_endpoint_used"])
            self.assertFalse(report["paper_order_created"])
            self.assertFalse(report["real_order_created"])
            self.assertFalse(report["runtime_parameters_published"])

    def test_contract_audit_records_missing_post_trade_for_full(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            candidates, l2, tape, fills = self.make_sources(root)
            report = run_institutional_tca_cost_model_builder(candidates, l2, tape, fills, root / "out")
            audit = list(csv.DictReader((root / "out" / "r49_2_tca_contract_audit.csv").open()))
            post_trade = [r for r in audit if r["check_name"] == "post_trade_fills_present_for_full_tca"][0]
            self.assertEqual(post_trade["passed"], "False")
            self.assertFalse(report["r49_2_full_tca_passed"])


if __name__ == "__main__":
    unittest.main()
