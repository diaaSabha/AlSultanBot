
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from research.institutional_atr_engine import Candle
from research.institutional_atr_risk_geometry_integration import (
    RiskGeometryConfig,
    build_risk_geometry_rows,
    build_summary,
    compute_mode_metrics,
    run_institutional_atr_risk_geometry_integration_diagnostic,
)


def synthetic_candles() -> list[Candle]:
    candles: list[Candle] = []
    for interval, step in [("5m", 0.12), ("15m", 0.28), ("1h", 0.72)]:
        for symbol in ["BTCUSDT", "ETHUSDT"]:
            base = 100.0 if symbol == "BTCUSDT" else 80.0
            for i in range(80):
                close = base + i * 0.03
                half_range = step / 2.0
                candles.append(Candle(
                    symbol=symbol,
                    interval=interval,
                    open_time=i,
                    open=close - 0.01,
                    high=close + half_range,
                    low=close - half_range,
                    close=close,
                    volume=1000.0 + i,
                ))
    return candles


class R489R7RiskGeometryTests(unittest.TestCase):
    def test_cost_r_and_break_even_formula_uses_effective_floor_risk(self) -> None:
        cfg = RiskGeometryConfig()
        metrics = compute_mode_metrics(atr_price=0.10, close=100.0, cfg=cfg)
        self.assertTrue(metrics.floor_activated)
        self.assertEqual(metrics.effective_risk_pct, 0.20)
        self.assertEqual(metrics.cost_r, 1.0)
        self.assertAlmostEqual(metrics.break_even_win_rate_percent or 0.0, 85.106383, places=6)

    def test_build_rows_preserves_no_runtime_geometry_contract(self) -> None:
        rows = build_risk_geometry_rows(synthetic_candles())
        self.assertGreater(len(rows), 0)
        warm = [r for r in rows if r.source_institutional_warmup_complete]
        self.assertGreater(len(warm), 0)
        self.assertTrue(all(r.geometry_contract_ok for r in warm))
        self.assertTrue(any(r.institutional_rma_cost_r is not None for r in warm))
        self.assertTrue(any(r.institutional_adaptive_cost_r is not None for r in warm))
        self.assertTrue(any(r.legacy_cost_r is not None for r in warm))

    def test_summary_identifies_one_hour_candidate_without_changing_parameters(self) -> None:
        cfg = RiskGeometryConfig()
        rows = build_risk_geometry_rows(synthetic_candles(), cfg=cfg)
        summary = build_summary(rows, cfg)
        one_hour_rma = [r for r in summary if r["interval"] == "1h" and r["atr_mode"] == "institutional_rma"][0]
        five_min_rma = [r for r in summary if r["interval"] == "5m" and r["atr_mode"] == "institutional_rma"][0]
        self.assertLess(one_hour_rma["median_cost_r"], five_min_rma["median_cost_r"])
        self.assertTrue(one_hour_rma["geometry_candidate_passed"])
        self.assertFalse(five_min_rma["geometry_candidate_passed"])

    def test_run_writes_memory_artifacts_and_keeps_safety_locked(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source_report = root / "source_report.json"
            source_candles = root / "source_candles.csv"
            output_dir = root / "memory_out"
            source_report.write_text(json.dumps({
                "institutional_atr_hardening_status": "INSTITUTIONAL_ATR_ENGINE_HARDENING_COMPLETED",
                "institutional_atr_hardening_decision": "INSTITUTIONAL_ATR_ENGINE_READY_FOR_RISK_GEOMETRY_INTEGRATION_DIAGNOSTIC_NO_RUNTIME_CHANGE",
                "live_public_market_data_used": True,
                "binance_public_klines_only": True,
                "request_count": 27,
                "successful_public_response_count": 27,
                "fetch_failure_count": 0,
            }), encoding="utf-8")
            with source_candles.open("w", encoding="utf-8") as f:
                f.write("symbol,interval,open_time,open,high,low,close,volume\n")
                for c in synthetic_candles():
                    f.write(f"{c.symbol},{c.interval},{c.open_time},{c.open},{c.high},{c.low},{c.close},{c.volume}\n")
            report = run_institutional_atr_risk_geometry_integration_diagnostic(
                source_report_path=source_report,
                source_candles_path=source_candles,
                output_dir=output_dir,
                overwrite_output=True,
            )
            self.assertTrue(report["r48_9_r7_diagnostic_passed"])
            self.assertFalse(report["runtime_parameters_published"])
            self.assertFalse(report["paper_order_created"])
            self.assertFalse(report["real_order_created"])
            self.assertFalse(report["paper_trading_started"])
            self.assertFalse(report["live_trading"])
            self.assertFalse(report["entry_logic_changed"])
            self.assertFalse(report["exit_logic_changed"])
            self.assertFalse(report["xgb_retrained"])
            self.assertFalse(report["sizing_modified"])
            self.assertFalse(report["symbol_filtering_changed"])
            self.assertTrue((output_dir / "r48_9_r7_atr_risk_geometry_report.json").exists())
            self.assertTrue((output_dir / "r48_9_r7_atr_risk_geometry_summary.csv").exists())
            self.assertTrue((output_dir / "r48_9_r7_atr_mode_comparison.csv").exists())


if __name__ == "__main__":
    unittest.main()
