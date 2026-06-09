import csv
import json
import tempfile
import unittest
from pathlib import Path

from research.public_derivatives_fixed_signal_construction_r54_2 import (
    run_public_derivatives_fixed_signal_construction,
)


def _write_source(tmp: Path, with_edge: bool = True) -> Path:
    src = tmp / "src"
    src.mkdir(parents=True, exist_ok=True)
    (src / "r54_1_public_derivatives_feature_attribution_report.json").write_text(json.dumps({
        "r54_1_decision": "PUBLIC_DERIVATIVES_FEATURE_ATTRIBUTION_READY_FOR_CANDIDATE_CONSTRUCTION_NO_ACTIVATION",
        "derivative_attribution_contract_passed": True,
        "directional_sample_count": 13000,
    }), encoding="utf-8")
    fields = [
        "symbol", "interval", "sample_time", "open_time_ms", "row_index", "split", "direction",
        "label", "gross_r", "net_r", "exit_reason", "regime_label", "trend_side", "range_position",
        "atr_pct", "adx_14", "rsi_14", "volume_ratio_20", "four_hour_alignment", "cost_r_estimate",
        "funding_rate_8h", "funding_zscore_30", "funding_extreme_flag", "oi_change_pct_1h",
        "oi_zscore_30", "oi_price_divergence", "ls_ratio", "ls_crowded_long", "ls_crowded_short",
        "taker_buy_ratio", "aggressive_buy_flag", "aggressive_sell_flag", "all_derivatives_available",
    ]
    symbols = ["BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT", "XRPUSDT", "DOGEUSDT", "ADAUSDT", "TRXUSDT", "LINKUSDT"]
    rows = []
    for i in range(13000):
        split = "TRAIN" if i < 9100 else "HOLDOUT"
        symbol = symbols[i % len(symbols)]
        is_edge = with_edge and split == "TRAIN" and i < 900
        direction = "SHORT" if is_edge else ("LONG" if i % 2 == 0 else "SHORT")
        # 62% winners for the train-only derivative crowding seed; weak background otherwise.
        if is_edge:
            label = 1 if (i % 100) < 62 else -1
            net_r = 0.85 if label > 0 else -0.62
            funding_flag = "CROWDED_LONG"
            ls_crowded_long = "True"
            aggressive_buy = "True"
            taker_ratio = "0.66"
            ls_ratio = "2.10"
        else:
            label = 1 if (i % 100) < 43 else -1
            net_r = 0.55 if label > 0 else -0.62
            funding_flag = "NEUTRAL"
            ls_crowded_long = "False"
            aggressive_buy = "False"
            taker_ratio = "0.51"
            ls_ratio = "1.05"
        rows.append({
            "symbol": symbol,
            "interval": "1h",
            "sample_time": str(1_700_000_000_000 + i * 3600_000),
            "open_time_ms": str(1_700_000_000_000 + i * 3600_000),
            "row_index": str(i),
            "split": split,
            "direction": direction,
            "label": str(label),
            "gross_r": str(net_r + 0.20),
            "net_r": str(net_r),
            "exit_reason": "TARGET" if label > 0 else "STOP",
            "regime_label": "TREND_BEAR" if direction == "SHORT" else "TREND_BULL",
            "trend_side": "BEAR" if direction == "SHORT" else "BULL",
            "range_position": "0.55",
            "atr_pct": "0.006",
            "adx_14": "28",
            "rsi_14": "52",
            "volume_ratio_20": "1.25",
            "four_hour_alignment": "BEAR" if direction == "SHORT" else "BULL",
            "cost_r_estimate": "0.24",
            "funding_rate_8h": "0.0008" if is_edge else "0.0001",
            "funding_zscore_30": "1.5" if is_edge else "0.1",
            "funding_extreme_flag": funding_flag,
            "oi_change_pct_1h": "0.006" if is_edge else "0.001",
            "oi_zscore_30": "1.1" if is_edge else "0.0",
            "oi_price_divergence": "PRICE_UP_OI_UP" if is_edge else "NONE",
            "ls_ratio": ls_ratio,
            "ls_crowded_long": ls_crowded_long,
            "ls_crowded_short": "False",
            "taker_buy_ratio": taker_ratio,
            "aggressive_buy_flag": aggressive_buy,
            "aggressive_sell_flag": "False",
            "all_derivatives_available": "True",
        })
    with (src / "r54_1_derivatives_directional_samples.csv").open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    return src


class R54_2_PublicDerivativesFixedSignalConstructionTests(unittest.TestCase):
    def test_constructs_train_only_candidates_and_reserves_holdout(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            src = _write_source(tmp, with_edge=True)
            out = tmp / "out"
            report = run_public_derivatives_fixed_signal_construction(source_dir=src, output_dir=out)
            self.assertTrue(report.source_r54_1_report_loaded)
            self.assertTrue(report.train_only_candidate_construction_used)
            self.assertFalse(report.holdout_metrics_calculated)
            self.assertFalse(report.holdout_used_for_candidate_selection)
            self.assertGreater(report.holdout_sample_count_ignored, 3000)
            self.assertGreater(report.viable_train_condition_seed_count, 0)
            self.assertGreater(report.oos_review_eligible_candidate_count, 0)
            self.assertTrue(report.candidate_construction_contract_passed)
            self.assertEqual(report.next_step_allowed, "R54_3_PUBLIC_DERIVATIVES_WALK_FORWARD_OOS_VALIDATION_NO_ACTIVATION")
            self.assertFalse(report.paper_start_allowed)
            self.assertFalse(report.real_order_created)
            self.assertFalse(report.runtime_parameters_published)
            self.assertTrue((out / "r54_2_public_derivatives_fixed_signal_candidates.csv").exists())
            self.assertTrue((out / "r54_2_candidate_rulebook.json").exists())

    def test_holds_when_no_train_candidate_is_eligible(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            src = _write_source(tmp, with_edge=False)
            out = tmp / "out"
            report = run_public_derivatives_fixed_signal_construction(source_dir=src, output_dir=out)
            self.assertFalse(report.candidate_construction_contract_passed)
            self.assertEqual(report.oos_review_eligible_candidate_count, 0)
            self.assertIn("NO_TRAIN_ONLY_PUBLIC_DERIVATIVES_CANDIDATE_ELIGIBLE_FOR_OOS_REVIEW", report.blocker_summary)
            self.assertEqual(report.next_step_allowed, "R54_2A_PUBLIC_DERIVATIVES_SIGNAL_FEATURE_REBUILD_TRAIN_ONLY_REPAIR_NO_ACTIVATION")
            self.assertFalse(report.paper_trading_started)

    def test_source_contract_failure_blocks_candidate_construction(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            src = tmp / "src"
            src.mkdir(parents=True, exist_ok=True)
            (src / "r54_1_public_derivatives_feature_attribution_report.json").write_text(json.dumps({
                "derivative_attribution_contract_passed": False,
                "directional_sample_count": 0,
            }), encoding="utf-8")
            with (src / "r54_1_derivatives_directional_samples.csv").open("w", newline="", encoding="utf-8") as fh:
                writer = csv.DictWriter(fh, fieldnames=["symbol", "interval", "split", "direction", "label", "net_r"])
                writer.writeheader()
            report = run_public_derivatives_fixed_signal_construction(source_dir=src, output_dir=tmp / "out")
            self.assertFalse(report.candidate_construction_contract_passed)
            self.assertIn("SOURCE_R54_1_ATTRIBUTION_CONTRACT_NOT_PASSED", report.blocker_summary)
            self.assertEqual(report.next_step_allowed, "R54_2_SOURCE_CONTRACT_REVIEW_NO_ACTIVATION")


if __name__ == "__main__":
    unittest.main()
