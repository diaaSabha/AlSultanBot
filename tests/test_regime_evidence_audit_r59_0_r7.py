import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from data.regime_evidence_audit_r59_0_r7 import build_parser, run_once, classify
from dashboard.legacy_branded_dashboard_r59_0_r4b import render_dashboard

SAMPLE_TICKERS = [
    {"symbol":"BTCUSDT","priceChangePercent":"0.40","lastPrice":"65000"},
    {"symbol":"ETHUSDT","priceChangePercent":"-0.20","lastPrice":"3400"},
    {"symbol":"BNBUSDT","priceChangePercent":"0.10","lastPrice":"600"},
    {"symbol":"SOLUSDT","priceChangePercent":"0.60","lastPrice":"150"},
    {"symbol":"XRPUSDT","priceChangePercent":"-0.10","lastPrice":"0.5"},
    {"symbol":"ADAUSDT","priceChangePercent":"0.05","lastPrice":"0.4"},
    {"symbol":"DOGEUSDT","priceChangePercent":"-0.30","lastPrice":"0.12"},
    {"symbol":"LINKUSDT","priceChangePercent":"0.20","lastPrice":"15"},
]

class RegimeEvidenceAuditR590R7Tests(unittest.TestCase):
    def test_classify_sideways_from_low_mixed_move(self):
        metrics = {"btc_24h_change_percent":0.4,"average_abs_24h_move_percent":0.25,"max_abs_24h_move_percent":0.6,"market_breadth_up_count":2,"market_breadth_down_count":2,"market_breadth_flat_count":4}
        regime, reasons, scores = classify(metrics)
        self.assertEqual(regime, "SIDEWAYS")
        self.assertIn("BTC_MOVE_SMALL", reasons)
        self.assertGreaterEqual(scores["sideways_score"], 4)

    def test_run_once_writes_evidence_and_dashboard_reads_it(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            (d / "latest_runtime_status.json").write_text(json.dumps({"detected_regime":"SIDEWAYS","active_regime":"SIDEWAYS","confidence_points":5,"confidence_ratio":0.625}), encoding="utf-8")
            (d / "latest_supervised_heartbeat.json").write_text(json.dumps({"cycle_id":1,"heartbeat_state":"ACTIVE"}), encoding="utf-8")
            # Required dashboard CSV shells
            for name in ["r59_0_r4_open_observations.csv","r59_0_r4_closed_observations.csv","r59_0_r4_cost_hold_ledger.csv","r59_0_r4_portfolio_pnl_timeseries.csv","r59_0_r4_regime_transition_ledger.csv","r59_0_r4_edge_permission_ledger.csv","r59_0_r4_edge_rejections.csv"]:
                (d/name).write_text("", encoding="utf-8")
            args = build_parser().parse_args(["--dashboard-dir", str(d), "--output", str(d/"r59_0_regime_evidence_latest.json"), "--history", str(d/"r59_0_regime_evidence_history.csv"), "--allow-public-network"])
            with patch("data.regime_evidence_audit_r59_0_r7.fetch_public_24h", return_value=SAMPLE_TICKERS):
                ev = run_once(args)
            self.assertTrue(ev["evidence_available"])
            self.assertEqual(ev["evidence_regime"], "SIDEWAYS")
            out = d / "dash.html"
            s = render_dashboard(d, out)
            self.assertTrue(s["source_regime_evidence_loaded"])
            html = out.read_text(encoding="utf-8")
            self.assertIn("Regime Evidence Audit", html)
            self.assertIn("BTC 24H %", html)
            self.assertIn("Evidence Regime", html)

if __name__ == "__main__":
    unittest.main()
