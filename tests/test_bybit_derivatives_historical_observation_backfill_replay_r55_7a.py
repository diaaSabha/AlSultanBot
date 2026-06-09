
import csv
import json
import tempfile
import unittest
from pathlib import Path

from research.bybit_derivatives_historical_observation_backfill_replay_r55_7a import (
    run_bybit_derivatives_historical_observation_backfill_replay,
)


def _write_csv(path: Path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


class R557AHistoricalBackfillReplayTests(unittest.TestCase):
    def _fixture(self, root: Path):
        r55_2 = root / "r55_2"
        r55_3 = root / "r55_3"
        r55_4 = root / "r55_4"
        r55_6 = root / "r55_6"
        for d in (r55_2, r55_3, r55_4, r55_6):
            d.mkdir(parents=True, exist_ok=True)
        candidate_id = "R55_3_CANDIDATE_02_SEED_BYBIT_REGIME_X_FUNDING_VOLATILE_TRANSITION|FUNDING_POSITIVE_EXTREME_SHORT"
        rows = []
        for i in range(620):
            rows.append({
                "symbol": ["BTCUSDT","ETHUSDT","BNBUSDT","SOLUSDT","XRPUSDT","ADAUSDT"][i % 6],
                "interval": "1h",
                "sample_time": str(1700000000000 + i*3600000),
                "open_time_ms": str(1700000000000 + i*3600000),
                "row_index": str(i),
                "chronological_rank": str(i),
                "chronological_count": "620",
                "split": "TRAIN" if i < 430 else "HOLDOUT",
                "direction": "SHORT",
                "label": "1" if i % 100 < 54 else "-1",
                "gross_r": "1.0" if i % 100 < 54 else "-1.0",
                "net_r": "0.12" if i % 100 < 54 else "-0.10",
                "exit_reason": "TP" if i % 100 < 54 else "SL",
                "close": "100.0",
                "regime_label": "VOLATILE_TRANSITION",
                "trend_side": "DOWN",
                "range_position": "0.5",
                "atr_pct": "0.02",
                "adx_14": "25",
                "rsi_14": "55",
                "volume_ratio_20": "1.1",
                "four_hour_alignment": "UNKNOWN",
                "cost_r_estimate": "0.25",
                "bybit_oi": "1000000",
                "bybit_oi_change_pct_1h": "0.01",
                "bybit_oi_zscore_30": "0.3",
                "bybit_oi_change_zscore_30": "0.4",
                "bybit_oi_price_divergence": "UNKNOWN",
                "bybit_long_short_account_ratio": "1.10",
                "bybit_account_ratio_zscore_30": "0.3",
                "bybit_crowded_long_flag": "False",
                "bybit_crowded_short_flag": "False",
                "bybit_funding_rate_8h": "0.0007",
                "bybit_funding_zscore_30": "1.25",
                "bybit_funding_extreme_positive_flag": "True",
                "bybit_funding_extreme_negative_flag": "False",
                "bybit_all_derivatives_available": "True",
                "source_derivatives_exchange": "BYBIT_PUBLIC_LINEAR",
            })
        # Add non-matching rows so source minimum can be tested with low target override.
        for i in range(620, 100500):
            r = dict(rows[0])
            r["open_time_ms"] = str(1700000000000 + i*3600000)
            r["sample_time"] = r["open_time_ms"]
            r["row_index"] = str(i)
            r["chronological_rank"] = str(i)
            r["direction"] = "LONG"
            r["bybit_funding_zscore_30"] = "0.0"
            r["bybit_funding_extreme_positive_flag"] = "False"
            r["split"] = "TRAIN" if i < 70000 else "HOLDOUT"
            rows.append(r)
        _write_csv(r55_2 / "r55_2_bybit_derivatives_directional_samples.csv", rows)
        candidate_name = "SEED_BYBIT_REGIME_X_FUNDING_VOLATILE_TRANSITION|FUNDING_POSITIVE_EXTREME_SHORT"
        (r55_3 / "r55_3_candidate_rulebook.json").write_text(json.dumps({"candidate_rules":[{
            "candidate_name": candidate_name,
            "composite":"single_seed",
            "condition_family":"bybit_direction_x_funding",
            "condition_value":"SHORT|FUNDING_POSITIVE_EXTREME",
            "direction":"SHORT",
        }]}), encoding="utf-8")
        _write_csv(r55_3 / "r55_3_bybit_derivatives_fixed_signal_candidates.csv", [{
            "candidate_id": candidate_id,
            "candidate_name": candidate_name,
            "oos_review_eligible": "True",
        }])
        (r55_4 / "r55_4_bybit_derivatives_walk_forward_oos_validation_report.json").write_text(json.dumps({"best_oos_candidate_id": candidate_id}), encoding="utf-8")
        (r55_6 / "r55_6_bybit_derivatives_operator_signoff_controlled_paper_observation_report.json").write_text(json.dumps({
            "operator_signed_off": True,
            "controlled_paper_observation_allowed_now": True,
            "approved_source_signal_id": candidate_id,
            "approved_source_signal_family":"VOLATILE_TRANSITION_FUNDING_EXTREME_SHORT",
            "approved_source_signal_direction":"SHORT",
        }), encoding="utf-8")
        return r55_2, r55_3, r55_4, r55_6

    def test_backfill_reaches_target_and_writes_separate_ledger(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            r55_2, r55_3, r55_4, r55_6 = self._fixture(root)
            report = run_bybit_derivatives_historical_observation_backfill_replay(
                r55_2_source_dir=r55_2,
                r55_3_source_dir=r55_3,
                r55_4_source_dir=r55_4,
                r55_6_source_dir=r55_6,
                output_dir=root / "out",
                overwrite_output=True,
                target_observations=500,
                window_count=6,
            )
            self.assertTrue(report.backfill_target_reached)
            self.assertTrue(report.historical_backfill_contract_passed)
            self.assertGreaterEqual(report.historical_backfill_observation_count, 500)
            self.assertTrue(report.candidate_rule_resolver_r1_used)
            self.assertFalse(report.approved_signal_fallback_used)
            self.assertEqual(report.resolved_rule_candidate_name, "SEED_BYBIT_REGIME_X_FUNDING_VOLATILE_TRANSITION|FUNDING_POSITIVE_EXTREME_SHORT")
            self.assertFalse(report.live_observation_replaced)
            self.assertFalse(report.live_ledger_modified)
            self.assertFalse(report.paper_order_created)
            self.assertTrue(Path(report.historical_backfill_ledger_path).exists())

    def test_requires_operator_signoff(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            r55_2, r55_3, r55_4, r55_6 = self._fixture(root)
            (r55_6 / "r55_6_bybit_derivatives_operator_signoff_controlled_paper_observation_report.json").write_text(json.dumps({
                "operator_signed_off": False,
                "controlled_paper_observation_allowed_now": False,
            }), encoding="utf-8")
            report = run_bybit_derivatives_historical_observation_backfill_replay(
                r55_2_source_dir=r55_2,
                r55_3_source_dir=r55_3,
                r55_4_source_dir=r55_4,
                r55_6_source_dir=r55_6,
                output_dir=root / "out",
                overwrite_output=True,
                target_observations=500,
            )
            self.assertFalse(report.historical_backfill_contract_passed)
            self.assertIn("SOURCE_R55_6_OPERATOR_NOT_SIGNED_OFF", report.blocker_summary)

    def test_no_network_or_order_boundaries(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            r55_2, r55_3, r55_4, r55_6 = self._fixture(root)
            report = run_bybit_derivatives_historical_observation_backfill_replay(
                r55_2_source_dir=r55_2,
                r55_3_source_dir=r55_3,
                r55_4_source_dir=r55_4,
                r55_6_source_dir=r55_6,
                output_dir=root / "out",
                overwrite_output=True,
                target_observations=500,
            )
            self.assertFalse(report.public_network_requests_executed)
            self.assertFalse(report.network_used)
            self.assertFalse(report.api_key_required)
            self.assertFalse(report.private_endpoint_used)
            self.assertFalse(report.order_endpoint_used)
            self.assertFalse(report.real_order_created)
            self.assertFalse(report.runtime_parameters_published)


if __name__ == "__main__":
    unittest.main()
