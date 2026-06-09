import csv
import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path

from data.adaptive_edge_router_r59_0 import EDGE_CATALOG_R59, AdaptiveEdgeRouterR590

module_path = Path(__file__).resolve().parents[1] / "dashboard" / "regime_dashboard_branded_r59_0_r3.py"
spec = importlib.util.spec_from_file_location("r59_0_r3_dashboard", module_path)
mod = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = mod
spec.loader.exec_module(mod)


class EdgeCatalogBrandedDashboardR590R3Tests(unittest.TestCase):
    def _write_csv(self, path, rows):
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)

    def test_active_catalog_has_three_official_edges_only(self):
        edge_ids = sorted(set(edge["edge_id"] for edge in EDGE_CATALOG_R59))
        self.assertEqual(edge_ids, ["Edge #1", "Edge #2", "Edge #3"])
        self.assertFalse(any(edge["edge_id"] == "Edge #4" for edge in EDGE_CATALOG_R59))
        self.assertFalse(any(edge["edge_type"] == "MEAN_REVERSION" for edge in EDGE_CATALOG_R59))

    def test_sideways_catalog_no_edge_four(self):
        router = AdaptiveEdgeRouterR590()
        decisions = [router.route(edge, "SIDEWAYS", "SIDEWAYS", 5, 0.625) for edge in EDGE_CATALOG_R59]
        self.assertEqual(len(decisions), 4)
        self.assertFalse(any(d.edge_id == "Edge #4" for d in decisions))
        self.assertEqual(sum(1 for d in decisions if d.allowed), 2)
        self.assertEqual(sum(1 for d in decisions if d.decision == "REDUCED"), 1)
        self.assertEqual(sum(1 for d in decisions if not d.allowed), 2)

    def test_dashboard_has_logo_win_rate_and_filters_edge_four(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            (d / "latest_runtime_status.json").write_text(json.dumps({
                "detected_regime": "SIDEWAYS",
                "active_regime": "SIDEWAYS",
                "confidence_points": 5,
                "confidence_ratio": 0.625,
                "win_rate_percent": 66.6,
                "closed_observation_count": 10,
                "gross_public_price_pnl_usd": 1.1,
                "net_after_estimated_costs_pnl_usd": 0.4,
            }), encoding="utf-8")
            self._write_csv(d / "r59_0_edge_permission_ledger.csv", [
                {"cycle_id": "1", "edge_id": "Edge #2", "edge_name": "SHORT", "edge_type": "FUNDING_SHORT", "symbol": "ETHUSDT", "direction": "SHORT", "decision": "ALLOWED", "allowed": "True", "risk_multiplier": "1.0", "reason": "SIDEWAYS_ALLOW_FUNDING_SHORT"},
                {"cycle_id": "1", "edge_id": "Edge #3", "edge_name": "VOL", "edge_type": "VOLATILITY_PULLBACK", "symbol": "SOLUSDT", "direction": "LONG", "decision": "REDUCED", "allowed": "True", "risk_multiplier": "0.5", "reason": "SIDEWAYS_VOLATILITY_PULLBACK_REDUCED"},
                {"cycle_id": "1", "edge_id": "Edge #1", "edge_name": "TREND", "edge_type": "TREND_BULL_LONG", "symbol": "BTCUSDT", "direction": "LONG", "decision": "BLOCKED", "allowed": "False", "risk_multiplier": "0", "reason": "SIDEWAYS_BLOCK_TREND_CHASE"},
                {"cycle_id": "1", "edge_id": "Edge #4", "edge_name": "MR", "edge_type": "MEAN_REVERSION", "symbol": "XRPUSDT", "direction": "LONG", "decision": "ALLOWED", "allowed": "True", "risk_multiplier": "1", "reason": "OLD"},
            ])
            self._write_csv(d / "r59_0_regime_transition_ledger.csv", [
                {"cycle_id": "1", "timestamp": "x", "previous_regime": "UNKNOWN", "detected_regime": "SIDEWAYS", "active_regime": "SIDEWAYS", "confidence_points": "5", "confidence_ratio": "0.625", "transition_accepted": "True", "rejection_reason": "INITIAL", "cooldown_remaining": "10", "confirmation_cycles_remaining": "0", "active_run_length": "1"}
            ])
            (d / "r59_0_cost_report_only.json").write_text(json.dumps({"estimated_total_cost_usd": 1.0}), encoding="utf-8")
            out = d / "dash.html"
            summary = mod.render_dashboard(d, out)
            self.assertTrue(out.exists())
            html = out.read_text(encoding="utf-8")
            self.assertIn("Win Rate", html)
            self.assertIn("LOGO", html.upper())
            self.assertEqual(summary["allowed_edge_count"], 1)
            self.assertEqual(summary["reduced_edge_count"], 1)
            self.assertEqual(summary["blocked_edge_count"], 1)
            self.assertTrue(summary["edge_4_removed_from_active_catalog"])
            self.assertFalse(summary["mean_reversion_active"])

if __name__ == "__main__":
    unittest.main()
