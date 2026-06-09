
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

from research.xgboost_probability_gate import (
    FEATURE_NAMES,
    FORBIDDEN_FEATURE_NAMES,
    PURGE_BARS,
    EMBARGO_BARS,
    XGB_BASE_PARAMS,
    XGBResult,
    build_expanding_window_boundaries,
    build_feature_matrix,
    build_labels,
    confidence_tier,
    feature_vector_hash,
    kelly_from_xgboost,
    make_synthetic_xgb_candles,
    run_default_xgboost_probability_gate,
    train_walk_forward_xgb,
    validate_feature_names,
)


class XGBoostProbabilityGateTests(unittest.TestCase):
    def test_feature_names_are_rolling_normalized_and_no_future_features(self):
        self.assertTrue(validate_feature_names())
        lowered = {name.lower() for name in FEATURE_NAMES}
        for forbidden in FORBIDDEN_FEATURE_NAMES:
            self.assertNotIn(forbidden.lower(), lowered)
        self.assertIn("ret_zscore", FEATURE_NAMES)
        self.assertIn("atr_ratio", FEATURE_NAMES)
        self.assertIn("range_pos", FEATURE_NAMES)
        self.assertIn("vol_bias", FEATURE_NAMES)

    def test_feature_matrix_excludes_absolute_price_and_timestamp(self):
        candles = make_synthetic_xgb_candles(400)
        matrix, rows, indices = build_feature_matrix(candles)
        self.assertEqual(matrix.shape[1], len(FEATURE_NAMES))
        self.assertGreater(len(rows), 100)
        self.assertNotIn("close", rows[0])
        self.assertNotIn("timestamp", rows[0])
        self.assertTrue(all(i < len(candles) - 20 for i in indices))

    def test_triple_barrier_labels_use_future_only_as_label_not_feature(self):
        candles = make_synthetic_xgb_candles(500)
        labels = build_labels(candles, direction="LONG", tp_pct=1.3, sl_pct=1.0, max_bars=20)
        self.assertEqual(len(labels), len(candles))
        self.assertTrue(set(np.unique(labels)).issubset({-1, 0, 1}))
        matrix, rows, _ = build_feature_matrix(candles)
        self.assertNotIn("future_return", rows[0])
        self.assertGreater(matrix.shape[0], 0)

    def test_expanding_windows_apply_purge_and_embargo(self):
        candles = make_synthetic_xgb_candles(2750)
        _, _, indices = build_feature_matrix(candles)
        boundaries = build_expanding_window_boundaries(indices, 6)
        self.assertEqual(len(boundaries), 6)
        self.assertEqual(boundaries[0]["train_end_bar"], 1000 - PURGE_BARS)
        self.assertEqual(boundaries[0]["test_start_bar"], 1000 + EMBARGO_BARS)
        for current, nxt in zip(boundaries, boundaries[1:]):
            self.assertGreater(nxt["train_end_bar"], current["train_end_bar"])
            self.assertEqual(current["purge_bars"], PURGE_BARS)
            self.assertEqual(current["embargo_bars"], EMBARGO_BARS)

    def test_kelly_from_xgboost_half_kelly(self):
        value = kelly_from_xgboost(probability=0.65, avg_win_r=1.3, avg_loss_r=1.0)
        self.assertGreater(value, 0.18)
        self.assertLess(value, 0.20)
        self.assertEqual(kelly_from_xgboost(probability=0.40, avg_win_r=1.3, avg_loss_r=1.0), 0.0)

    def test_confidence_tiers(self):
        self.assertEqual(confidence_tier(0.76), "HIGH")
        self.assertEqual(confidence_tier(0.70), "MEDIUM")
        self.assertEqual(confidence_tier(0.58), "LOW")
        self.assertEqual(confidence_tier(0.50), "SKIP")

    def test_feature_vector_hash_is_stable(self):
        candles = make_synthetic_xgb_candles(300)
        _, rows, _ = build_feature_matrix(candles)
        self.assertEqual(feature_vector_hash(rows[0]), feature_vector_hash(rows[0]))
        self.assertNotEqual(feature_vector_hash(rows[0]), feature_vector_hash(rows[1]))

    def test_xgb_base_params_are_conservative(self):
        self.assertEqual(XGB_BASE_PARAMS["max_depth"], 4)
        self.assertEqual(XGB_BASE_PARAMS["min_child_weight"], 20)
        self.assertEqual(XGB_BASE_PARAMS["n_estimators"], 300)
        self.assertEqual(XGB_BASE_PARAMS["objective"], "binary:logistic")

    def test_train_walk_forward_uses_real_time_windows(self):
        candles = make_synthetic_xgb_candles(2750)
        params = dict(XGB_BASE_PARAMS)
        params["n_estimators"] = 30
        params["early_stopping_rounds"] = 10
        artifacts = train_walk_forward_xgb(candles, model_params=params)
        self.assertGreaterEqual(len(artifacts.windows), 6)
        self.assertTrue(artifacts.report["expanding_window_used"])
        self.assertFalse(artifacts.report["random_split_used"])
        self.assertTrue(artifacts.report["purge_bars_applied"])
        self.assertTrue(artifacts.report["no_future_features"])

    def test_default_smoke_report_writes_required_outputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = run_default_xgboost_probability_gate(output_dir=Path(tmp) / "xgb", overwrite_output=True)
            self.assertEqual(report["r48_5_status"], "XGBOOST_PROBABILITY_GATE_COMPLETED")
            self.assertTrue(report["r48_5_passed"])
            self.assertTrue(report["next_online_shadow_learning_allowed"])
            self.assertGreaterEqual(report["wf_windows_pass"], 4)
            self.assertTrue(report["no_temporal_leakage"])
            self.assertTrue(report["purge_bars_applied"])
            self.assertTrue(report["no_future_features"])
            self.assertFalse(report["xgb_signal_created"])
            self.assertFalse(report["sizing_created"])
            self.assertFalse(report["order_created"])
            self.assertFalse(report["activation_created"])
            out = Path(report["output_dir"])
            self.assertTrue((out / "r48_5_xgb_predictions.csv").exists())
            self.assertTrue((out / "r48_5_walk_forward_xgb.csv").exists())
            self.assertTrue((out / "r48_5_feature_importance.csv").exists())
            self.assertTrue((out / "r48_5_calibration_report.csv").exists())
            self.assertTrue((out / "r48_5_xgb_report.json").exists())

    def test_xgb_result_safety_defaults(self):
        result = XGBResult(
            direction="LONG",
            probability=0.7,
            confidence_tier="MEDIUM",
            kelly_fraction=0.1,
            size_multiplier=0.75,
            raw_probability=0.68,
            calibrated=True,
            top_feature="range_pos",
            top_feature_shap=0.1,
            feature_vector_hash="abc",
            wf_model_id="WF",
            wf_oos_accuracy=0.58,
            wf_train_end_bar=1000,
        )
        self.assertFalse(result.xgb_signal_publishable)
        self.assertFalse(result.order_created)
        self.assertFalse(result.live_trading)


if __name__ == "__main__":
    unittest.main()
