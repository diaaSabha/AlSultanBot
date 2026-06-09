
import csv
import json
import tempfile
import unittest
from pathlib import Path

from research.live_public_failure_attribution_component_breakdown import (
    VERSION,
    build_attribution_rows,
    build_component_contributions,
    load_source_replay_report,
    read_replay_trades,
    run_live_public_failure_attribution_component_breakdown,
)


def _source_report(root: Path) -> Path:
    p = root / "memory/live_public_pre_paper_profitability_replay_gate/r48_9_r1_live_public_replay_report.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({
        "version": "0.45.7.48-r48.9-r1",
        "replay_gate_passed": False,
        "live_public_market_data_used": True,
        "frozen_pipeline_used": True,
        "no_parameter_tuning_during_replay": True,
        "parameter_tuning_during_replay": False,
        "closed_replay_trade_count": 120,
        "blocker_summary": [
            "PROFIT_FACTOR_GATE_FAILED",
            "EXPECTANCY_R_GATE_FAILED",
            "FALSE_ENTRY_RATE_GATE_FAILED",
            "REGIME_PROFIT_CONCENTRATION_GATE_FAILED",
            "SYMBOL_NON_NEGATIVE_RATE_GATE_FAILED",
        ],
    }), encoding="utf-8")
    return p


def _source_trades(root: Path) -> Path:
    p = root / "memory/live_public_pre_paper_profitability_replay_gate/r48_9_r1_replay_trades.csv"
    p.parent.mkdir(parents=True, exist_ok=True)
    fields = ["trade_id","symbol","interval","direction","regime","exit_reason","net_r","gross_r","fee_r","slippage_r","entry_score","probability_score","no_trade_allowed","entry_time","exit_time"]
    with p.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        for i in range(80):
            w.writerow({"trade_id": f"T{i}", "symbol": "BTCUSDT" if i < 50 else "ETHUSDT", "interval": "5m", "direction": "LONG", "regime": "RANGE" if i < 70 else "TREND", "exit_reason": "STOP" if i % 3 else "MAX_HOLD", "net_r": -0.55 if i < 70 else 0.8, "gross_r": -0.48 if i < 70 else 0.9, "fee_r": 0.04, "slippage_r": 0.02, "entry_score": 0.72, "probability_score": 0.70, "no_trade_allowed": "True", "entry_time": "", "exit_time": ""})
    return p


class R489R2FailureAttributionTests(unittest.TestCase):
    def test_missing_source_report_holds(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            report = run_live_public_failure_attribution_component_breakdown(output_dir=root / "out", source_report_path=root / "missing.json", source_trades_path=root / "missing.csv", overwrite_output=True)
            self.assertFalse(report.source_r48_9_r1_report_loaded)
            self.assertFalse(report.r48_9_r2_passed)
            self.assertIn("SOURCE_R48_9_R1_REPORT_REQUIRED", report.blocker_summary)
            self.assertFalse(report.next_controlled_paper_pilot_start_package_allowed)

    def test_loader_reads_live_public_frozen_replay_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            rp = _source_report(root)
            tp = _source_trades(root)
            status = load_source_replay_report(rp, tp)
            self.assertTrue(status.report_loaded)
            self.assertTrue(status.trades_loaded)
            self.assertFalse(status.source_replay_gate_passed)
            self.assertTrue(status.source_live_public_market_data_used)
            self.assertTrue(status.source_no_parameter_tuning)

    def test_trade_reader_and_attribution_buckets(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            tp = _source_trades(root)
            trades = read_replay_trades(tp)
            attr = build_attribution_rows(trades)
            self.assertGreater(len(trades), 0)
            self.assertIn("symbol", attr)
            self.assertIn("probability_bucket", attr)
            self.assertTrue(any(r.expectancy_r < 0 for r in attr["probability_bucket"]))

    def test_component_breakdown_identifies_entry_probability_regime(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            rp = _source_report(root)
            tp = _source_trades(root)
            status = load_source_replay_report(rp, tp)
            trades = read_replay_trades(tp)
            attr = build_attribution_rows(trades)
            comps = build_component_contributions(status, trades, attr)
            names = {c.component for c in comps}
            self.assertIn("ENTRY_QUALITY", names)
            self.assertIn("PROBABILITY_TO_ACTION_MAPPING", names)
            self.assertIn("REGIME_SPECIFIC_BEHAVIOR", names)

    def test_full_run_creates_diagnostic_outputs_without_enabling_paper_start(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            rp = _source_report(root)
            tp = _source_trades(root)
            report = run_live_public_failure_attribution_component_breakdown(output_dir=root / "out", source_report_path=rp, source_trades_path=tp, overwrite_output=True, progress=False)
            self.assertEqual(report.version, VERSION)
            self.assertTrue(report.r48_9_r2_passed)
            self.assertTrue(report.failure_attribution_created)
            self.assertTrue(report.remediation_plan_created)
            self.assertFalse(report.next_controlled_paper_pilot_start_package_allowed)
            self.assertTrue(report.no_parameter_changes)
            self.assertTrue(report.no_parameter_tuning_during_attribution)
            self.assertFalse(report.paper_order_created)
            self.assertFalse(report.real_order_created)
            self.assertFalse(report.live_trading)
            self.assertTrue((root / "out" / "r48_9_r2_failure_component_contributions.csv").exists())
            self.assertTrue((root / "out" / "r48_9_r2_remediation_priority_plan.csv").exists())

    def test_no_private_order_or_tuning_flags(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            rp = _source_report(root)
            tp = _source_trades(root)
            report = run_live_public_failure_attribution_component_breakdown(output_dir=root / "out", source_report_path=rp, source_trades_path=tp, overwrite_output=True)
            self.assertFalse(report.api_key_required)
            self.assertFalse(report.private_endpoint_used)
            self.assertFalse(report.signed_request_used)
            self.assertFalse(report.order_endpoint_used)
            self.assertFalse(report.parameter_tuning_during_replay)
            self.assertFalse(report.xgb_retrained)
            self.assertTrue(report.frozen_pipeline_preserved)

if __name__ == "__main__":
    unittest.main()
