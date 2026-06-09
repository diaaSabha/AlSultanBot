
import csv
import json
import tempfile
import unittest
from pathlib import Path

from research.public_derivatives_walk_forward_oos_validation_r54_3 import (
    run_public_derivatives_walk_forward_oos_validation,
)


FIELDNAMES = [
    "symbol", "interval", "sample_time", "open_time_ms", "row_index", "split", "direction",
    "label", "gross_r", "net_r", "exit_reason", "regime_label", "trend_side", "range_position",
    "atr_pct", "adx_14", "rsi_14", "volume_ratio_20", "four_hour_alignment", "cost_r_estimate",
    "funding_rate_8h", "funding_zscore_30", "funding_extreme_flag", "oi_change_pct_1h",
    "oi_zscore_30", "oi_price_divergence", "ls_ratio", "ls_crowded_long", "ls_crowded_short",
    "taker_buy_ratio", "aggressive_buy_flag", "aggressive_sell_flag", "all_derivatives_available",
]


def write_csv(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=FIELDNAMES)
        writer.writeheader()
        writer.writerows(rows)


def sample_row(i, split, symbol, direction="SHORT", positive=True):
    return {
        "symbol": symbol,
        "interval": "1h",
        "sample_time": str(1_700_000_000_000 + i * 3_600_000),
        "open_time_ms": str(1_700_000_000_000 + i * 3_600_000),
        "row_index": str(i),
        "split": split,
        "direction": direction,
        "label": "1" if positive else "-1",
        "gross_r": "1.35" if positive else "-1.0",
        "net_r": "1.10" if positive else "-1.20",
        "exit_reason": "TARGET" if positive else "STOP",
        "regime_label": "TREND_BEAR" if direction == "SHORT" else "TREND_BULL",
        "trend_side": "BEAR" if direction == "SHORT" else "BULL",
        "range_position": "0.6",
        "atr_pct": "0.01",
        "adx_14": "28.0",
        "rsi_14": "55.0",
        "volume_ratio_20": "1.2",
        "four_hour_alignment": "BEARISH" if direction == "SHORT" else "BULLISH",
        "cost_r_estimate": "0.25",
        "funding_rate_8h": "0.001",
        "funding_zscore_30": "1.2",
        "funding_extreme_flag": "NEUTRAL",
        "oi_change_pct_1h": "0.002",
        "oi_zscore_30": "0.5",
        "oi_price_divergence": "NONE",
        "ls_ratio": "2.0",
        "ls_crowded_long": "true" if direction == "SHORT" else "false",
        "ls_crowded_short": "false" if direction == "SHORT" else "true",
        "taker_buy_ratio": "0.35",
        "aggressive_buy_flag": "false",
        "aggressive_sell_flag": "true" if direction == "SHORT" else "false",
        "all_derivatives_available": "true",
    }


class R54_3OOSTests(unittest.TestCase):
    def make_fixture(self, pass_oos=True):
        tmp = tempfile.TemporaryDirectory()
        root = Path(tmp.name)
        r54_1 = root / "r54_1"
        r54_2 = root / "r54_2"
        r54_1.mkdir(); r54_2.mkdir()
        r54_1.joinpath("r54_1_public_derivatives_feature_attribution_report.json").write_text(json.dumps({
            "derivative_attribution_contract_passed": True,
            "directional_sample_count": 12000,
        }), encoding="utf-8")
        rows = []
        symbols = ["BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT"]
        for i in range(8500):
            rows.append(sample_row(i, "TRAIN", symbols[i % len(symbols)], positive=(i % 2 == 0)))
        for i in range(3600):
            # 60% pass or 40% fail on holdout
            pos = (i % 10 < (6 if pass_oos else 4))
            rows.append(sample_row(9000 + i, "HOLDOUT", symbols[i % len(symbols)], positive=pos))
        write_csv(r54_1 / "r54_1_derivatives_directional_samples.csv", rows)
        r54_2.joinpath("r54_2_public_derivatives_fixed_signal_construction_report.json").write_text(json.dumps({
            "candidate_construction_contract_passed": True,
        }), encoding="utf-8")
        cand_fields = ["candidate_id", "candidate_name", "candidate_type", "rule_description", "rule_source", "train_sample_count", "train_win_rate", "train_average_net_r", "train_profit_factor_net", "oos_review_eligible"]
        with (r54_2 / "r54_2_public_derivatives_fixed_signal_candidates.csv").open("w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=cand_fields)
            writer.writeheader()
            writer.writerow({
                "candidate_id": "R54_2_CANDIDATE_TEST",
                "candidate_name": "DERIVATIVE_CROWDING_REVERSAL_SHORT",
                "candidate_type": "FIXED_DERIVATIVES_CONCEPT",
                "rule_description": "SHORT crowded long reversal",
                "rule_source": "TEST",
                "train_sample_count": "1000",
                "train_win_rate": "0.56",
                "train_average_net_r": "0.04",
                "train_profit_factor_net": "1.10",
                "oos_review_eligible": "True",
            })
        r54_2.joinpath("r54_2_candidate_rulebook.json").write_text(json.dumps({
            "rulebook_is_train_only": True,
            "holdout_used_for_candidate_selection": False,
            "candidate_rules": [{
                "candidate_name": "DERIVATIVE_CROWDING_REVERSAL_SHORT",
                "candidate_type": "FIXED_DERIVATIVES_CONCEPT",
                "rule_source": "TEST",
                "rule_description": "SHORT crowded long reversal",
                "direction": "SHORT",
                "composite": "short_crowded_long_reversal",
            }],
        }), encoding="utf-8")
        return tmp, r54_1, r54_2, root / "out"

    def test_oos_passes_without_activation(self):
        tmp, r54_1, r54_2, out = self.make_fixture(pass_oos=True)
        self.addCleanup(tmp.cleanup)
        rep = run_public_derivatives_walk_forward_oos_validation(r54_1, r54_2, out, progress=False)
        self.assertTrue(rep.oos_validation_contract_passed)
        self.assertEqual(rep.oos_validation_passed_candidate_count, 1)
        self.assertFalse(rep.paper_start_allowed)
        self.assertFalse(rep.real_order_created)
        self.assertFalse(rep.runtime_parameters_published)
        self.assertTrue(Path(rep.oos_candidate_metrics_path).exists())

    def test_oos_failure_blocks_next_acceptance(self):
        tmp, r54_1, r54_2, out = self.make_fixture(pass_oos=False)
        self.addCleanup(tmp.cleanup)
        rep = run_public_derivatives_walk_forward_oos_validation(r54_1, r54_2, out, progress=False)
        self.assertFalse(rep.oos_validation_contract_passed)
        self.assertIn("NO_PUBLIC_DERIVATIVES_CANDIDATE_PASSED_OOS_VALIDATION", rep.blocker_summary)
        self.assertEqual(rep.next_step_allowed, "R54_2A_PUBLIC_DERIVATIVES_SIGNAL_FEATURE_REBUILD_TRAIN_ONLY_REPAIR_NO_ACTIVATION")

    def test_source_requires_train_only_candidate_contract(self):
        tmp, r54_1, r54_2, out = self.make_fixture(pass_oos=True)
        self.addCleanup(tmp.cleanup)
        (r54_2 / "r54_2_public_derivatives_fixed_signal_construction_report.json").write_text(json.dumps({
            "candidate_construction_contract_passed": False,
        }), encoding="utf-8")
        rep = run_public_derivatives_walk_forward_oos_validation(r54_1, r54_2, out, progress=False)
        self.assertFalse(rep.oos_validation_contract_passed)
        self.assertIn("SOURCE_R54_2_CANDIDATE_CONSTRUCTION_CONTRACT_NOT_PASSED", rep.blocker_summary)


if __name__ == "__main__":
    unittest.main()
