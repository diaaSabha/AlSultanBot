from __future__ import annotations

import csv
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from research import adaptive_market_intelligence_report_reader as reader


class AdaptiveMarketIntelligenceReportReaderTests(unittest.TestCase):
    def test_config_is_report_reader_only(self) -> None:
        cfg = json.loads(Path("config/adaptive_market_intelligence_report_reader.json").read_text(encoding="utf-8"))
        self.assertEqual(cfg["version"], "0.45.4.2")
        self.assertFalse(cfg["governance"]["strategy_runtime_enabled"])
        self.assertFalse(cfg["governance"]["paper_trading_enabled"])
        self.assertIn("adaptive_selector_decisions.csv", cfg["required_source_files"])

    def test_decision_explanations_tag_allowed_and_disabled_cells(self) -> None:
        selector = [
            {"strategy_family": "A", "market_state": "TREND", "selector_decision": "ALLOW", "selector_reason": "ALLOW_FOR_RESEARCH_REVIEW"},
            {"strategy_family": "B", "market_state": "RISK", "selector_decision": "DISABLE", "selector_reason": "MARKET_STATE_DEFENSIVE"},
        ]
        perf = [
            {"strategy_family": "A", "market_state": "TREND", "event_count": "50", "expectancy_bps": "7", "profit_factor": "1.2", "positive_share_percent": "42", "sl_hit_share_percent": "30"},
            {"strategy_family": "B", "market_state": "RISK", "event_count": "50", "expectancy_bps": "-2", "profit_factor": "0.7", "positive_share_percent": "30", "sl_hit_share_percent": "60"},
        ]
        health = [{"strategy_family": "A", "market_state": "TREND", "health_status": "HEALTHY"}]
        risk = [{"strategy_family": "A", "market_state": "TREND", "risk_multiplier_review": "1.0", "max_leverage_review_only": "3.0", "risk_governor_reason": "HEALTHY_RESEARCH_CELL"}]
        recal = [{"strategy_family": "A", "market_state": "TREND", "recalibration_action": "KEEP_AND_MONITOR"}]
        rows = reader._decision_explanations(selector, perf, health, risk, recal)
        self.assertEqual(rows[0]["explainability_tag"], "ALLOWED_AND_HEALTHY_RESEARCH_CELL")
        self.assertEqual(rows[1]["explainability_tag"], "DISABLED_BY_DEFENSIVE_MARKET_STATE")

    def test_run_blocks_when_source_missing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            cfg = {
                "source_adaptive_market_intelligence_directory": str(tmp_path / "missing"),
                "required_source_files": ["adaptive_market_intelligence_report.json"],
                "output_directory": str(tmp_path / "out"),
                "explainability_review": {
                    "minimum_allowed_cell_count": 1,
                    "maximum_allowed_share_percent": 35.0,
                    "minimum_disabled_cell_count": 1,
                    "minimum_recalibration_cell_count": 1,
                    "require_allowed_cells_have_health": True,
                    "require_allowed_cells_have_risk_review": True,
                    "require_disabled_reason_summary": True,
                    "require_market_state_distribution": True,
                    "require_no_runtime_unlock": True,
                },
                "governance": {
                    "strategy_runtime_enabled": False,
                    "paper_trading_enabled": False,
                    "live_trading_enabled": False,
                    "real_order_request_created": False,
                    "network_used": False,
                },
            }
            cfg_path = tmp_path / "cfg.json"
            cfg_path.write_text(json.dumps(cfg), encoding="utf-8")
            with patch.object(reader, "CONFIG_PATH", cfg_path), patch.object(reader, "OUTPUT_ROOT", tmp_path / "out"):
                report = reader.run_default_adaptive_market_intelligence_report_reader(overwrite=True)
            self.assertFalse(report["source_files_present"])
            self.assertFalse(report["explainability_review_passed"])

    def test_run_with_minimal_valid_source(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "src"
            source.mkdir()
            (source / "adaptive_market_intelligence_report.json").write_text(json.dumps({
                "adaptive_market_intelligence_status": "ADAPTIVE_MARKET_INTELLIGENCE_MEGA_STEP_COMPLETED",
                "adaptive_market_intelligence_decision": "ADAPTIVE_MARKET_INTELLIGENCE_RESEARCH_FOUNDATION_READY_FOR_REVIEW",
                "canonical_dataset_passed": True,
                "dataset_file_count": 27,
                "strategy_candidate_event_count": 100,
                "strategy_regime_cell_count": 2,
                "adaptive_selector_allow_count": 1,
                "adaptive_selector_disable_count": 1,
                "recalibration_required_cell_count": 1,
                "strategy_runtime_enabled": False,
                "paper_trading_enabled": False,
                "live_trading_enabled": False,
                "market_state_distribution": {"TRENDING_UP_ROTATION": 10, "LOW_EDGE_NO_TRADE": 20}
            }), encoding="utf-8")
            def write_csv(name: str, rows: list[dict[str, object]]) -> None:
                with (source / name).open("w", encoding="utf-8", newline="") as handle:
                    fields = list(rows[0].keys()) if rows else ["empty"]
                    writer = csv.DictWriter(handle, fieldnames=fields)
                    writer.writeheader(); writer.writerows(rows)
            write_csv("canonical_dataset_manifest.csv", [{"symbol": "BTCUSDT", "timeframe": "1h"}])
            write_csv("market_state_timeseries.csv", [{"market_state": "TRENDING_UP_ROTATION"}])
            write_csv("strategy_family_library.csv", [{"strategy_family": "A"}])
            write_csv("adaptive_strategy_candidate_events.csv", [{"strategy_family": "A", "market_state": "TRENDING_UP_ROTATION"}])
            write_csv("strategy_regime_performance_matrix.csv", [
                {"strategy_family": "A", "market_state": "TRENDING_UP_ROTATION", "event_count": 50, "expectancy_bps": 8, "profit_factor": 1.2, "positive_share_percent": 45, "sl_hit_share_percent": 30},
                {"strategy_family": "B", "market_state": "LOW_EDGE_NO_TRADE", "event_count": 50, "expectancy_bps": -1, "profit_factor": 0.8, "positive_share_percent": 35, "sl_hit_share_percent": 60},
            ])
            write_csv("adaptive_selector_decisions.csv", [
                {"strategy_family": "A", "market_state": "TRENDING_UP_ROTATION", "selector_decision": "ALLOW", "selector_reason": "ALLOW_FOR_RESEARCH_REVIEW"},
                {"strategy_family": "B", "market_state": "LOW_EDGE_NO_TRADE", "selector_decision": "DISABLE", "selector_reason": "MARKET_STATE_DEFENSIVE"},
            ])
            write_csv("online_strategy_health_monitor.csv", [{"strategy_family": "A", "market_state": "TRENDING_UP_ROTATION", "health_status": "HEALTHY"}])
            write_csv("risk_leverage_governor_review.csv", [{"strategy_family": "A", "market_state": "TRENDING_UP_ROTATION", "risk_multiplier_review": 1, "max_leverage_review_only": 3, "risk_governor_reason": "HEALTHY_RESEARCH_CELL"}])
            write_csv("recalibration_loop_plan.csv", [{"strategy_family": "A", "market_state": "TRENDING_UP_ROTATION", "recalibration_action": "KEEP_AND_MONITOR"}])
            cfg = json.loads(Path("config/adaptive_market_intelligence_report_reader.json").read_text(encoding="utf-8"))
            cfg["source_adaptive_market_intelligence_directory"] = str(source)
            cfg["explainability_review"]["maximum_allowed_share_percent"] = 60.0
            cfg_path = root / "cfg.json"
            cfg_path.write_text(json.dumps(cfg), encoding="utf-8")
            with patch.object(reader, "CONFIG_PATH", cfg_path), patch.object(reader, "OUTPUT_ROOT", root / "out"):
                report = reader.run_default_adaptive_market_intelligence_report_reader(overwrite=True)
            self.assertTrue(report["explainability_review_passed"])
            self.assertEqual(report["allowed_cell_count"], 1)
            self.assertEqual(report["disabled_cell_count"], 1)


if __name__ == "__main__":
    unittest.main()
