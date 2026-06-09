import csv
import json
import tempfile
import unittest
from pathlib import Path

from research.edge_evidence_reconstruction_r51 import (
    R51Config,
    VERSION,
    _execution_allowed,
    run_edge_evidence_reconstruction,
    simulate_atr_sltp_trade,
)


def write_csv(path: Path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def synthetic_rows(count=80):
    rows = []
    price = 100.0
    for i in range(count):
        if i % 10 == 5:
            price *= 1.0025
        elif i % 10 in {6, 7, 8}:
            price *= 0.9990
        else:
            price *= 1.0001
        close = round(price, 8)
        rows.append({
            "symbol": "ADAUSDT",
            "bar_type": "tick_imbalance",
            "bar_id": str(i + 1),
            "end_time_ms": str(1700000000000 + i * 1000),
            "open": str(round(close * 0.9998, 8)),
            "high": str(round(close * 1.004, 8)),
            "low": str(round(close * 0.996, 8)),
            "close": str(close),
            "trade_count": "100",
            "signed_tick_imbalance": "20",
            "signed_volume_imbalance": "0",
            "signed_dollar_imbalance": "0",
            "volume": "1000",
            "dollar_value": "100000",
            "event_clock_valid": "True",
            "stop_distance_pct_review_only": "0.25",
            "long_stop_price_review_only": str(round(close * 0.9975, 8)),
            "short_stop_price_review_only": str(round(close * 1.0025, 8)),
            "natr_adaptive_percent": "0.25",
        })
    return rows


class R51EdgeEvidenceReconstructionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.event_path = self.root / "events.csv"
        self.r50_report = self.root / "r50_5_report.json"
        write_csv(self.event_path, synthetic_rows())
        self.r50_report.write_text(json.dumps({
            "r50_5_passed": True,
            "r50_5_decision": "MID_VOL_MICRO_MAKER_FAILURE_ATTRIBUTION_COMPLETED_REMEDIATION_REQUIRED_NO_ACTIVATION",
        }), encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def test_run_creates_reports_and_keeps_governance_closed(self):
        out = self.root / "out"
        rep = run_edge_evidence_reconstruction(
            event_rows_path=self.event_path,
            fallback_event_rows_path=self.event_path,
            r50_5_report_path=self.r50_report,
            output_dir=out,
            overwrite_output=True,
            cfg=R51Config(min_information_bars_per_candidate=10, min_replay_trades_per_execution_mode=5),
        )
        self.assertEqual(rep["version"], VERSION)
        self.assertTrue((out / "r51_0_edge_evidence_reconstruction_report.json").exists())
        self.assertTrue((out / "r51_0_atr_sltp_replay_trades.csv").exists())
        self.assertTrue(rep["atr_sltp_exit_used"])
        self.assertFalse(rep["fixed_three_bar_exit_used"])
        self.assertFalse(rep["paper_order_created"])
        self.assertFalse(rep["real_order_created"])
        self.assertFalse(rep["runtime_publish_allowed"])
        self.assertFalse(rep["paper_start_allowed"])

    def test_sample_gate_blocks_default_small_fixture(self):
        out = self.root / "out_default"
        rep = run_edge_evidence_reconstruction(
            event_rows_path=self.event_path,
            fallback_event_rows_path=self.event_path,
            r50_5_report_path=self.r50_report,
            output_dir=out,
            overwrite_output=True,
        )
        self.assertFalse(rep["sample_sufficiency_passed"])
        self.assertIn("EXTENDED_SAMPLE_GATE_NOT_PASSED", rep["blocker_summary"])

    def test_atr_sltp_trade_uses_review_stop_and_target_reward(self):
        rows = synthetic_rows(40)
        cfg = R51Config(min_information_bars_per_candidate=10, min_replay_trades_per_execution_mode=5)
        trade = None
        for idx in range(5, 20):
            trade = simulate_atr_sltp_trade(rows, idx, "ADAUSDT", "tick", "TAKER_DIAGNOSTIC_BASELINE", cfg)
            if trade and trade.get("trade_valid"):
                break
        self.assertIsNotNone(trade)
        self.assertTrue(trade["atr_sltp_exit_used"])
        self.assertFalse(trade["fixed_three_bar_exit_used"])
        self.assertIn(trade["stop_source"], {"SHORT_STOP_PRICE_REVIEW_ONLY", "LONG_STOP_PRICE_REVIEW_ONLY"})
        self.assertEqual(trade["target_reward_r"], 1.35)
        self.assertIn(trade["exit_reason"], {"ATR_STOP_HIT", "ATR_TARGET_HIT", "AMBIGUOUS_TOUCH_STOP_FIRST", "TIME_LIMIT_EXIT"})

    def test_calibrated_cancel_guard_does_not_cancel_medium_ofi(self):
        rows = synthetic_rows(20)
        cfg = R51Config()
        allowed, diag = _execution_allowed("MAKER_CALIBRATED_CANCEL_GUARD", rows, 5, "tick", -1, cfg)
        self.assertTrue(allowed)
        self.assertTrue(diag["cancel_guard_passed"])

    def test_missing_sources_create_blockers(self):
        out = self.root / "missing_out"
        rep = run_edge_evidence_reconstruction(
            event_rows_path=self.root / "missing.csv",
            fallback_event_rows_path=self.root / "also_missing.csv",
            r50_5_report_path=self.root / "missing.json",
            output_dir=out,
            overwrite_output=True,
        )
        self.assertFalse(rep["r51_0_passed"])
        self.assertIn("EVENT_ROWS_NOT_LOADED", rep["blocker_summary"])
        self.assertIn("R50_5_FAILURE_ATTRIBUTION_REPORT_NOT_LOADED", rep["blocker_summary"])


if __name__ == "__main__":
    unittest.main()
