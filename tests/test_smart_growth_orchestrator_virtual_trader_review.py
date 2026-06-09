from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from research.smart_growth_orchestrator_virtual_trader_review import (
    DecisionStackPolicy,
    evaluate_candidate,
    load_candidate_records,
    run_smart_growth_orchestrator_virtual_trader_review,
)


class SmartGrowthOrchestratorVirtualTraderReviewTests(unittest.TestCase):
    def test_loads_candidates_from_csv_and_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            csv_path = root / "selected_trades.csv"
            with csv_path.open("w", encoding="utf-8", newline="") as handle:
                writer = csv.DictWriter(handle, fieldnames=["symbol", "timeframe", "profit_factor", "win_rate_percent", "net_pnl_points"])
                writer.writeheader()
                writer.writerow({"symbol": "BTCUSDT", "timeframe": "1h", "profit_factor": "2.0", "win_rate_percent": "60", "net_pnl_points": "100"})
            json_path = root / "summary.json"
            json_path.write_text(json.dumps({"records": [{"symbol": "ETHUSDT", "timeframe": "4h", "profit_factor": 1.5, "win_rate_percent": 55}]}), encoding="utf-8")

            candidates = load_candidate_records([root], max_records=10)
            self.assertEqual(len(candidates), 2)
            self.assertEqual(candidates[0].symbol, "BTCUSDT")
            self.assertEqual(candidates[1].symbol, "ETHUSDT")

    def test_evaluate_candidate_returns_review_only_flags(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "candidate.json").write_text(json.dumps({
                "symbol": "BTCUSDT",
                "timeframe": "1h",
                "opportunity_score": 0.9,
                "market_context_score": 0.8,
                "risk_score": 0.2,
                "capital_score": 0.8,
                "leverage_score": 0.5,
                "exit_quality_score": 0.8,
                "confidence": 0.8,
            }), encoding="utf-8")
            candidate = load_candidate_records([root], max_records=1)[0]
            decision = evaluate_candidate(candidate, DecisionStackPolicy())
            self.assertIn(decision.final_decision, {"PAPER_TRADE_REVIEW_ONLY", "SCALE_REVIEW_ONLY", "WATCH_REVIEW_ONLY", "SKIP_REVIEW_ONLY"})
            self.assertTrue(decision.no_real_order_request_created)
            self.assertTrue(decision.no_real_order_submitted)

    def test_run_creates_report_and_artifacts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            inputs = root / "inputs"
            outputs = root / "outputs"
            inputs.mkdir()
            (inputs / "rule_selection_objective_selected_trades.csv").write_text(
                "symbol,timeframe,profit_factor,win_rate_percent,net_pnl_points,max_drawdown_percent\n"
                "BTCUSDT,1h,2.5,62,200,4\n"
                "ETHUSDT,4h,1.2,51,20,8\n",
                encoding="utf-8",
            )
            report = run_smart_growth_orchestrator_virtual_trader_review([inputs], outputs, overwrite=True)
            self.assertEqual(report["smart_growth_orchestrator_decision"], "SMART_GROWTH_ORCHESTRATOR_VIRTUAL_TRADER_REVIEW_READY_FOR_REVIEW")
            self.assertEqual(report["input_candidate_count"], 2)
            self.assertTrue((outputs / "smart_growth_orchestrator_virtual_trader_review_report.json").exists())
            self.assertTrue((outputs / "smart_growth_orchestrator_virtual_trader_decisions.csv").exists())

    def test_run_holds_when_no_candidates(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            inputs = root / "inputs"
            outputs = root / "outputs"
            inputs.mkdir()
            report = run_smart_growth_orchestrator_virtual_trader_review([inputs], outputs, overwrite=True)
            self.assertEqual(report["smart_growth_orchestrator_decision"], "SMART_GROWTH_ORCHESTRATOR_VIRTUAL_TRADER_REVIEW_HELD_FOR_UPSTREAM_INPUTS")
            self.assertIn("NO_UPSTREAM_CANDIDATE_RECORDS_FOUND", report["blocker_summary"])

    def test_policy_is_review_only_no_activation(self) -> None:
        policy = DecisionStackPolicy()
        self.assertGreater(policy.paper_trade_threshold, policy.watch_threshold)
        self.assertGreater(policy.scale_threshold, policy.paper_trade_threshold)

    def test_module_source_contains_governance_locks(self) -> None:
        source = Path("research/smart_growth_orchestrator_virtual_trader_review.py").read_text(encoding="utf-8")
        self.assertIn('"next_paperbroker_activation_allowed": False', source)
        self.assertIn('"next_live_readiness_allowed": False', source)
        self.assertIn('"real_order_request_created": False', source)
        self.assertIn('"real_order_submitted": False', source)
        self.assertIn('"network_used": False', source)


if __name__ == "__main__":
    unittest.main()
