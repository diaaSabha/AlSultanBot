from __future__ import annotations

import json
import tempfile
from pathlib import Path
import unittest

import pandas as pd

from research.information_bar_candidate_replay_validation_r48 import (
    EXPECTED_CANDIDATE_COUNT,
    FIXED_REPLAY_HORIZON_BARS,
    ReplayConfig,
    run_information_bar_candidate_replay,
    _simulate_trade,
)


def _write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload), encoding="utf-8")


def _base_report() -> dict:
    return {
        "r48_9_r9_r1_status": "INSTITUTIONAL_ATR_EXTENDED_INFORMATION_BAR_GEOMETRY_COMPLETED",
        "r48_9_r9_r1_decision": "INSTITUTIONAL_ATR_EXTENDED_INFORMATION_BAR_GEOMETRY_READY_FOR_INFORMATION_BAR_REPLAY_REVIEW_NO_RUNTIME_CHANGE",
        "information_bar_geometry_candidate_found": True,
        "candidate_count": 5,
        "replay_validation_executed": False,
        "runtime_parameters_published": False,
        "paper_order_created": False,
        "real_order_created": False,
        "paper_trading_started": False,
        "live_trading": False,
        "entry_logic_changed": False,
        "exit_logic_changed": False,
        "xgb_retrained": False,
        "sizing_modified": False,
        "symbol_filtering_changed": False,
    }


def _candidates() -> pd.DataFrame:
    pairs = [
        ("AAAUSDT", "dollar_imbalance"),
        ("AAAUSDT", "volume_imbalance"),
        ("AAAUSDT", "tick_imbalance"),
        ("BBBUSDT", "volume_imbalance"),
        ("BBBUSDT", "dollar_imbalance"),
    ]
    return pd.DataFrame([
        {
            "symbol": s,
            "bar_type": b,
            "median_break_even_win_rate_percent": 10.0,
            "median_cost_r": 0.05,
            "median_tca_adjusted_cost_r_review_only": 0.05,
            "information_bar_geometry_candidate_passed": True,
            "candidate_rank": i + 1,
        }
        for i, (s, b) in enumerate(pairs)
    ])


def _geometry_rows() -> pd.DataFrame:
    rows = []
    for s, b in [("AAAUSDT", "dollar_imbalance"), ("AAAUSDT", "volume_imbalance"), ("AAAUSDT", "tick_imbalance"), ("BBBUSDT", "volume_imbalance"), ("BBBUSDT", "dollar_imbalance")]:
        for i in range(50):
            px = 100.0 + i * 0.2
            rows.append({
                "symbol": s,
                "bar_type": b,
                "bar_id": i,
                "start_time_ms": 1000 + i * 10,
                "end_time_ms": 1000 + i * 10 + 5,
                "open": px,
                "high": px * 1.020,
                "low": px * 0.999,
                "close": px * 1.010,
                "warmup_complete": i >= 3,
                "effective_risk_pct": 1.0,
                "cost_r": 0.05,
                "tca_adjusted_cost_r_review_only": 0.05,
                "stop_distance_pct_review_only": 1.0,
                "target_reward_r_review_only": 1.0,
                "source_timeframe_used": False,
                "event_clock_valid": True,
                "order_signal_created": False,
                "runtime_parameter_changed": False,
                "signed_dollar_imbalance": 1.0,
                "signed_volume_imbalance": 1.0,
                "signed_tick_imbalance": 1.0,
            })
    return pd.DataFrame(rows)


def _write_fixture(root: Path, candidates: pd.DataFrame | None = None, rows: pd.DataFrame | None = None, report: dict | None = None) -> tuple[Path, Path, Path, Path]:
    src_report = root / "report.json"
    cand_path = root / "candidates.csv"
    rows_path = root / "rows.csv"
    out = root / "out"
    _write_json(src_report, report or _base_report())
    (candidates if candidates is not None else _candidates()).to_csv(cand_path, index=False)
    (rows if rows is not None else _geometry_rows()).to_csv(rows_path, index=False)
    return src_report, cand_path, rows_path, out


class InformationBarReplayTests(unittest.TestCase):
    def test_replay_passes_with_exact_five_candidates_and_post_cost_edge(self):
        with tempfile.TemporaryDirectory() as td:
            src, cand, rows, out = _write_fixture(Path(td))
            rep = run_information_bar_candidate_replay(src, cand, rows, out, overwrite=True)
            self.assertTrue(rep["r48_9_r10_passed"])
            self.assertEqual(rep["source_candidate_count"], EXPECTED_CANDIDATE_COUNT)
            self.assertEqual(rep["expanded_candidate_count"], 0)
            self.assertGreater(rep["candidate_pass_count"], 0)
            self.assertTrue((out / "r48_9_r10_candidate_replay_trades.csv").exists())

    def test_blocks_candidate_count_not_exactly_five(self):
        with tempfile.TemporaryDirectory() as td:
            bad = _candidates().iloc[:4].copy()
            src, cand, rows, out = _write_fixture(Path(td), candidates=bad)
            rep = run_information_bar_candidate_replay(src, cand, rows, out, overwrite=True)
            self.assertFalse(rep["source_ready"])
            self.assertIn("SOURCE_CONTRACT_FAILURES_PRESENT", rep["blocker_summary"])
            self.assertEqual(rep["replay_trade_count"], 0)

    def test_blocks_fixed_timeframe_geometry_rows(self):
        with tempfile.TemporaryDirectory() as td:
            rows_df = _geometry_rows()
            rows_df.loc[0, "source_timeframe_used"] = True
            src, cand, rows, out = _write_fixture(Path(td), rows=rows_df)
            rep = run_information_bar_candidate_replay(src, cand, rows, out, overwrite=True)
            self.assertFalse(rep["source_ready"])
            self.assertTrue(any("FIXED_TIMEFRAME" in x for x in rep["geometry_failures"]))

    def test_conservative_stop_first_on_ambiguous_bar(self):
        signal = pd.Series({
            "effective_risk_pct": 1.0,
            "stop_distance_pct_review_only": 1.0,
            "target_reward_r_review_only": 1.0,
            "cost_r": 0.0,
            "tca_adjusted_cost_r_review_only": 0.0,
        })
        future = pd.DataFrame([
            {"bar_id": 2, "open": 100.0, "high": 102.0, "low": 98.0, "close": 101.0},
            {"bar_id": 3, "open": 100.0, "high": 101.0, "low": 99.0, "close": 100.0},
            {"bar_id": 4, "open": 100.0, "high": 101.0, "low": 99.0, "close": 100.0},
        ])
        trade = _simulate_trade(signal, future, "LONG", ReplayConfig())
        self.assertEqual(trade["exit_reason"], "AMBIGUOUS_STOP_FIRST")
        self.assertTrue(trade["ambiguous_stop_first"])
        self.assertLess(trade["net_r"], 0)

    def test_post_cost_net_r_subtracts_tca_adjusted_cost(self):
        signal = pd.Series({
            "effective_risk_pct": 1.0,
            "stop_distance_pct_review_only": 1.0,
            "target_reward_r_review_only": 1.0,
            "cost_r": 0.1,
            "tca_adjusted_cost_r_review_only": 0.25,
        })
        future = pd.DataFrame([
            {"bar_id": 2, "open": 100.0, "high": 101.0, "low": 99.8, "close": 100.5},
            {"bar_id": 3, "open": 100.0, "high": 100.5, "low": 99.8, "close": 100.2},
            {"bar_id": 4, "open": 100.0, "high": 100.5, "low": 99.8, "close": 100.2},
        ])
        trade = _simulate_trade(signal, future, "LONG", ReplayConfig())
        self.assertEqual(trade["exit_reason"], "TAKE_PROFIT")
        self.assertAlmostEqual(trade["gross_r"], 1.0, places=6)
        self.assertAlmostEqual(trade["net_r"], 0.75, places=6)

    def test_outputs_show_no_runtime_orders_or_tuning(self):
        with tempfile.TemporaryDirectory() as td:
            src, cand, rows, out = _write_fixture(Path(td))
            rep = run_information_bar_candidate_replay(src, cand, rows, out, overwrite=True)
            self.assertFalse(rep["parameter_tuning_used"])
            self.assertFalse(rep["runtime_parameters_published"])
            self.assertFalse(rep["paper_order_created"])
            self.assertFalse(rep["real_order_created"])
            self.assertFalse(rep["entry_logic_changed"])
            self.assertFalse(rep["exit_logic_changed"])

    def test_audit_fails_if_source_report_not_ready(self):
        with tempfile.TemporaryDirectory() as td:
            bad_report = _base_report()
            bad_report["r48_9_r9_r1_decision"] = "NOT_READY"
            src, cand, rows, out = _write_fixture(Path(td), report=bad_report)
            rep = run_information_bar_candidate_replay(src, cand, rows, out, overwrite=True)
            self.assertFalse(rep["r48_9_r10_passed"])
            self.assertFalse(rep["source_r9_ready_for_replay"])
            self.assertGreater(rep["contract_audit_failure_count"], 0)


    def test_non_replayable_warmup_risk_gaps_do_not_block_replay(self):
        with tempfile.TemporaryDirectory() as td:
            rows_df = _geometry_rows()
            for col in ["effective_risk_pct", "cost_r", "stop_distance_pct_review_only"]:
                rows_df[col] = rows_df[col].astype(object)
                rows_df.loc[0, col] = ""
            rows_df.loc[0, "warmup_complete"] = False
            src, cand, rows, out = _write_fixture(Path(td), rows=rows_df)
            rep = run_information_bar_candidate_replay(src, cand, rows, out, overwrite=True)
            self.assertTrue(rep["source_ready"])
            self.assertTrue(rep["replay_validation_executed"])
            self.assertEqual(rep["expanded_candidate_count"], 0)

    def test_replay_uses_causal_next_bar_entry(self):
        with tempfile.TemporaryDirectory() as td:
            src, cand, rows, out = _write_fixture(Path(td))
            run_information_bar_candidate_replay(src, cand, rows, out, overwrite=True)
            trades = pd.read_csv(out / "r48_9_r10_candidate_replay_trades.csv")
            self.assertTrue((trades["causal_next_bar_entry"] == True).all())
            self.assertTrue((pd.to_numeric(trades["entry_bar_id"]) > pd.to_numeric(trades["signal_bar_id"])).all())


if __name__ == "__main__":
    unittest.main()
