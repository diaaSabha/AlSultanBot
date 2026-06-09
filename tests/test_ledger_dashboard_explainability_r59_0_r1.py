
import csv
import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path

module_path = Path(__file__).resolve().parents[1] / "dashboard" / "regime_dashboard_explainability_r59_0_r1.py"
spec = importlib.util.spec_from_file_location("r59_0_r1_dashboard", module_path)
mod = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = mod
spec.loader.exec_module(mod)


class LedgerDashboardExplainabilityR590R1Tests(unittest.TestCase):
    def _write_csv(self, path, rows):
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)

    def test_summary_counts_allowed_reduced_blocked(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            (d / "latest_runtime_status.json").write_text(json.dumps({
                "detected_regime": "EXTREME_BULL",
                "active_regime": "EXTREME_BULL",
                "confidence_points": 8,
                "max_points": 8,
                "confidence_ratio": 1.0,
                "cooldown_remaining": 0,
                "confirmation_cycles_remaining": 0,
                "gross_public_price_pnl_usd": 1.0,
                "net_after_estimated_costs_pnl_usd": -1.0,
            }), encoding="utf-8")
            self._write_csv(d / "r59_0_edge_permission_ledger.csv", [
                {"cycle_id": "10", "edge_id": "Edge #1", "edge_name": "TREND", "edge_type": "TREND_BULL_LONG", "symbol": "BTCUSDT", "direction": "LONG", "decision": "ALLOWED", "allowed": "True", "risk_multiplier": "1.0", "reason": "ALLOW_LONG"},
                {"cycle_id": "10", "edge_id": "Edge #4", "edge_name": "MR", "edge_type": "MEAN_REVERSION", "symbol": "XRPUSDT", "direction": "LONG", "decision": "REDUCED", "allowed": "True", "risk_multiplier": "0.5", "reason": "REDUCED_50"},
                {"cycle_id": "10", "edge_id": "Edge #2", "edge_name": "SHORT", "edge_type": "FUNDING_SHORT", "symbol": "ETHUSDT", "direction": "SHORT", "decision": "BLOCKED", "allowed": "False", "risk_multiplier": "0", "reason": "EXTREME_BULL_BLOCK_SHORT"},
            ])
            self._write_csv(d / "r59_0_regime_transition_ledger.csv", [
                {"cycle_id": "10", "timestamp": "x", "previous_regime": "BULL", "detected_regime": "EXTREME_BULL", "active_regime": "EXTREME_BULL", "confidence_points": "8", "confidence_ratio": "1.0", "transition_accepted": "True", "rejection_reason": "CONFIRMED", "cooldown_remaining": "0", "confirmation_cycles_remaining": "0", "active_run_length": "10"}
            ])
            (d / "r59_0_cost_report_only.json").write_text(json.dumps({"estimated_total_cost_usd": 2.0}), encoding="utf-8")
            out = d / "dash.html"
            summary = mod.render_dashboard(d, out)
            self.assertEqual(summary["allowed_edge_count"], 1)
            self.assertEqual(summary["reduced_edge_count"], 1)
            self.assertEqual(summary["blocked_edge_count"], 1)
            self.assertEqual(summary["blocked_short_count"], 1)
            self.assertFalse(summary["runner_logic_changed"])
            self.assertFalse(summary["private_endpoint_used"])
            self.assertTrue(out.exists())

    def test_missing_sources_reports_blocker(self):
        with tempfile.TemporaryDirectory() as td:
            summary = mod.build_summary(Path(td))
            self.assertIn("R59_0_SOURCE_OUTPUTS_MISSING", summary["blocker_summary"])
            self.assertTrue(summary["ui_report_only"])
            self.assertFalse(summary["runner_logic_changed"])


if __name__ == "__main__":
    unittest.main()
