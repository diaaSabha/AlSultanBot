import csv
import json
import tempfile
import unittest
from pathlib import Path

from research.candidate_gate_breakeven_review_r53_2b import run_candidate_gate_breakeven_review


def write_csv(path: Path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


class R53_2BGateReviewTests(unittest.TestCase):
    def test_detects_candidate_between_dynamic_and_fixed_gate(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            r532 = root / "r53_2"
            r530 = root / "r53_0"
            out = root / "out"
            r532.mkdir(); r530.mkdir()
            (r532 / "r53_2_fixed_signal_candidate_construction_report.json").write_text(json.dumps({
                "version": "0.45.7.53-r53.2",
                "r53_2_decision": "FIXED_SIGNAL_CANDIDATE_CONSTRUCTION_HELD_TRAIN_CANDIDATE_NOT_READY_NO_ACTIVATION",
                "holdout_metrics_calculated": False,
            }), encoding="utf-8")
            (r530 / "r53_0_label_first_signal_quality_rebuild_report.json").write_text(json.dumps({
                "median_cost_r_estimate": 0.25429567,
            }), encoding="utf-8")
            write_csv(r532 / "r53_2_fixed_signal_candidates.csv", [{
                "candidate_id": "C1", "candidate_family": "F", "train_sample_count": "1000",
                "train_win_rate": "0.490", "train_average_net_r": "0.01", "train_profit_factor_net": "1.02",
                "train_average_cost_r": "0.254", "train_symbol_count": "6", "train_top_symbol_share": "0.2",
                "oos_review_eligible": "False", "blocker_summary": "TRAIN_WIN_RATE_BELOW_CANDIDATE_GATE",
            }])
            report = run_candidate_gate_breakeven_review(r532, r530, out, overwrite_output=True)
            self.assertTrue(report["gate_recalibration_required"])
            self.assertEqual(report["next_step_allowed"], "R53_2C_DYNAMIC_BREAKEVEN_GATE_RECALIBRATION_NO_ACTIVATION")
            self.assertFalse(report["paper_start_allowed"])

    def test_confirms_ohlcv_ceiling_when_all_below_dynamic_gate(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            r532 = root / "r53_2"
            r530 = root / "r53_0"
            out = root / "out"
            r532.mkdir(); r530.mkdir()
            (r532 / "r53_2_fixed_signal_candidate_construction_report.json").write_text(json.dumps({
                "version": "0.45.7.53-r53.2",
                "r53_2_decision": "FIXED_SIGNAL_CANDIDATE_CONSTRUCTION_HELD_TRAIN_CANDIDATE_NOT_READY_NO_ACTIVATION",
                "holdout_metrics_calculated": False,
            }), encoding="utf-8")
            (r530 / "r53_0_label_first_signal_quality_rebuild_report.json").write_text(json.dumps({"median_cost_r_estimate": 0.25429567}), encoding="utf-8")
            write_csv(r532 / "r53_2_fixed_signal_candidates.csv", [{
                "candidate_id": "C1", "candidate_family": "F", "train_sample_count": "1000",
                "train_win_rate": "0.470", "train_average_net_r": "-0.02", "train_profit_factor_net": "0.95",
                "train_average_cost_r": "0.254", "train_symbol_count": "6", "train_top_symbol_share": "0.2",
                "oos_review_eligible": "False", "blocker_summary": "TRAIN_WIN_RATE_BELOW_CANDIDATE_GATE",
            }])
            report = run_candidate_gate_breakeven_review(r532, r530, out, overwrite_output=True)
            self.assertTrue(report["ohlcv_ceiling_confirmed_by_r53_2_candidates"])
            self.assertEqual(report["next_step_allowed"], "R54_0_PUBLIC_DERIVATIVES_FEATURE_EXPANSION_NO_ACTIVATION")

if __name__ == "__main__":
    unittest.main()
