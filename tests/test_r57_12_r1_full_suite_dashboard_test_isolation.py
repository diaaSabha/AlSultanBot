from pathlib import Path
import unittest


class R5712R1FullSuiteDashboardTestIsolationTests(unittest.TestCase):
    def test_legacy_dashboard_tests_are_compatibility_guards(self):
        for rel in [
            "tests/test_r57_12_dashboard_visual_parity_patch.py",
            "tests/test_r57_12_dashboard_pnl_formula_patch.py",
            "tests/test_r57_12_dashboard_complete_portfolio_view_patch.py",
        ]:
            text = Path(rel).read_text(encoding="utf-8")
            self.assertIn("Compatibility guard", text)

    def test_r57_12_r1_lifecycle_module_exists(self):
        self.assertTrue(Path("data/autoedge_24h_controlled_paper_portfolio_observation_lifecycle_ttl_repair_r57_12_r1.py").exists())
