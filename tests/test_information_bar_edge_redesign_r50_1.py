import asyncio
import csv
import json
import tempfile
import unittest
from pathlib import Path

from research.information_bar_edge_redesign_r50_1 import (
    COST_DRAG_PREFILTER_GATE_PERCENT,
    DEFAULT_OUTPUT_DIR,
    EXPECTED_CANDIDATE_COUNT,
    run_information_bar_edge_redesign,
)

CANDIDATES = [
    ("ADAUSDT", "dollar_imbalance", 1),
    ("ADAUSDT", "volume_imbalance", 2),
    ("ADAUSDT", "tick_imbalance", 3),
    ("LINKUSDT", "volume_imbalance", 4),
    ("LINKUSDT", "dollar_imbalance", 5),
]


def write_csv(path, rows, fieldnames):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        for row in rows:
            w.writerow(row)


def build_fixture(root: Path, high_slippage: bool = False, missing_candidate: bool = False):
    cand_rows = []
    for sym, bt, rank in CANDIDATES[:4 if missing_candidate else 5]:
        cand_rows.append({
            "symbol": sym,
            "bar_type": bt,
            "candidate_rank": rank,
            "information_bar_geometry_candidate_passed": True,
            "tca_expected_cost_bps_review_only": 3.0,
        })
    cand_path = root / "candidates.csv"
    write_csv(cand_path, cand_rows, ["symbol", "bar_type", "candidate_rank", "information_bar_geometry_candidate_passed", "tca_expected_cost_bps_review_only"])

    # Primary source intentionally lacks ADA/LINK to exercise lineage resolver.
    primary = root / "primary.csv"
    write_csv(primary, [{
        "symbol": "BTCUSDT", "bar_type": "dollar_imbalance", "bar_id": 1, "start_time_ms": 1, "end_time_ms": 2,
        "open": 100, "high": 101, "low": 99, "close": 100.5, "trade_count": 10, "volume": 1,
        "dollar_value": 100, "signed_dollar_imbalance": 10, "signed_volume_imbalance": 1,
        "signed_tick_imbalance": 1, "event_clock_valid": True,
    }], ["symbol", "bar_type", "bar_id", "start_time_ms", "end_time_ms", "open", "high", "low", "close", "trade_count", "volume", "dollar_value", "signed_dollar_imbalance", "signed_volume_imbalance", "signed_tick_imbalance", "event_clock_valid"])

    rows = []
    for sym, bt, _rank in CANDIDATES:
        price = 100.0 if sym == "ADAUSDT" else 200.0
        for i in range(80):
            # Alternating but mostly aligned trend to create deterministic feature values.
            drift = 0.08 if i % 18 < 12 else -0.03
            price = max(1.0, price + drift)
            signed = 220.0 if drift > 0 else -160.0
            rows.append({
                "symbol": sym,
                "bar_type": bt,
                "bar_id": i,
                "start_time_ms": 1000 + i * 10,
                "end_time_ms": 1000 + i * 10 + 9,
                "duration_ms": 10,
                "trade_count": 100,
                "open": round(price - drift, 8),
                "high": round(price + 0.30, 8),
                "low": round(price - 0.30, 8),
                "close": round(price, 8),
                "volume": 1000.0,
                "dollar_value": 100000.0,
                "signed_dollar_imbalance": signed * 100,
                "signed_volume_imbalance": signed,
                "signed_tick_imbalance": 30 if drift > 0 else -30,
                "event_clock_valid": True,
                "warmup_complete": True,
                "shock_flag": False,
                "natr_adaptive_percent": 0.45,
            })
    event_path = root / "r9_rows.csv"
    fields = ["symbol", "bar_type", "bar_id", "start_time_ms", "end_time_ms", "duration_ms", "trade_count", "open", "high", "low", "close", "volume", "dollar_value", "signed_dollar_imbalance", "signed_volume_imbalance", "signed_tick_imbalance", "event_clock_valid", "warmup_complete", "shock_flag", "natr_adaptive_percent"]
    write_csv(event_path, rows, fields)

    tca_path = root / "tca.csv"
    tca_rows = [{"symbol": sym, "ema_slippage_bps": 500.0 if high_slippage else 2.0} for sym in {c[0] for c in CANDIDATES}]
    write_csv(tca_path, tca_rows, ["symbol", "ema_slippage_bps"])
    return cand_path, primary, event_path, tca_path


class R501EdgeRedesignTests(unittest.TestCase):
    def run_fixture(self, high_slippage=False, missing_candidate=False):
        tmp = tempfile.TemporaryDirectory()
        root = Path(tmp.name)
        cand, primary, events, tca = build_fixture(root, high_slippage=high_slippage, missing_candidate=missing_candidate)
        out = root / "out"
        report = asyncio.run(run_information_bar_edge_redesign(
            candidates_path=cand,
            configured_event_bar_path=primary,
            r9_geometry_rows_path=events,
            strict_tca_path=tca,
            r49_tca_path=root / "missing_tca.csv",
            r50_report_path=root / "missing_r50.json",
            output_dir=out,
            progress=False,
        ))
        return tmp, root, out, report

    def test_outputs_are_created_and_safety_locked(self):
        tmp, root, out, report = self.run_fixture()
        self.addCleanup(tmp.cleanup)
        self.assertTrue((out / "r50_1_information_bar_edge_redesign_report.json").exists())
        self.assertTrue((out / "r50_1_candidate_redesign_survival_summary.csv").exists())
        self.assertFalse(report["network_used"])
        self.assertFalse(report["order_intent_created"])
        self.assertFalse(report["paper_trading_started"])
        self.assertTrue(report["maker_only_simulation"])
        self.assertFalse(report["real_maker_order_created"])

    def test_source_lineage_fallback_used_when_primary_lacks_pairs(self):
        tmp, root, out, report = self.run_fixture()
        self.addCleanup(tmp.cleanup)
        self.assertEqual(report["selected_source_name"], "r9_geometry_rows_candidate_lineage")
        self.assertTrue(report["source_fallback_used"])
        self.assertEqual(report["candidates_loaded"], EXPECTED_CANDIDATE_COUNT)

    def test_no_tuning_leak_flags(self):
        tmp, root, out, report = self.run_fixture()
        self.addCleanup(tmp.cleanup)
        self.assertFalse(report["grid_search_allowed"])
        self.assertFalse(report["threshold_tuning_allowed"])
        self.assertFalse(report["parameter_tuning_used"])
        self.assertEqual(report["expanded_candidate_count"], 0)

    def test_maker_trade_fields_when_trades_exist(self):
        tmp, root, out, report = self.run_fixture()
        self.addCleanup(tmp.cleanup)
        with (out / "r50_1_redesigned_alpha_replay_trades.csv").open(newline="", encoding="utf-8") as f:
            trades = list(csv.DictReader(f))
        if trades:
            self.assertEqual(trades[0]["maker_only_simulation"], "True")
            self.assertEqual(trades[0]["real_maker_order_created"], "False")
            self.assertEqual(trades[0]["taker_fallback_allowed"], "False")
            self.assertIn("execution_vwap", trades[0])

    def test_high_slippage_blocks_cost_prefilter(self):
        tmp, root, out, report = self.run_fixture(high_slippage=True)
        self.addCleanup(tmp.cleanup)
        with (out / "r50_1_alpha_gate_decisions.csv").open(newline="", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        self.assertTrue(rows)
        self.assertTrue(any("EXPECTED_COST_DRAG_PREFILTER_ABOVE_20_PERCENT" in r["block_reason"] for r in rows))

    def test_integrity_audit_passes(self):
        tmp, root, out, report = self.run_fixture()
        self.addCleanup(tmp.cleanup)
        with (out / "r50_1_integrity_audit.csv").open(newline="", encoding="utf-8") as f:
            audit = list(csv.DictReader(f))
        self.assertTrue(audit)
        self.assertTrue(all(row["passed"] == "True" for row in audit))

    def test_feature_audit_has_ten_design_points(self):
        tmp, root, out, report = self.run_fixture()
        self.addCleanup(tmp.cleanup)
        with (out / "r50_1_feature_confirmation_audit.csv").open(newline="", encoding="utf-8") as f:
            audit = list(csv.DictReader(f))
        self.assertGreaterEqual(len(audit), 10)
        checks = {r["feature_check"] for r in audit}
        self.assertIn("maker_only_simulation", checks)
        self.assertIn("adverse_selection_filter", checks)
        self.assertIn("no_runtime_orders_paper", checks)

    def test_missing_candidate_blocks_source_ready(self):
        tmp, root, out, report = self.run_fixture(missing_candidate=True)
        self.addCleanup(tmp.cleanup)
        self.assertFalse(report["source_ready"])
        self.assertIn("CANDIDATE_SOURCE_FAILURES_PRESENT", report["blocker_summary"])

    def test_console_summary_contains_required_sections(self):
        tmp, root, out, report = self.run_fixture()
        self.addCleanup(tmp.cleanup)
        text = (out / "r50_1_console_surgical_summary.txt").read_text(encoding="utf-8")
        self.assertIn("--- REDESIGN CONSTRAINTS ---", text)
        self.assertIn("--- EDGE REDESIGN GATES ---", text)
        self.assertIn("--- FINAL VERDICT ---", text)


if __name__ == "__main__":
    unittest.main()
