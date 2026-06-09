import csv
import json
import tempfile
import unittest
from pathlib import Path

from research.edge_evidence_post_replay_triage_r51_1 import VERSION, run_post_replay_triage


def write_csv(path: Path, rows, fieldnames=None):
    path.parent.mkdir(parents=True, exist_ok=True)
    if fieldnames is None:
        fieldnames = list(rows[0].keys()) if rows else ["empty"]
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


class R51_1PostReplayTriageTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.r51_report = self.root / "r51_report.json"
        self.summary = self.root / "summary.csv"
        self.trades = self.root / "trades.csv"
        self.sample = self.root / "sample.csv"
        self.collection = self.root / "collection.json"
        self.r51_report.write_text(json.dumps({
            "r51_0_decision": "EDGE_EVIDENCE_RECONSTRUCTION_HELD_EXTENDED_DATA_OR_EDGE_REQUIRED_NO_ACTIVATION",
            "sample_sufficiency_passed": False,
            "edge_evidence_passed": False,
            "target_reward_r": 1.35,
        }), encoding="utf-8")
        write_csv(self.summary, [
            {"execution_mode": "TAKER_DIAGNOSTIC_BASELINE", "trade_count": "74049", "cancel_or_block_count": "0", "net_win_rate_percent": "5.877189", "expectancy_r": "-4.476949599", "profit_factor": "0.026582867", "average_cost_r": "0.40"},
            {"execution_mode": "MAKER_CALIBRATED_CANCEL_GUARD", "trade_count": "60846", "cancel_or_block_count": "29768", "net_win_rate_percent": "44.338165", "expectancy_r": "-0.292072002", "profit_factor": "0.782232748", "average_cost_r": "0.12"},
        ])
        trade_rows = []
        for i in range(20):
            trade_rows.append({
                "trade_valid": "True",
                "execution_mode": "MAKER_CALIBRATED_CANCEL_GUARD",
                "symbol": "TRXUSDT",
                "bar_family": "dollar",
                "direction": "SHORT" if i % 2 else "LONG",
                "direction_reason": "MEAN_REVERSION_SHORT_AFTER_EXTENSION" if i % 2 else "MEAN_REVERSION_LONG_AFTER_EXTENSION",
                "exit_reason": "ATR_STOP_HIT" if i % 3 else "ATR_TARGET_HIT",
                "pnl_net_r": "-1.0" if i % 3 else "1.35",
                "pnl_net_usd": "-1.0" if i % 3 else "1.35",
                "cost_r": "0.12",
                "bars_held": "4",
            })
        write_csv(self.trades, trade_rows)
        write_csv(self.sample, [
            {"symbol": "BTCUSDT", "bar_family": "tick", "information_bar_count": "3000", "sample_sufficiency_passed": "True"},
            {"symbol": "ETHUSDT", "bar_family": "tick", "information_bar_count": "100", "sample_sufficiency_passed": "False"},
        ])
        self.collection.write_text(json.dumps({"source_trade_count": 7546000, "information_bar_count": 1013559, "fetch_failure_count": 6, "coverage_failure_count": 30, "r51_target_agg_trades_per_symbol": 1000000}), encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def test_triage_detects_sufficient_replay_sample_but_failed_edge(self):
        rep = run_post_replay_triage(
            r51_report_path=self.r51_report,
            r51_summary_path=self.summary,
            r51_trades_path=self.trades,
            r51_sample_audit_path=self.sample,
            collection_report_path=self.collection,
            output_dir=self.root / "out",
            overwrite_output=True,
        )
        self.assertEqual(rep["version"], VERSION)
        self.assertTrue(rep["actual_replay_trade_sample_sufficiency_passed"])
        self.assertFalse(rep["edge_evidence_passed_after_triage"])
        self.assertTrue(rep["mixed_sample_gate_contract_detected"])
        self.assertEqual(rep["primary_conclusion"], "REPLAY_SAMPLE_SUFFICIENT_EDGE_FAILED_AFTER_ATR_SLTP")
        self.assertIn("R51_2_DIRECTION_AND_R48_BRAIN_GATE_RECONSTRUCTION_NO_ACTIVATION", rep["next_step_allowed"])
        self.assertFalse(rep["paper_order_created"])
        self.assertFalse(rep["real_order_created"])
        self.assertFalse(rep["runtime_parameters_published"])
        self.assertTrue((self.root / "out" / "r51_1_direction_attribution.csv").exists())

    def test_missing_inputs_are_held_safely(self):
        rep = run_post_replay_triage(
            r51_report_path=self.root / "missing.json",
            r51_summary_path=self.root / "missing.csv",
            r51_trades_path=self.root / "missing_trades.csv",
            r51_sample_audit_path=self.root / "missing_sample.csv",
            collection_report_path=self.root / "missing_collection.json",
            output_dir=self.root / "missing_out",
            overwrite_output=True,
        )
        self.assertFalse(rep["source_r51_0_report_loaded"])
        self.assertFalse(rep["source_r51_0_summary_loaded"])
        self.assertIn("R51_0_OUTPUT_REPAIR_REQUIRED", rep["next_step_allowed"])
        self.assertFalse(rep["paper_start_allowed"])
        self.assertFalse(rep["live_trading"])


if __name__ == "__main__":
    unittest.main()
