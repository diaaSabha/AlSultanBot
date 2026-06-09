from __future__ import annotations

import importlib
import unittest
from pathlib import Path

from tools.audit_exit_rr_optimization_integrity_audit import run_audit


class ExitRROptimizationIntegrityStaticTests(unittest.TestCase):
    def test_audit_passes(self) -> None:
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS", report)

    def test_engine_imports(self) -> None:
        module = importlib.import_module("research.exit_rr_optimization_integrity_engine")
        self.assertTrue(hasattr(module, "run_exit_rr_optimization_integrity_audit"))

    def test_constants_forbid_real_execution(self) -> None:
        constants = importlib.import_module("research.exit_rr_optimization_integrity_constants")
        self.assertFalse(constants.FORBIDDEN_RUNTIME_FLAGS["real_money_execution_enabled"])
        self.assertFalse(constants.FORBIDDEN_RUNTIME_FLAGS["real_order_request_created"])
        self.assertFalse(constants.FORBIDDEN_RUNTIME_FLAGS["live_trading_enabled"])
        self.assertFalse(constants.FORBIDDEN_RUNTIME_FLAGS["api_key_required"])

    def test_required_documentation_exists(self) -> None:
        self.assertTrue(Path("docs/EXIT_RR_OPTIMIZATION_INTEGRITY_AUDIT.md").exists())


if __name__ == "__main__":
    unittest.main()
