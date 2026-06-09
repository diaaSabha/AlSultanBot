from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from data.autoedge_long_counter_edge_catalog_review_r57_3 import (
    CATALOG_CSV,
    SOURCE_HOLDOUT_CANDIDATES_CSV,
    REPORT_NAME,
    SOURCE_REPORT_NAME,
    SOURCE_TRAIN_CANDIDATES_CSV,
    build_candidate_reviews,
    run_review,
)


class R57LongCounterEdgeCatalogReviewTests(unittest.TestCase):
    def write_json(self, path: Path, payload):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload), encoding="utf-8")

    def write_csv(self, path: Path, rows):
        path.parent.mkdir(parents=True, exist_ok=True)
        keys = []
        for row in rows:
            for key in row:
                if key not in keys:
                    keys.append(key)
        with path.open("w", encoding="utf-8", newline="") as fh:
            writer = csv.DictWriter(fh, fieldnames=keys)
            writer.writeheader()
            writer.writerows(rows)

    def source_payload(self):
        return {
            "r57_2_passed": True,
            "r57_2_decision": "R57_2_DATA_ENRICHMENT_COMPLETED_READY_FOR_LONG_COUNTER_EDGE_CATALOG_REVIEW_NO_ACTIVATION",
            "source_ready_for_data_enrichment": True,
            "source_short_delta_exposure_detected": True,
            "source_long_counter_edge_required": True,
            "source_max_drawdown_r": 35.956781,
            "long_counter_edge_candidate_found": True,
        }

    def test_run_review_selects_best_validated_candidate(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            memory = root / "memory" / "auto_edge_discovery_engine_r56"
            self.write_json(memory / SOURCE_REPORT_NAME, self.source_payload())
            train_rows = [
                {"candidate_id": "C1", "family": "funding_compression_reversal_long", "constraints": "funding_negative_pressure>=0.7", "source": "test", "train_event_count": 200, "train_win_rate_percent": 51, "train_avg_net_r": 0.04, "train_profit_factor": 1.12, "train_candidate_selected": "true"},
                {"candidate_id": "C2", "family": "short_squeeze_reversal_long", "constraints": "short_squeeze_proxy>=0.8", "source": "test", "train_event_count": 190, "train_win_rate_percent": 55, "train_avg_net_r": 0.08, "train_profit_factor": 1.30, "train_candidate_selected": "true"},
            ]
            holdout_rows = [
                {"candidate_id": "C1", "family": "funding_compression_reversal_long", "constraints": "funding_negative_pressure>=0.7", "source": "test", "holdout_event_count": 75, "holdout_win_rate_percent": 50, "holdout_avg_net_r": 0.03, "holdout_profit_factor": 1.08, "holdout_candidate_validated": "true"},
                {"candidate_id": "C2", "family": "short_squeeze_reversal_long", "constraints": "short_squeeze_proxy>=0.8", "source": "test", "holdout_event_count": 70, "holdout_win_rate_percent": 58, "holdout_avg_net_r": 0.07, "holdout_profit_factor": 1.25, "holdout_candidate_validated": "true"},
            ]
            self.write_csv(memory / SOURCE_TRAIN_CANDIDATES_CSV, train_rows)
            self.write_csv(memory / SOURCE_HOLDOUT_CANDIDATES_CSV, holdout_rows)
            report = run_review(root, memory, overwrite=True)
            self.assertTrue(report["r57_3_passed"])
            self.assertEqual(report["selected_candidate_id"], "C2")
            self.assertTrue((memory / REPORT_NAME).exists())
            self.assertTrue((memory / CATALOG_CSV).exists())

    def test_source_missing_blocks(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            memory = root / "memory" / "auto_edge_discovery_engine_r56"
            report = run_review(root, memory, overwrite=True)
            self.assertFalse(report["r57_3_passed"])
            self.assertIn("SOURCE_R57_2_REPORT_MISSING", report["blocker_summary"])

    def test_forbidden_candidate_not_selected(self):
        source = self.source_payload()
        rows = [
            {"candidate_id": "BAD", "family": "short_squeeze_reversal_long", "constraints": "best_net_r>=0", "source": "test", "holdout_event_count": 50, "holdout_win_rate_percent": 80, "holdout_avg_net_r": 1.0, "holdout_profit_factor": 9.0, "holdout_candidate_validated": "true"}
        ]
        reviews = build_candidate_reviews(rows, rows, source)
        self.assertEqual(len(reviews), 1)
        self.assertFalse(reviews[0].catalog_candidate_selected)
        self.assertGreater(reviews[0].forbidden_token_count, 0)

    def test_safety_flags_remain_false(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            memory = root / "memory" / "auto_edge_discovery_engine_r56"
            self.write_json(memory / SOURCE_REPORT_NAME, self.source_payload())
            row = {"candidate_id": "C1", "family": "short_squeeze_reversal_long", "constraints": "short_squeeze_proxy>=0.8", "source": "test", "train_event_count": 200, "train_win_rate_percent": 55, "train_avg_net_r": 0.08, "train_profit_factor": 1.30, "holdout_event_count": 70, "holdout_win_rate_percent": 58, "holdout_avg_net_r": 0.07, "holdout_profit_factor": 1.25, "holdout_candidate_validated": "true", "train_candidate_selected": "true"}
            self.write_csv(memory / SOURCE_TRAIN_CANDIDATES_CSV, [row])
            self.write_csv(memory / SOURCE_HOLDOUT_CANDIDATES_CSV, [row])
            report = run_review(root, memory, overwrite=True)
            self.assertFalse(report["paper_order_request_created"])
            self.assertFalse(report["real_order_request_created"])
            self.assertFalse(report["real_order_submitted"])
            self.assertFalse(report["live_trading"])
            self.assertFalse(report["network_used"])


if __name__ == "__main__":
    unittest.main()
