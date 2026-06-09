from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from research import fixed_signal_candidate_construction_r53_2 as mod


def _write_source(tmp: Path, *, good_contract: bool = True) -> None:
    tmp.mkdir(parents=True, exist_ok=True)
    report = {
        "version": "0.45.7.53-r53.1",
        "r53_1_decision": "LABEL_FIRST_FEATURE_ATTRIBUTION_READY_FOR_FIXED_SIGNAL_CONSTRUCTION_NO_ACTIVATION",
        "attribution_contract_passed": good_contract,
        "next_step_allowed": "R53_2_FIXED_SIGNAL_CANDIDATE_CONSTRUCTION_TRAIN_ONLY_NO_ACTIVATION",
        "information_bars_used": False,
        "price_extension_signal_used": False,
        "paper_start_allowed": False,
        "real_order_created": False,
    }
    (tmp / "r53_1_label_first_feature_attribution_report.json").write_text(json.dumps(report), encoding="utf-8")
    fields = [
        "symbol", "interval", "sample_time", "open_time_ms", "row_index", "chronological_rank",
        "chronological_count", "split", "direction", "label", "gross_r", "net_r", "exit_reason", "close",
        "ema_gap_pct", "trend_side", "range_position", "range_width_pct", "momentum_3_pct", "momentum_12_pct",
        "atr_pct", "adx_14", "plus_di_14", "minus_di_14", "rsi_14", "volume_ratio_20",
        "quote_volume_ratio_20", "four_hour_alignment", "regime_label", "cost_r_estimate",
        "original_r48_reference_direction", "original_r48_reference_score",
    ]
    rows = []
    symbols = ["BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT"]
    for i in range(40):
        direction = "LONG" if i % 2 == 0 else "SHORT"
        symbol = symbols[i % len(symbols)]
        rows.append({
            "symbol": symbol,
            "interval": "1h",
            "sample_time": f"2026-01-01T{i:02d}:00:00Z",
            "open_time_ms": 1700000000000 + i * 3600000,
            "row_index": i,
            "chronological_rank": i,
            "chronological_count": 50,
            "split": "TRAIN",
            "direction": direction,
            "label": 1,
            "gross_r": 1.35,
            "net_r": 0.85,
            "exit_reason": "TARGET_FIRST",
            "close": 100.0,
            "ema_gap_pct": 0.01 if direction == "LONG" else -0.01,
            "trend_side": "BULL" if direction == "LONG" else "BEAR",
            "range_position": 0.50,
            "range_width_pct": 0.03,
            "momentum_3_pct": 0.01 if direction == "LONG" else -0.01,
            "momentum_12_pct": 0.02 if direction == "LONG" else -0.02,
            "atr_pct": 0.006,
            "adx_14": 31,
            "plus_di_14": 30 if direction == "LONG" else 10,
            "minus_di_14": 10 if direction == "LONG" else 30,
            "rsi_14": 52 if direction == "LONG" else 48,
            "volume_ratio_20": 1.35,
            "quote_volume_ratio_20": 1.30,
            "four_hour_alignment": "BULL_ALIGNED" if direction == "LONG" else "BEAR_ALIGNED",
            "regime_label": "TREND_BULL" if direction == "LONG" else "TREND_BEAR",
            "cost_r_estimate": 0.30,
            "original_r48_reference_direction": direction,
            "original_r48_reference_score": 0.62,
        })
    # Holdout rows intentionally terrible. They must be ignored by r53.2.
    for i in range(20):
        direction = "LONG" if i % 2 == 0 else "SHORT"
        symbol = symbols[i % len(symbols)]
        rows.append({
            "symbol": symbol,
            "interval": "1h",
            "sample_time": f"2026-02-01T{i:02d}:00:00Z",
            "open_time_ms": 1705000000000 + i * 3600000,
            "row_index": 100 + i,
            "chronological_rank": 40 + i,
            "chronological_count": 60,
            "split": "HOLDOUT",
            "direction": direction,
            "label": -1,
            "gross_r": -1.0,
            "net_r": -1.4,
            "exit_reason": "STOP_FIRST",
            "close": 100.0,
            "ema_gap_pct": 0.01,
            "trend_side": "BULL",
            "range_position": 0.50,
            "range_width_pct": 0.03,
            "momentum_3_pct": 0.01,
            "momentum_12_pct": 0.02,
            "atr_pct": 0.006,
            "adx_14": 31,
            "plus_di_14": 30,
            "minus_di_14": 10,
            "rsi_14": 52,
            "volume_ratio_20": 1.35,
            "quote_volume_ratio_20": 1.30,
            "four_hour_alignment": "BULL_ALIGNED" if direction == "LONG" else "BEAR_ALIGNED",
            "regime_label": "TREND_BULL" if direction == "LONG" else "TREND_BEAR",
            "cost_r_estimate": 0.30,
            "original_r48_reference_direction": direction,
            "original_r48_reference_score": 0.62,
        })
    with (tmp / "r53_1_directional_label_samples.csv").open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    # Minimal train-only attribution file for seed review.
    attr_fields = [
        "split", "condition_family", "condition_value", "direction", "sample_count", "win_rate",
        "average_net_r", "profit_factor_net", "symbol_count", "top_symbol_share",
    ]
    with (tmp / "r53_1_feature_attribution.csv").open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=attr_fields)
        writer.writeheader()
        writer.writerow({
            "split": "TRAIN", "condition_family": "FIXED_ADX_VOLUME_MTF_GATE",
            "condition_value": "ADX_GE_25_VOL_GE_1_10X_4H_ALIGNED", "direction": "BOTH",
            "sample_count": 40, "win_rate": 1.0, "average_net_r": 0.85,
            "profit_factor_net": 999.0, "symbol_count": 4, "top_symbol_share": 0.25,
        })
        writer.writerow({
            "split": "HOLDOUT", "condition_family": "FIXED_ADX_VOLUME_MTF_GATE",
            "condition_value": "ADX_GE_25_VOL_GE_1_10X_4H_ALIGNED", "direction": "BOTH",
            "sample_count": 20, "win_rate": 0.0, "average_net_r": -1.4,
            "profit_factor_net": 0.0, "symbol_count": 4, "top_symbol_share": 0.25,
        })


class R53_2_FixedSignalCandidateConstructionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.old_min_source = mod.MIN_SOURCE_DIRECTIONAL_SAMPLES
        self.old_min_train = mod.MIN_TRAIN_SAMPLES
        self.old_min_candidate = mod.MIN_CANDIDATE_TRAIN_SAMPLES
        self.old_min_symbols = mod.MIN_CANDIDATE_SYMBOL_COUNT
        mod.MIN_SOURCE_DIRECTIONAL_SAMPLES = 10
        mod.MIN_TRAIN_SAMPLES = 10
        mod.MIN_CANDIDATE_TRAIN_SAMPLES = 10
        mod.MIN_CANDIDATE_SYMBOL_COUNT = 4

    def tearDown(self) -> None:
        mod.MIN_SOURCE_DIRECTIONAL_SAMPLES = self.old_min_source
        mod.MIN_TRAIN_SAMPLES = self.old_min_train
        mod.MIN_CANDIDATE_TRAIN_SAMPLES = self.old_min_candidate
        mod.MIN_CANDIDATE_SYMBOL_COUNT = self.old_min_symbols

    def test_r53_2_constructs_candidates_from_train_only(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            source = Path(td) / "source"
            out = Path(td) / "out"
            _write_source(source)
            report = mod.run_fixed_signal_candidate_construction(source_dir=source, output_dir=out)
            self.assertTrue(report.candidate_construction_contract_passed)
            self.assertTrue(report.train_only_candidate_construction_used)
            self.assertFalse(report.holdout_metrics_calculated)
            self.assertGreaterEqual(report.oos_review_eligible_candidate_count, 1)
            with (out / "r53_2_fixed_signal_candidates.csv").open("r", encoding="utf-8") as fh:
                rows = list(csv.DictReader(fh))
            eligible = [r for r in rows if r["oos_review_eligible"] == "True"]
            self.assertTrue(eligible)
            # Holdout rows are negative, so candidate eligibility confirms holdout was not used.
            self.assertTrue(all(float(r["train_average_net_r"]) > 0 for r in eligible))
            with (out / "r53_2_train_candidate_samples.csv").open("r", encoding="utf-8") as fh:
                sample_rows = list(csv.DictReader(fh))
            self.assertTrue(sample_rows)
            self.assertTrue(all(r["split"] == "TRAIN" for r in sample_rows))

    def test_r53_2_blocks_bad_source_contract(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            source = Path(td) / "source"
            out = Path(td) / "out"
            _write_source(source, good_contract=False)
            report = mod.run_fixed_signal_candidate_construction(source_dir=source, output_dir=out)
            self.assertFalse(report.candidate_construction_contract_passed)
            self.assertIn("SOURCE_R53_1_ATTRIBUTION_CONTRACT_NOT_PASSED", report.blocker_summary)
            self.assertFalse(report.paper_start_allowed)
            self.assertFalse(report.real_order_created)

    def test_r53_2_boundaries_are_locked(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            source = Path(td) / "source"
            out = Path(td) / "out"
            _write_source(source)
            report = mod.run_fixed_signal_candidate_construction(source_dir=source, output_dir=out)
            self.assertFalse(report.network_used)
            self.assertFalse(report.public_network_requests_executed)
            self.assertFalse(report.information_bars_used)
            self.assertFalse(report.price_extension_signal_used)
            self.assertFalse(report.r50_r51_signal_used)
            self.assertFalse(report.paper_start_allowed)
            self.assertFalse(report.runtime_parameters_published)
            self.assertFalse(report.live_trading)


if __name__ == "__main__":
    unittest.main()
