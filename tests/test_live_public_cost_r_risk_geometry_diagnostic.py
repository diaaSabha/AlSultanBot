from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from research.live_public_cost_r_risk_geometry_diagnostic import (
    TOTAL_COST_BPS,
    build_trade_diagnostics,
    run_live_public_cost_r_risk_geometry_diagnostic,
)


def _write_csv(path: Path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


class R489R3CostRiskGeometryDiagnosticTests(unittest.TestCase):
    def _fixture_rows(self):
        candles = []
        # Low-range candles keep ATR below 0.25% floor for most entries.
        for i in range(80):
            close = 100.0 + (i % 5) * 0.01
            candles.append({
                "symbol": "BTCUSDT", "interval": "5m", "open_time_ms": str(1000 + i), "close_time_ms": str(2000 + i),
                "open_time_utc": "", "close_time_utc": "", "open": str(close), "high": str(close + 0.03), "low": str(close - 0.03), "close": str(close), "volume": "1000",
            })
        trade = {
            "trade_id": "BTCUSDT-5m-50-55", "symbol": "BTCUSDT", "interval": "5m", "entry_index": "50", "exit_index": "55",
            "entry_time": "", "exit_time": "", "direction": "LONG", "regime": "QUIET_RANGE",
            "entry_price": "100.0", "exit_price": "99.75", "stop_price": "99.75", "target_price": "100.3375",
            "risk_per_unit": "0.25", "gross_r": "-1.0", "fee_r": "0.8", "slippage_r": "0.16", "net_r": "-1.96",
            "exit_reason": "STOP", "entry_score": "0.7", "probability_score": "0.7", "no_trade_allowed": "True",
        }
        return candles, [trade]

    def test_cost_r_formula_and_floor_detection(self):
        candles, trades = self._fixture_rows()
        diagnostics = build_trade_diagnostics(trades, candles)
        self.assertEqual(len(diagnostics), 1)
        d = diagnostics[0]
        self.assertEqual(d.risk_source, "FLOOR_BASED")
        self.assertAlmostEqual(d.cost_r, 0.96, places=6)
        self.assertGreaterEqual(d.required_break_even_win_rate, 0.80)

    def test_full_run_writes_diagnostic_outputs_without_repair(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "memory" / "live_public_pre_paper_profitability_replay_gate"
            r2 = root / "memory" / "live_public_failure_attribution_component_breakdown"
            out = root / "memory" / "live_public_cost_r_risk_geometry_diagnostic"
            candles, trades = self._fixture_rows()
            _write_csv(source / "r48_9_r1_live_public_candles.csv", candles)
            _write_csv(source / "r48_9_r1_replay_trades.csv", trades)
            (source / "r48_9_r1_live_public_replay_report.json").parent.mkdir(parents=True, exist_ok=True)
            (source / "r48_9_r1_live_public_replay_report.json").write_text(json.dumps({
                "replay_gate_passed": False,
                "blocker_summary": ["PROFIT_FACTOR_GATE_FAILED", "EXPECTANCY_R_GATE_FAILED"],
            }), encoding="utf-8")
            r2.mkdir(parents=True, exist_ok=True)
            (r2 / "r48_9_r2_failure_attribution_report.json").write_text(json.dumps({"r48_9_r2_passed": True}), encoding="utf-8")
            report = run_live_public_cost_r_risk_geometry_diagnostic(source_dir=source, source_r2_dir=r2, output_dir=out, overwrite_output=True)
            self.assertEqual(report.r48_9_r3_status, "LIVE_PUBLIC_COST_R_RISK_GEOMETRY_DIAGNOSTIC_COMPLETED")
            self.assertTrue(report.no_repair_applied)
            self.assertTrue(report.no_parameter_changes)
            self.assertFalse(report.next_controlled_paper_pilot_start_package_allowed)
            self.assertTrue((out / "r48_9_r3_trade_cost_r_geometry.csv").exists())
            self.assertTrue((out / "r48_9_r3_cost_r_risk_geometry_report.json").exists())

    def test_missing_sources_hold_not_pass(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "out"
            report = run_live_public_cost_r_risk_geometry_diagnostic(source_dir=Path(tmp) / "missing", output_dir=out, overwrite_output=True)
            self.assertIn("HELD_SOURCE_DATA_REQUIRED", report.r48_9_r3_status)
            self.assertIn("SOURCE_R48_9_R1_REPORT_NOT_FOUND", report.blocker_summary)
            self.assertFalse(report.next_controlled_paper_pilot_start_package_allowed)

    def test_total_cost_bps_contract(self):
        self.assertEqual(TOTAL_COST_BPS, 24.0)


if __name__ == "__main__":
    unittest.main()
