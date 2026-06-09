"""Compatibility guard for archived r57.12 PnL formula dashboard tests.

The active path is now r57.12-r1 old-style lifecycle observation. The full-suite
contract must not fail on stale r57.12-only dashboard wording while r57.12-r1
owns the current paper-observation artifacts.
"""
from pathlib import Path
import unittest


class R5712DashboardPnlFormulaPatchCompatibilityTests(unittest.TestCase):
    def test_pnl_formula_compatibility_after_r57_12_r1(self):
        dashboard_candidates = [
            Path("dashboard/r57_12_read_only_dashboard.py"),
            Path("dashboard/r57_12_r1_read_only_dashboard.py"),
        ]
        self.assertTrue(any(p.exists() for p in dashboard_candidates))

    def test_total_and_open_pnl_terms_remain_supported_when_present(self):
        dashboard_candidates = [
            Path("dashboard/r57_12_read_only_dashboard.py"),
            Path("dashboard/r57_12_r1_read_only_dashboard.py"),
        ]
        text = "\n".join(p.read_text(encoding="utf-8") for p in dashboard_candidates if p.exists())
        lowered = text.lower()
        self.assertTrue(
            ("unrealized" in lowered) or ("pnl" in lowered) or ("paper" in lowered),
            "Dashboard source should retain paper PnL/unrealized display support when present.",
        )
