import csv
import json
import tempfile
import unittest
from pathlib import Path

from research.direction_brain_gate_reconstruction_r51_2 import VERSION, R512Config, run_direction_brain_gate_reconstruction


def write_csv(path: Path, rows, fieldnames=None):
    path.parent.mkdir(parents=True, exist_ok=True)
    if fieldnames is None:
        fieldnames = list(rows[0].keys()) if rows else ["empty"]
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def event_rows_for_momentum_win(symbol="BTCUSDT", n=34):
    rows = []
    price = 100.0
    for i in range(n):
        close = price * (1.0 + 0.018 * i)
        # Wide enough highs/lows for ATR target/stop decisions after the signal.
        rows.append({
            "symbol": symbol,
            "bar_type": "dollar",
            "bar_id": str(i),
            "end_time_ms": str(1_700_000_000_000 + i),
            "open": f"{close * 0.997:.8f}",
            "high": f"{close * 1.030:.8f}",
            "low": f"{close * 0.995:.8f}",
            "close": f"{close:.8f}",
            "dollar_value": "100000",
            "volume": "1000",
            "trade_count": "100",
            "signed_dollar_imbalance": "1000",
            "signed_volume_imbalance": "10",
            "signed_tick_imbalance": "1",
            "stop_distance_pct_review_only": "1.0",
            "long_stop_price_review_only": f"{close * 0.990:.8f}",
            "short_stop_price_review_only": f"{close * 1.010:.8f}",
        })
    return rows


class R51_2DirectionBrainGateReconstructionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.r51_1 = self.root / "r51_1_report.json"
        self.r51_0 = self.root / "r51_0_report.json"
        self.event_rows = self.root / "events.csv"
        self.regime = self.root / "r48_regime.csv"
        self.no_trade = self.root / "r48_no_trade.csv"
        self.entry = self.root / "r48_entry.csv"
        self.xgb = self.root / "r48_xgb.csv"
        self.r51_1.write_text(json.dumps({
            "actual_replay_trade_sample_sufficiency_passed": True,
            "edge_evidence_passed_after_triage": False,
            "primary_conclusion": "REPLAY_SAMPLE_SUFFICIENT_EDGE_FAILED_AFTER_ATR_SLTP",
            "next_step_allowed": "R51_2_DIRECTION_AND_R48_BRAIN_GATE_RECONSTRUCTION_NO_ACTIVATION",
        }), encoding="utf-8")
        self.r51_0.write_text(json.dumps({"r51_0_decision": "EDGE_EVIDENCE_RECONSTRUCTION_HELD_EXTENDED_DATA_OR_EDGE_REQUIRED_NO_ACTIVATION"}), encoding="utf-8")
        events = event_rows_for_momentum_win()
        write_csv(self.event_rows, events)
        write_csv(self.regime, [{
            "symbol": r["symbol"],
            "timestamp": r["end_time_ms"],
            "final_state": "TREND_BULL",
            "proposed_state": "TREND_BULL",
            "confidence": "0.84",
        } for r in events])
        write_csv(self.no_trade, [
            {"symbol": "BTCUSDT", "proposed_direction": "LONG", "trade_allowed": "True", "primary_reason": "", "blocking_layer": "none"},
            {"symbol": "BTCUSDT", "proposed_direction": "SHORT", "trade_allowed": "False", "primary_reason": "R48_SHORT_BLOCK_DIAGNOSTIC", "blocking_layer": "regime"},
        ])
        write_csv(self.entry, [
            {"symbol": "BTCUSDT", "timestamp": "1700000000000", "regime": "TREND_BULL", "direction": "LONG", "entry_score": "0.88", "entry_valid": "True"},
            {"symbol": "BTCUSDT", "timestamp": "1700000000001", "regime": "TREND_BULL", "direction": "SHORT", "entry_score": "0.22", "entry_valid": "False"},
        ])
        write_csv(self.xgb, [
            {"bar_index": str(i), "symbol": "BTCUSDT", "regime": "TREND_BULL", "probability": "0.82", "direction": "LONG", "confidence_tier": "HIGH", "xgb_signal_publishable": "False", "order_created": "False", "live_trading": "False"}
            for i in range(len(events))
        ])

    def tearDown(self):
        self.tmp.cleanup()

    def test_direction_reconstruction_detects_candidate_without_activation(self):
        rep = run_direction_brain_gate_reconstruction(
            r51_1_report_path=self.r51_1,
            r51_0_report_path=self.r51_0,
            event_rows_path=self.event_rows,
            fallback_event_rows_path=self.root / "missing_events.csv",
            r48_regime_path=self.regime,
            r48_no_trade_path=self.no_trade,
            r48_entry_path=self.entry,
            r48_xgb_path=self.xgb,
            output_dir=self.root / "out",
            overwrite_output=True,
            config=R512Config(min_replay_trades_per_variant=1, max_replay_rows_per_symbol_family=0),
        )
        self.assertEqual(rep["version"], VERSION)
        self.assertTrue(rep["r51_1_confirmed_sample_sufficient_edge_failed"])
        self.assertTrue(rep["diagnostic_edge_candidate_found"])
        self.assertTrue(rep["brain_source_temporal_alignment_passed"])
        self.assertFalse(rep["edge_evidence_approved_for_activation"])
        self.assertFalse(rep["paper_start_allowed"])
        self.assertFalse(rep["real_order_created"])
        self.assertFalse(rep["runtime_parameters_published"])
        self.assertTrue((self.root / "out" / "r51_2_direction_variant_replay_summary.csv").exists())
        summary = list(csv.DictReader((self.root / "out" / "r51_2_direction_variant_replay_summary.csv").open(encoding="utf-8")))
        self.assertTrue(any(r["variant"] in {"FLIPPED_MOMENTUM", "BRAIN_ALIGNED_DIRECTION"} and r["edge_metric_gate_passed"] == "True" for r in summary))

    def test_missing_inputs_hold_safely(self):
        rep = run_direction_brain_gate_reconstruction(
            r51_1_report_path=self.root / "missing_r51_1.json",
            r51_0_report_path=self.root / "missing_r51_0.json",
            event_rows_path=self.root / "missing_events.csv",
            fallback_event_rows_path=self.root / "missing_fallback.csv",
            r48_regime_path=self.root / "missing_regime.csv",
            r48_no_trade_path=self.root / "missing_no_trade.csv",
            r48_entry_path=self.root / "missing_entry.csv",
            r48_xgb_path=self.root / "missing_xgb.csv",
            output_dir=self.root / "missing_out",
            overwrite_output=True,
        )
        self.assertFalse(rep["source_r51_1_report_loaded"])
        self.assertEqual(rep["r51_2_decision"], "DIRECTION_BRAIN_GATE_RECONSTRUCTION_HELD_INTEGRITY_AUDIT_NO_ACTIVATION")
        self.assertFalse(rep["paper_start_allowed"])
        self.assertFalse(rep["live_trading"])


if __name__ == "__main__":
    unittest.main()
