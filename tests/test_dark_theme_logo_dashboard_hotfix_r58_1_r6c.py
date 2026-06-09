import json, tempfile, unittest, importlib.util
from pathlib import Path

module_path = Path(__file__).resolve().parents[1] / 'data' / 'dark_theme_logo_dashboard_hotfix_r58_1_r6c.py'
spec = importlib.util.spec_from_file_location('dashmod', module_path)
dashmod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(dashmod)

class DashboardDarkThemeLogoTests(unittest.TestCase):
    def test_render_outputs_dark_theme_and_logo(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root/'latest_runtime_status.json').write_text(json.dumps({
                'closed_observation_count': 27,
                'open_observation_count': 3,
                'win_rate_percent': 62.96,
                'total_public_price_pnl_usd': 0.562,
                'net_r_total': 0.449,
                'regime_gate_v2_status': 'PASSED',
                'blocked_short_observation_count': 10,
                'selected_regime_v2': 'EXTREME_BULL',
                'paper_only': True,
                'public_data_only': True,
                'private_endpoint_used': False,
                'signed_request_used': False,
                'order_endpoint_used': False,
                'real_order_submitted': False,
                'live_trading': False,
                'last_heartbeat_utc': '2026-06-07T15:28:08+00:00',
            }), encoding='utf-8')
            (root/'latest_supervised_heartbeat.json').write_text(json.dumps({'runner_status':'RUNNING'}), encoding='utf-8')
            (root/'r58_1_r6_portfolio_pnl_timeseries.csv').write_text('cycle_id,total_public_price_pnl_usd\n1,0\n2,0.2\n3,0.56\n', encoding='utf-8')
            (root/'r58_1_r6_open_observations.csv').write_text('symbol,direction\nBTCUSDT,LONG\n', encoding='utf-8')
            (root/'r58_1_r6_regime_gate_rejections.csv').write_text('symbol,direction\nETHUSDT,SHORT\n', encoding='utf-8')
            (root/'r58_1_r6_edge_breakdown.csv').write_text('edge_id,wins\nEdge #1,2\n', encoding='utf-8')
            (root/'r58_1_r6_symbol_breakdown.csv').write_text('symbol,wins\nBTCUSDT,1\n', encoding='utf-8')
            logo = root/'logo.png'; logo.write_bytes(b'fakepng')
            out = root/'dashboard_snapshot.html'
            dashmod.render(root, out, logo)
            txt = out.read_text(encoding='utf-8')
            self.assertIn('radial-gradient', txt)
            self.assertIn('alsultan_trading_logo.png', txt)
            self.assertIn('Execution Locks', txt)
            self.assertTrue((root/'alsultan_trading_logo.png').exists())

if __name__ == '__main__':
    unittest.main()
