from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from research.candidate_sample_expansion_diversification_sensitivity import (
    run_candidate_sample_expansion_diversification_sensitivity,
    run_default_candidate_sample_expansion_diversification_sensitivity,
)
from tools.audit_step_r13_16_candidate_sample_expansion import run_audit


class CandidateSampleExpansionDiversificationSensitivityTests(unittest.TestCase):
    def _write_csv(self, path, rows):
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)

    def _baseline(self, root):
        baseline = root / "memory" / "market_state_source_injection_rebuild"
        baseline.mkdir(parents=True)
        (baseline / "candidate_market_state_rebuild_report.json").write_text(json.dumps({
            "market_state_source_injection_rebuild_decision": "MARKET_STATE_SOURCE_INJECTION_REBUILD_READY_FOR_CANDIDATE_QUALITY_RERUN"
        }), encoding="utf-8")

    def _rows(self, count=600, diverse=True):
        rows = []
        symbols = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "LINKUSDT"]
        timeframes = ["15m", "1h", "4h"]
        states = ["BREAKOUT_EXPANSION", "RANGE_MEAN_REVERSION", "TRENDING_UP_ROTATION"]
        for i in range(count):
            rows.append({
                "lifecycle_id": f"L{i}",
                "symbol": symbols[i % len(symbols)] if diverse else "BTCUSDT",
                "timeframe": timeframes[i % len(timeframes)] if diverse else "1h",
                "market_state": states[i % len(states)] if diverse else "BREAKOUT_EXPANSION",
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

    def test_expansion_passes_with_large_diverse_real_rows(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            memory = root / "memory"
            self._baseline(root)
            self._write_csv(memory / "large_real_source.csv", self._rows(600, diverse=True))
            report = run_candidate_sample_expansion_diversification_sensitivity(
                memory_dir=memory,
                baseline_dir=memory / "market_state_source_injection_rebuild",
                output_dir=root / "out",
                overwrite=True,
                config={
                    "minimum_expanded_record_count": 500,
                    "target_expanded_record_count": 600,
                    "minimum_expanded_candidate_count": 100,
                    "maximum_expanded_candidate_count": 400,
                    "minimum_candidate_state_count_for_diversification": 2,
                    "maximum_top_state_share_percent": 85.0,
                    "maximum_top_symbol_share_percent": 60.0,
                    "maximum_top_timeframe_share_percent": 80.0,
                    "maximum_scan_csv_files": 20,
                    "maximum_rows_per_csv": 1000,
                },
            )
            self.assertTrue(report["candidate_sample_expansion_sensitivity_passed"], report)
            self.assertTrue(report["diversification_improved_by_sample_expansion"], report)
            self.assertFalse(report["threshold_changed"])
            self.assertFalse(report["score_weights_changed"])
            self.assertFalse(report["paper_execution_enabled"])

    def test_expansion_holds_when_sample_is_too_small(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            memory = root / "memory"
            self._baseline(root)
            self._write_csv(memory / "small_source.csv", self._rows(50, diverse=True))
            report = run_candidate_sample_expansion_diversification_sensitivity(
                memory_dir=memory,
                baseline_dir=memory / "market_state_source_injection_rebuild",
                output_dir=root / "out",
                overwrite=True,
                config={
                    "minimum_expanded_record_count": 500,
                    "target_expanded_record_count": 600,
                    "minimum_expanded_candidate_count": 100,
                    "maximum_scan_csv_files": 20,
                    "maximum_rows_per_csv": 1000,
                },
            )
            self.assertFalse(report["candidate_sample_expansion_sensitivity_passed"])
            self.assertIn("INSUFFICIENT_EXPANDED_RECORD_COUNT", report["blocker_summary"])

    def test_threshold_and_weights_are_not_changed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            memory = root / "memory"
            self._baseline(root)
            self._write_csv(memory / "large_source.csv", self._rows(600, diverse=True))
            report = run_candidate_sample_expansion_diversification_sensitivity(
                memory_dir=memory,
                baseline_dir=memory / "market_state_source_injection_rebuild",
                output_dir=root / "out",
                overwrite=True,
                config={
                    "minimum_expanded_record_count": 500,
                    "target_expanded_record_count": 600,
                    "minimum_expanded_candidate_count": 100,
                    "maximum_expanded_candidate_count": 400,
                    "maximum_scan_csv_files": 20,
                    "maximum_rows_per_csv": 1000,
                },
            )
            self.assertEqual(report["selected_threshold_used"], 0.70)
            self.assertFalse(report["threshold_changed"])
            self.assertFalse(report["score_weights_changed"])

    def test_audit_passes(self):
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS", report)

    def test_default_runner_exists(self):
        self.assertTrue(callable(run_default_candidate_sample_expansion_diversification_sensitivity))


if __name__ == "__main__":
    unittest.main()
