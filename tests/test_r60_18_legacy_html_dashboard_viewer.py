import tempfile
import unittest
from pathlib import Path
from unittest import mock

from data import r60_18_legacy_html_dashboard_viewer as mod
from tools.audit_r60_18_legacy_html_dashboard_viewer import run_audit


class R6018LegacyHtmlDashboardViewerTests(unittest.TestCase):
    def test_audit_passes(self):
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS")
        self.assertEqual(report["fail_count"], 0)

    def test_install_dashboard_writes_index_html(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            with mock.patch.object(mod, "R60_ROOT", root), \
                 mock.patch.object(mod, "DASHBOARD_DIR", root / "r60_18_dashboard_latest"), \
                 mock.patch.object(mod, "HTML_PATH", root / "r60_18_dashboard_latest" / "index.html"), \
                 mock.patch.object(mod, "STATUS_PATH", root / "r60_18_dashboard_latest" / "latest_runtime_status.json"), \
                 mock.patch.object(mod, "FALLBACK_STATUS_PATH", root / "r60_18_latest_runtime_status.json"), \
                 mock.patch.object(mod, "SOURCE_OF_TRUTH_PATH", root / "r60_18_dashboard_latest" / "dashboard_viewer_source_of_truth.json"):
                report = mod.install_dashboard()
                html = (root / "r60_18_dashboard_latest" / "index.html").read_text(encoding="utf-8")
                self.assertIn("AL SULTAN TRADING", html)
                self.assertIn("latest_runtime_status.json", html)
                self.assertIn("Strict vs Observation", html)
                self.assertTrue((root / "r60_18_dashboard_latest" / "dashboard_viewer_source_of_truth.json").exists())
                self.assertFalse(report["real_order_submitted"])
                self.assertFalse(report["live_trading"])

    def test_template_has_required_cards(self):
        self.assertIn("Session PnL", mod.HTML_TEMPLATE)
        self.assertIn("Win Rate", mod.HTML_TEMPLATE)
        self.assertIn("Observation Entries", mod.HTML_TEMPLATE)


if __name__ == "__main__":
    unittest.main()
