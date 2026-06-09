from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

import pandas as pd

from research.information_bar_candidate_replay_validation_r50 import (
    EventDrivenAsyncBarIngestion,
    R50Config,
    classify_candidate,
    run_r50_information_bar_candidate_replay,
    load_tca_ema_slippage,
    choose_event_bar_source,
)
import asyncio


CANDIDATES = [
    ("ADAUSDT", "dollar_imbalance", 1),
    ("ADAUSDT", "volume_imbalance", 2),
    ("ADAUSDT", "tick_imbalance", 3),
    ("LINKUSDT", "volume_imbalance", 4),
    ("LINKUSDT", "dollar_imbalance", 5),
]


def write_csv(path: Path, rows, fieldnames):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def build_fixture(root: Path, upward: bool = True, slippage_bps: float = 0.1, candidate_count: int = 5, use_short_source_bar_type: bool = False):
    cand_path = root / "candidates.csv"
    bars_path = root / "bars.csv"
    tca_path = root / "tca.csv"
    report_path = root / "r9_report.json"
    report_path.write_text(json.dumps({"r48_9_r9_r1_status": "READY", "information_bar_geometry_candidate_found": True}), encoding="utf-8")

    cands = []
    for symbol, bar_type, rank in CANDIDATES[:candidate_count]:
        cands.append({"symbol": symbol, "bar_type": bar_type, "candidate_rank": rank, "information_bar_geometry_candidate_passed": True})
    write_csv(cand_path, cands, ["symbol", "bar_type", "candidate_rank", "information_bar_geometry_candidate_passed"])

    bar_rows = []
    base_time = 1700000000000
    for symbol, cand_bar_type, _rank in CANDIDATES[:5]:
        source_type = cand_bar_type.replace("_imbalance", "") if use_short_source_bar_type else cand_bar_type
        start = 1.0 if symbol == "ADAUSDT" else 10.0
        for i in range(42):
            step = 0.004 if upward else -0.004
            close = start + step * i
            open_price = close - (0.001 if upward else -0.001)
            bar_rows.append({
                "symbol": symbol,
                "bar_type": source_type,
                "bar_id": i,
                "start_time_ms": base_time + i * 1000,
                "end_time_ms": base_time + i * 1000,  # same-style burst friendly
                "duration_ms": 1,
                "trade_count": 7,
                "open": round(open_price, 8),
                "high": round(max(open_price, close) + 0.001, 8),
                "low": round(min(open_price, close) - 0.001, 8),
                "close": round(close, 8),
                "volume": 1000,
                "dollar_value": 1000 * close,
                "vwap": close,
                "signed_dollar_imbalance": 1.0 if upward else -1.0,
                "signed_volume_imbalance": 1.0 if upward else -1.0,
                "signed_tick_imbalance": 1.0 if upward else -1.0,
                "source_timeframe_used": False,
                "event_clock_valid": True,
            })
    write_csv(bars_path, bar_rows, list(bar_rows[0].keys()))

    tca_rows = []
    for symbol in ["ADAUSDT", "LINKUSDT"]:
        tca_rows.append({"symbol": symbol, "decision_id": "D0", "decision_price": 1, "execution_vwap": 1, "realized_slippage_bps": slippage_bps, "expected_cost_ema_bps": slippage_bps, "ema_alpha": 0.2, "cost_floor_runtime_updated": False})
    write_csv(tca_path, tca_rows, list(tca_rows[0].keys()))
    return report_path, cand_path, bars_path, tca_path


class R50ReplayTests(unittest.TestCase):
    def test_event_driven_async_ingestion_reads_same_timestamp_burst(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            _report, _cand, bars, _tca = build_fixture(root)
            async def collect():
                feeder = EventDrivenAsyncBarIngestion(bars)
                out = []
                async for item in feeder.ingest():
                    out.append(item)
                return out
            rows = asyncio.run(collect())
            self.assertGreater(len(rows), 50)
            self.assertTrue(all(r.end_time_ms >= 1700000000000 for r in rows))

    def test_tca_ema_slippage_source_loaded_no_proxy(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            _report, _cand, _bars, tca = build_fixture(root, slippage_bps=0.317)
            ok, failures, slip, info = load_tca_ema_slippage(strict_tca_path=tca, r49_tca_path=root / "missing.csv")
            self.assertTrue(ok, failures)
            self.assertEqual(failures, [])
            self.assertAlmostEqual(slip[("ADAUSDT", "*")], 0.317)
            self.assertGreater(info["rows_loaded"], 0)

    def test_replay_passes_when_post_cost_edge_survives_drag(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            report, cand, bars, tca = build_fixture(root, upward=True, slippage_bps=0.1)
            out = root / "out"
            rep = run_r50_information_bar_candidate_replay(bars, cand, report, tca, root / "missing_tca.csv", out, overwrite=True)
            self.assertTrue(rep["r50_passed"])
            self.assertEqual(rep["r50_decision"], "STRICT_REPLAY_PASSED_READY_FOR_PAPER_BURN_IN")
            self.assertEqual(rep["candidates_evaluated"], 5)
            self.assertEqual(rep["expanded_candidate_count"], 0)
            with (out / "r50_candidate_survival_summary.csv").open("r", encoding="utf-8", newline="") as fh:
                rows = list(csv.DictReader(fh))
            self.assertTrue(any(r["status"] == "PASSED_ELIGIBLE" for r in rows))


    def test_source_bar_type_alias_accepts_short_legacy_names(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            report, cand, bars, tca = build_fixture(root, upward=True, slippage_bps=0.1, use_short_source_bar_type=True)
            out = root / "out"
            rep = run_r50_information_bar_candidate_replay(bars, cand, report, tca, root / "missing_tca.csv", out, overwrite=True)
            self.assertTrue(rep["source_ready"], rep.get("source_failures"))
            self.assertEqual(rep["candidates_evaluated"], 5)


    def test_source_bar_type_normalization_accepts_institutional_variants(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            report, cand, bars, tca = build_fixture(root, upward=True, slippage_bps=0.1)
            # Rewrite source labels to uppercase / descriptive variants to match real artifact drift.
            with bars.open("r", encoding="utf-8", newline="") as fh:
                rows = list(csv.DictReader(fh))
            for r in rows:
                if r["bar_type"] == "dollar_imbalance":
                    r["bar_type"] = "DOLLAR_INFORMATION_BAR"
                elif r["bar_type"] == "volume_imbalance":
                    r["bar_type"] = "volume-imbalance-bar"
                elif r["bar_type"] == "tick_imbalance":
                    r["bar_type"] = "Tick Bars"
            write_csv(bars, rows, list(rows[0].keys()))
            out = root / "out"
            rep = run_r50_information_bar_candidate_replay(bars, cand, report, tca, root / "missing_tca.csv", out, overwrite=True)
            self.assertTrue(rep["source_ready"], rep.get("source_failures"))
            self.assertEqual(rep["candidates_evaluated"], 5)


    def test_source_lineage_resolver_falls_back_to_r9_geometry_rows_when_r8_lacks_candidate_symbols(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            report, cand, bars, tca = build_fixture(root, upward=True, slippage_bps=0.1)
            primary = root / "stale_r8.csv"
            # Build a stale configured r8 source containing valid bars but wrong symbols, mirroring
            # the real local drift where r8 had BTC/ETH/SOL while r9 candidates are ADA/LINK.
            with bars.open("r", encoding="utf-8", newline="") as fh:
                rows = list(csv.DictReader(fh))
            stale = []
            for r in rows[:20]:
                r = dict(r)
                r["symbol"] = "BTCUSDT"
                stale.append(r)
            write_csv(primary, stale, list(stale[0].keys()))
            out = root / "out"
            rep = run_r50_information_bar_candidate_replay(primary, cand, report, tca, root / "missing_tca.csv", out, overwrite=True, r9_geometry_rows_path=bars)
            self.assertTrue(rep["source_ready"], rep.get("source_failures"))
            self.assertEqual(rep["candidates_evaluated"], 5)
            self.assertTrue(rep["event_source_resolver_info"]["fallback_used"])
            self.assertEqual(rep["event_source_resolver_info"]["selected_source_name"], "r9_geometry_rows_candidate_lineage")

    def test_candidate_expansion_blocks_source_contract(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            report, cand, bars, tca = build_fixture(root, upward=True, candidate_count=4)
            out = root / "out"
            rep = run_r50_information_bar_candidate_replay(bars, cand, report, tca, root / "missing_tca.csv", out, overwrite=True)
            self.assertFalse(rep["r50_passed"])
            self.assertIn("SOURCE_CONTRACT_FAILURES_PRESENT", rep["blocker_summary"])
            self.assertIn("CANDIDATE_COUNT_MUST_EQUAL_5", ";".join(rep["source_failures"]))

    def test_killed_by_friction_classification(self):
        status, blockers, passed = classify_candidate(100.0, 150.0, -50.0, 150.0, 50, R50Config())
        self.assertFalse(passed)
        self.assertEqual(status, "FAILED_KILLED_BY_FRICTION")
        self.assertIn("NET_EDGE_NOT_POSITIVE", blockers)

    def test_marginal_edge_classification(self):
        status, blockers, passed = classify_candidate(1000.0, 350.0, 650.0, 35.0, 50, R50Config())
        self.assertFalse(passed)
        self.assertEqual(status, "FAILED_MARGINAL_EDGE")
        self.assertIn("COST_DRAG_ABOVE_20_PERCENT_GATE", blockers)

    def test_no_runtime_no_orders_no_network_flags(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            report, cand, bars, tca = build_fixture(root, upward=True, slippage_bps=0.1)
            out = root / "out"
            rep = run_r50_information_bar_candidate_replay(bars, cand, report, tca, root / "missing_tca.csv", out, overwrite=True)
            for key in ["network_used", "private_endpoint_used", "signed_request_used", "order_endpoint_used", "paper_order_created", "real_order_created", "paper_trading_started", "runtime_parameters_published"]:
                self.assertFalse(rep[key], key)

    def test_console_summary_contains_required_surgical_sections(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            report, cand, bars, tca = build_fixture(root, upward=True, slippage_bps=0.1)
            out = root / "out"
            rep = run_r50_information_bar_candidate_replay(bars, cand, report, tca, root / "missing_tca.csv", out, overwrite=True)
            text = (out / "r50_console_surgical_summary.txt").read_text(encoding="utf-8")
            self.assertIn("--- PIPELINE CONSTRAINTS ---", text)
            self.assertIn("replay_mode=EVENT_DRIVEN_ASYNC_INFORMATION_BARS", text)
            self.assertIn("oesm_mock_simulator=ACTIVE_WITH_TCA_INTEGRATION", text)
            self.assertIn("cost_drag_percent=", text)
            self.assertIn("--- FINAL VERDICT ---", text)
            self.assertIn(f"r50_passed={rep['r50_passed']}", text)


if __name__ == "__main__":
    unittest.main()
