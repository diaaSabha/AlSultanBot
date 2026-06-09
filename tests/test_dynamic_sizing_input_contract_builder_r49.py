import csv
import json
import tempfile
import unittest
from pathlib import Path
from dataclasses import FrozenInstanceError

from research.dynamic_sizing_input_contract_builder_r49 import (
    SizingInputContractV1,
    available_risk_capacity_usd,
    input_quality_ratio,
    run_builder,
    VERSION,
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


def read_rows(path: Path):
    with path.open("r", newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))

class DynamicSizingInputContractBuilderTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.alpha = self.root / "alpha.csv"
        self.portfolio = self.root / "portfolio.csv"
        self.candidates = self.root / "candidates.csv"
        self.l2 = self.root / "l2.csv"
        self.tca = self.root / "tca.csv"
        self.open_positions = self.root / "open_positions.csv"
        self.out = self.root / "out"
        now = 1_700_000_000_000
        write_csv(self.alpha, [{
            "alpha_trigger_id": "ALPHA-ADA-1",
            "symbol": "ADAUSDT",
            "bar_type": "dollar_imbalance",
            "alpha_score": "0.82",
            "alpha_event_time_ms": str(now + 5),
            "decision_price": "0.2189",
        }])
        write_csv(self.portfolio, [{
            "portfolio_id": "PORT-REVIEW-1",
            "nav_usd": "100000",
            "available_margin_usd": "40000",
            "global_risk_limit_pct": "5.0",
            "open_risk_usd": "1200",
            "portfolio_event_time_ms": str(now + 10),
        }])
        write_csv(self.candidates, [{
            "symbol": "ADAUSDT",
            "bar_type": "dollar_imbalance",
            "median_natr_adaptive_percent": "0.5188",
            "median_effective_risk_pct": "0.5188",
        }])
        write_csv(self.l2, [{
            "symbol": "ADAUSDT",
            "event_time_ms": str(now),
            "local_receive_ns": str((now * 1_000_000) + 1),
            "available_liquidity_usd": "28372.87",
            "ofi_score": "0.12",
            "micro_price": "0.21897",
            "spread_bps": "4.56",
            "proxy_used": "False",
        }])
        write_csv(self.tca, [{
            "symbol": "ADAUSDT",
            "bar_type": "dollar_imbalance",
            "expected_slippage_bps": "2.8",
            "tca_confidence_score": "1.0",
            "proxy_used": "False",
        }])
        write_csv(self.open_positions, [{
            "symbol": "BTCUSDT",
            "open_size_usd": "10000",
            "distance_to_stop_pct": "2.0",
        }])

    def tearDown(self):
        self.tmp.cleanup()

    def run_default(self, **kwargs):
        return run_builder(
            alpha_input=self.alpha,
            portfolio_input=self.portfolio,
            open_positions_input=self.open_positions,
            candidate_input=self.candidates,
            l2_input=self.l2,
            tca_input=self.tca,
            output_dir=self.out,
            overwrite=True,
            **kwargs,
        )

    def test_immutable_contract_rejects_mutation_and_seal_verifies(self):
        c = SizingInputContractV1(
            contract_id="C1", contract_version="SizingInputContract_v1", created_at_ns=1,
            alpha_trigger_id="A", portfolio_id="P", symbol="ADAUSDT", bar_type="dollar_imbalance",
            alpha_score=0.8, decision_price=1.0, micro_price=1.0, nav_usd=1000,
            available_margin_usd=500, global_risk_limit_pct=5, open_risk_usd=10,
            available_risk_capacity_usd=40, l2_available_liquidity_usd=10000, ofi_score=0.1,
            spread_bps=1, expected_slippage_bps=2, tca_confidence_score=1,
            natr_percent=0.5, effective_risk_pct=0.5, market_event_time_ms=1,
            alpha_event_time_ms=1, portfolio_event_time_ms=1, delta_t_sync_ms=0,
            max_sync_lag_ms=20, input_quality_ratio=0.8, minimum_iqr_threshold=0.1,
            source_hashes={"x":"y"}, risk_capacity_passed=True, sync_guard_passed=True,
            iqr_gate_passed=True, proxy_used=False,
        ).with_seal()
        self.assertTrue(c.verify_seal())
        with self.assertRaises(FrozenInstanceError):
            c.alpha_score = 1.0

    def test_math_available_risk_capacity_and_iqr(self):
        self.assertAlmostEqual(available_risk_capacity_usd(100000, 5.0, 1200), 3800.0)
        self.assertGreater(input_quality_ratio(0.8, 2.8, 0.5), 0.1)

    def test_valid_sources_create_sealed_dynamic_sizing_input(self):
        rep = self.run_default(progress=False)
        self.assertTrue(rep["r49_3_passed"])
        self.assertEqual(rep["contract_count"], 1)
        self.assertFalse(rep["runtime_parameters_published"])
        self.assertFalse(rep["paper_order_created"])
        rows = read_rows(self.out / "r49_dynamic_sizing_input.csv")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["contract_version"], "SizingInputContract_v1")
        self.assertEqual(rows[0]["proxy_used"], "False")
        self.assertTrue(rows[0]["seal_hash_sha256"])

    def test_stale_data_rejects_contract(self):
        rows = read_rows(self.alpha)
        rows[0]["alpha_event_time_ms"] = "1700001000000"
        write_csv(self.alpha, rows)
        rep = self.run_default(progress=False)
        self.assertFalse(rep["r49_3_passed"])
        gates = read_rows(self.out / "r49_3_rejection_gates.csv")
        self.assertIn("STALE_OR_DESYNCED_DATA", gates[0]["rejection_reasons"])

    def test_risk_saturated_portfolio_rejects_contract(self):
        rows = read_rows(self.portfolio)
        rows[0]["open_risk_usd"] = "100000"
        write_csv(self.portfolio, rows)
        # Remove position ledger so portfolio open_risk_usd is authoritative in this test.
        self.open_positions.unlink()
        rep = self.run_default(progress=False)
        self.assertFalse(rep["r49_3_passed"])
        gates = read_rows(self.out / "r49_3_rejection_gates.csv")
        self.assertIn("RISK_SATURATED_OR_INVALID_PORTFOLIO_CAPACITY", gates[0]["rejection_reasons"])

    def test_iqr_below_threshold_rejects_contract(self):
        rows = read_rows(self.alpha)
        rows[0]["alpha_score"] = "0.0001"
        write_csv(self.alpha, rows)
        rep = self.run_default(progress=False)
        self.assertFalse(rep["r49_3_passed"])
        gates = read_rows(self.out / "r49_3_rejection_gates.csv")
        self.assertIn("INPUT_QUALITY_RATIO_BELOW_THRESHOLD", gates[0]["rejection_reasons"])

    def test_missing_required_source_blocks_no_proxy_pass(self):
        self.alpha.unlink()
        rep = self.run_default(progress=False)
        self.assertFalse(rep["r49_3_passed"])
        self.assertEqual(rep["required_source_failure_count"], 1)
        self.assertEqual(rep["proxy_used_count"], 0)
        self.assertIn("BLOCKED_REQUIRED_SOURCE_ARTIFACTS", rep["r49_3_decision"])

    def test_proxy_source_rejected(self):
        rows = read_rows(self.l2)
        rows[0]["proxy_used"] = "True"
        write_csv(self.l2, rows)
        rep = self.run_default(progress=False)
        self.assertFalse(rep["r49_3_passed"])
        gates = read_rows(self.out / "r49_3_rejection_gates.csv")
        self.assertIn("PROXY_SOURCE_USED", gates[0]["rejection_reasons"])


if __name__ == "__main__":
    unittest.main()
