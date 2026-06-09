from __future__ import annotations

import csv
import tempfile
import unittest
from pathlib import Path

from research.expansion_source_discovery_large_sample_builder import (
    run_default_expansion_source_discovery_large_sample_builder,
    run_expansion_source_discovery_large_sample_builder,
)
from tools.audit_step_r13_16_r2_expansion_source_discovery import run_audit


class ExpansionSourceDiscoveryLargeSampleBuilderTests(unittest.TestCase):
    def _write_csv(self, path, rows):
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)

    def _records(self, count=600):
        rows = []
        symbols = ["BTCUSDT", "ETHUSDT", "SOLUSDT"]
        timeframes = ["15m", "1h", "4h"]
        states = ["BREAKOUT_EXPANSION", "RANGE_MEAN_REVERSION", "TRENDING_UP_ROTATION"]
        for i in range(count):
            rows.append({
                "symbol": symbols[i % len(symbols)],
                "timeframe": timeframes[i % len(timeframes)],
                "market_state": states[i % len(states)],
                "calibrated_entry_score": "0.72" if i % 2 == 0 else "0.68",
                "momentum_score": "0.70",
                "trend_score": "0.72",
                "breakout_score": "0.74",
                "volume_score": "0.69",
                "liquidity_score": "0.78",
                "volatility_score": "0.66",
                "regime_score": "0.71",
                "orderflow_proxy_score": "0.63",
                "conviction_score": "0.67",
                "risk_context_score": "0.68",
                "rr_quality_score": "0.76",
                "noise_penalty_score": "0.10",
            })
        return rows

    def test_builder_uses_record_files_and_excludes_portfolio_summary(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            memory = root / "memory"
            self._write_csv(memory / "portfolio_summary.csv", [{
                "symbol": "PORTFOLIO",
                "timeframe": "PORTFOLIO",
                "calibrated_entry_score": "0.99",
            }])
            self._write_csv(memory / "runtime_component_records.csv", self._records(600))
            report = run_expansion_source_discovery_large_sample_builder(
                memory_dir=memory,
                output_dir=root / "out",
                overwrite=True,
                config={
                    "target_large_sample_record_count": 600,
                    "minimum_large_sample_record_count": 500,
                    "minimum_candidate_count_after_threshold": 100,
                    "minimum_usable_rows_per_file": 100,
                    "maximum_scan_csv_files": 20,
                    "maximum_rows_per_source_file": 1000,
                },
            )
            self.assertTrue(report["large_sample_builder_passed"], report)
            self.assertGreaterEqual(report["large_sample_record_count"], 500)
            self.assertNotEqual(report["dominant_symbol"], "PORTFOLIO")
            self.assertTrue(report["portfolio_summary_sources_excluded"])
            self.assertFalse(report["paper_execution_enabled"])

    def test_builder_holds_when_no_record_sources_exist(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            memory = root / "memory"
            self._write_csv(memory / "portfolio_summary.csv", [{
                "symbol": "PORTFOLIO",
                "timeframe": "PORTFOLIO",
                "calibrated_entry_score": "0.99",
            }])
            report = run_expansion_source_discovery_large_sample_builder(
                memory_dir=memory,
                output_dir=root / "out",
                overwrite=True,
                config={
                    "target_large_sample_record_count": 600,
                    "minimum_large_sample_record_count": 500,
                    "minimum_candidate_count_after_threshold": 100,
                    "minimum_usable_rows_per_file": 100,
                    "maximum_scan_csv_files": 20,
                    "maximum_rows_per_source_file": 1000,
                },
            )
            self.assertFalse(report["large_sample_builder_passed"])
            self.assertIn("INSUFFICIENT_LARGE_SAMPLE_RECORD_COUNT", report["blocker_summary"])

    def test_audit_passes(self):
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS", report)

    def test_default_runner_exists(self):
        self.assertTrue(callable(run_default_expansion_source_discovery_large_sample_builder))


if __name__ == "__main__":
    unittest.main()
