import csv
import json
import tempfile
import unittest
from pathlib import Path

from dataclasses import FrozenInstanceError

from research.dynamic_sizing_input_contract_builder_r49_r1 import (
    SizingInputContractV1,
    run_builder,
    try_mutate_contract_for_audit,
)


def write_csv(path: Path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = []
    seen = set()
    for row in rows:
        for key in row:
            if key not in seen:
                fieldnames.append(key)
                seen.add(key)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def read_rows(path: Path):
    with path.open("r", newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


class DynamicSizingTimestampHardeningTests(unittest.TestCase):
    def make_sources(self, root: Path, *, tca_time="100007", natr_time="100010", include_tca_time=True, include_natr_time=True, l2_proxy="False", tca_proxy="False", nav="10000", open_risk="100", alpha_score="1.0"):
        alpha = root / "alpha.csv"
        portfolio = root / "portfolio.csv"
        candidate = root / "candidate.csv"
        l2 = root / "l2.csv"
        tca = root / "tca.csv"
        open_positions = root / "missing_optional_open_positions.csv"
        write_csv(alpha, [{
            "alpha_trigger_id": "ALPHA-1",
            "symbol": "ADAUSDT",
            "bar_type": "dollar_imbalance",
            "alpha_score": alpha_score,
            "alpha_event_time_ms": "100000",
            "decision_price": "0.22",
        }])
        write_csv(portfolio, [{
            "portfolio_id": "PORT-1",
            "nav_usd": nav,
            "available_margin_usd": "9000",
            "global_risk_limit_pct": "5.0",
            "open_risk_usd": open_risk,
            "portfolio_event_time_ms": "100005",
        }])
        candidate_row = {
            "symbol": "ADAUSDT",
            "bar_type": "dollar_imbalance",
            "median_natr_adaptive_percent": "0.50",
            "median_effective_risk_pct": "0.50",
        }
        if include_natr_time:
            candidate_row["natr_source_event_time_ms"] = natr_time
        write_csv(candidate, [candidate_row])
        write_csv(l2, [{
            "symbol": "ADAUSDT",
            "event_time_ms": "100003",
            "local_receive_ns": "100003000000",
            "available_liquidity_usd": "30000",
            "ofi_score": "0.10",
            "micro_price": "0.2201",
            "spread_bps": "4.0",
            "proxy_used": l2_proxy,
        }])
        tca_row = {
            "symbol": "ADAUSDT",
            "bar_type": "dollar_imbalance",
            "expected_slippage_bps": "3.0",
            "tca_confidence_score": "1.0",
            "proxy_used": tca_proxy,
        }
        if include_tca_time:
            tca_row["tca_event_time_ms"] = tca_time
        write_csv(tca, [tca_row])
        return alpha, portfolio, open_positions, candidate, l2, tca

    def run_with_sources(self, root: Path, **kwargs):
        alpha, portfolio, open_positions, candidate, l2, tca = self.make_sources(root, **kwargs)
        return run_builder(
            alpha_input=alpha,
            portfolio_input=portfolio,
            open_positions_input=open_positions,
            candidate_input=candidate,
            l2_input=l2,
            tca_input=tca,
            output_dir=root / "out",
            overwrite=True,
            max_sync_lag_ms=20.0,
            minimum_iqr_threshold=0.10,
        )

    def test_accepts_only_when_all_five_source_timestamps_are_coherent(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            report = self.run_with_sources(root)
            self.assertTrue(report["r49_3_r1_passed"])
            rows = read_rows(root / "out" / "r49_dynamic_sizing_input.csv")
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["sync_source_count"], "5")
            self.assertEqual(rows[0]["sync_covered_all_required_sources"], "True")
            self.assertEqual(rows[0]["tca_event_time_ms"], "100007")
            self.assertEqual(rows[0]["natr_source_event_time_ms"], "100010")
            self.assertIn("seal_hash_sha256", rows[0])
            payload = json.loads(rows[0]["immutable_payload"])
            self.assertEqual(payload["tca_event_time_ms"], 100007)
            self.assertEqual(payload["natr_source_event_time_ms"], 100010)

    def test_rejects_missing_tca_timestamp_schema(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            report = self.run_with_sources(root, include_tca_time=False)
            self.assertFalse(report["r49_3_r1_passed"])
            self.assertGreater(report["schema_failure_count"], 0)
            self.assertIn("tca_event_time_ms", ";".join(report["source_blockers"]))

    def test_rejects_missing_natr_source_timestamp_schema(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            report = self.run_with_sources(root, include_natr_time=False)
            self.assertFalse(report["r49_3_r1_passed"])
            self.assertGreater(report["schema_failure_count"], 0)
            self.assertIn("natr_source_event_time_ms", ";".join(report["source_blockers"]))

    def test_rejects_stale_tca_timestamp_even_when_schema_valid(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            report = self.run_with_sources(root, tca_time="100100")
            self.assertFalse(report["r49_3_r1_passed"])
            gates = read_rows(root / "out" / "r49_3_r1_rejection_gates.csv")
            self.assertIn("CONTRACT_REJECTED_STALE_OR_DESYNCED_SOURCE", gates[0]["rejection_reasons"])
            self.assertEqual(gates[0]["sync_source_count"], "5")

    def test_rejects_stale_natr_timestamp_even_when_schema_valid(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            report = self.run_with_sources(root, natr_time="99900")
            self.assertFalse(report["r49_3_r1_passed"])
            gates = read_rows(root / "out" / "r49_3_r1_rejection_gates.csv")
            self.assertIn("CONTRACT_REJECTED_STALE_OR_DESYNCED_SOURCE", gates[0]["rejection_reasons"])

    def test_rejects_proxy_sources(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            report = self.run_with_sources(root, tca_proxy="True")
            self.assertFalse(report["r49_3_r1_passed"])
            gates = read_rows(root / "out" / "r49_3_r1_rejection_gates.csv")
            self.assertIn("PROXY_SOURCE_USED", gates[0]["rejection_reasons"])

    def test_rejects_risk_saturated_portfolio(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            report = self.run_with_sources(root, nav="10000", open_risk="700")
            self.assertFalse(report["r49_3_r1_passed"])
            gates = read_rows(root / "out" / "r49_3_r1_rejection_gates.csv")
            self.assertIn("RISK_SATURATED_OR_INVALID_PORTFOLIO_CAPACITY", gates[0]["rejection_reasons"])

    def test_immutable_contract_cannot_be_mutated(self):
        c = SizingInputContractV1(
            contract_id="x", contract_version="v", created_at_ns=1, alpha_trigger_id="a", portfolio_id="p",
            symbol="ADAUSDT", bar_type="dollar_imbalance", alpha_score=1.0, decision_price=1.0, micro_price=1.0,
            nav_usd=10000, available_margin_usd=9000, global_risk_limit_pct=5.0, open_risk_usd=0,
            available_risk_capacity_usd=500, l2_available_liquidity_usd=1000, ofi_score=0.1, spread_bps=1.0,
            expected_slippage_bps=1.0, tca_confidence_score=1.0, natr_percent=0.5, effective_risk_pct=0.5,
            market_event_time_ms=1, alpha_event_time_ms=1, portfolio_event_time_ms=1, tca_event_time_ms=1,
            natr_source_event_time_ms=1, delta_t_sync_ms=0.0, sync_source_count=5, sync_covered_all_required_sources=True,
            max_sync_lag_ms=20.0, input_quality_ratio=1.0, minimum_iqr_threshold=0.1, source_hashes={},
            risk_capacity_passed=True, sync_guard_passed=True, iqr_gate_passed=True, proxy_used=False,
        ).with_seal()
        self.assertTrue(c.verify_seal())
        self.assertTrue(try_mutate_contract_for_audit(c))
        with self.assertRaises(FrozenInstanceError):
            c.alpha_score = 2.0  # type: ignore[misc]


if __name__ == "__main__":
    unittest.main()
