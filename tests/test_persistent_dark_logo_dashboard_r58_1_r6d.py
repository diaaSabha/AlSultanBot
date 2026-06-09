
import json
import tempfile
import unittest
import importlib.util
from pathlib import Path

module_path = Path(__file__).resolve().parents[1] / "data" / "persistent_dark_logo_dashboard_r58_1_r6d.py"
spec = importlib.util.spec_from_file_location("dashmod", module_path)
dashmod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(dashmod)


class PersistentDarkLogoDashboardTests(unittest.TestCase):
    def test_dark_dashboard_embeds_logo_and_forces_dark(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "latest_runtime_status.json").write_text(json.dumps({
                "closed_observation_count": 27,
                "open_observation_count": 3,
                "win_rate_percent": 62.96,
                "total_public_price_pnl_usd": 0.562065,
                "net_r_total": 0.49649,
                "regime_gate_v2_status": "PASSED",
                "blocked_short_observation_count": 10,
                "selected_regime_v2": "EXTREME_BULL",
                "paper_only": True,
                "public_data_only": True,
                "private_endpoint_used": False,
                "signed_request_used": False,
                "order_endpoint_used": False,
                "real_order_submitted": False,
                "live_trading": False,
            }), encoding="utf-8")
            (root / "latest_supervised_heartbeat.json").write_text(json.dumps({
                "runner_status": "RUNNING_REGIME_GATED_LEGACY_OBSERVATION"
            }), encoding="utf-8")
            (root / "r58_1_r6_portfolio_pnl_timeseries.csv").write_text(
                "cycle_id,total_public_price_pnl_usd\n1,0\n2,0.2\n3,0.56\n", encoding="utf-8")
            (root / "r58_1_r6_open_observations.csv").write_text("symbol,direction\nBTCUSDT,LONG\n", encoding="utf-8")
            (root / "r58_1_r6_regime_gate_rejections.csv").write_text("symbol,direction,rejection_reason\nETHUSDT,SHORT,BLOCKED\n", encoding="utf-8")
            logo = root / "logo.png"
            logo.write_bytes(b"fake-image")
            out = root / "dashboard_dark.html"
            dashmod.render(root, out, logo, mirror_snapshot=False)
            s = out.read_text(encoding="utf-8")
            self.assertIn("background: var(--bg0) !important", s)
            self.assertIn("data:image/png;base64", s)
            self.assertIn("Regime Gate Rejections", s)
            self.assertIn("EXTREME_BULL", s)


if __name__ == "__main__":
    unittest.main()
