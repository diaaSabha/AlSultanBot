import json
import tempfile
import unittest
from pathlib import Path
import importlib.util

module_path = Path(__file__).resolve().parents[1] / 'data' / 'legacy_dashboard_style_restoration_r58_1_r6b.py'
spec = importlib.util.spec_from_file_location('dashmod', module_path)
dashmod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(dashmod)

class DashboardStyleRestorationTests(unittest.TestCase):
    def test_render_html_contains_key_sections(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / 'latest_runtime_status.json').write_text(json.dumps({
                'closed_observation_count': 12,
                'open_observation_count': 3,
                'win_rate_percent': 75.0,
                'total_public_price_pnl_usd': 0.44,
                'net_r_total': 0.35,
                'regime_gate_v2_status': 'PASSED',
                'blocked_short_observation_count': 5,
                'selected_regime_v2': 'EXTREME_BULL',
                'paper_only': True,
                'public_data_only': True,
                'private_endpoint_used': False,
                'signed_request_used': False,
                'order_endpoint_used': False,
                'real_order_submitted': False,
                'live_trading': False,
                'last_heartbeat_utc': '2026-06-07T15:19:56+00:00',
            }), encoding='utf-8')
            (root / 'latest_supervised_heartbeat.json').write_text(json.dumps({
                'runner_status': 'RUNNING_REGIME_GATED_LEGACY_OBSERVATION',
                'timestamp_utc': '2026-06-07T15:19:56+00:00'
            }), encoding='utf-8')
            (root / 'r58_1_r6_open_observations.csv').write_text(
                'symbol,direction\nBTCUSDT,LONG\nBNBUSDT,LONG\nSOLUSDT,LONG\n', encoding='utf-8')
            (root / 'r58_1_r6_regime_gate_rejections.csv').write_text(
                'symbol,direction,rejection_reason\nETHUSDT,SHORT,REGIME_GATE_V2_BLOCKED_SHORT_IN_EXTREME_BULL\n', encoding='utf-8')
            (root / 'r58_1_r6_portfolio_pnl_timeseries.csv').write_text(
                'cycle_id,total_public_price_pnl_usd\n1,0\n2,0.20\n3,0.44\n', encoding='utf-8')
            (root / 'r58_1_r6_edge_breakdown.csv').write_text(
                'edge_id,wins\nEdge #1,2\nEdge #3,1\n', encoding='utf-8')
            (root / 'r58_1_r6_symbol_breakdown.csv').write_text(
                'symbol,wins\nBTCUSDT,1\nBNBUSDT,1\nSOLUSDT,1\n', encoding='utf-8')
            out = root / 'dashboard_snapshot.html'
            dashmod.render(root, out)
            text = out.read_text(encoding='utf-8')
            self.assertIn('Regime-Gated Legacy Observation Runner', text)
            self.assertIn('Closed Observations', text)
            self.assertIn('Execution Locks', text)
            self.assertIn('Regime Gate Rejections', text)
            self.assertIn('EXTREME_BULL', text)

if __name__ == '__main__':
    unittest.main()
