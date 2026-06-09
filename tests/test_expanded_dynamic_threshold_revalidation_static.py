from __future__ import annotations

import ast
from pathlib import Path
import unittest


class ExpandedDynamicThresholdRevalidationStaticTests(unittest.TestCase):
    def test_required_files_exist(self) -> None:
        for path in [
            Path("research/expanded_dynamic_threshold_revalidation_constants.py"),
            Path("research/expanded_dynamic_threshold_revalidation_engine.py"),
            Path("tools/audit_expanded_dynamic_threshold_revalidation.py"),
            Path("docs/EXPANDED_DYNAMIC_THRESHOLD_REVALIDATION.md"),
            Path("requirements-expanded-dynamic-threshold-revalidation.txt"),
            Path("RUN_CLEANFULL_v0.45.6.5.ps1"),
        ]:
            self.assertTrue(path.exists(), str(path))

    def test_python_files_parse(self) -> None:
        for path in [
            Path("research/expanded_dynamic_threshold_revalidation_constants.py"),
            Path("research/expanded_dynamic_threshold_revalidation_engine.py"),
            Path("tools/audit_expanded_dynamic_threshold_revalidation.py"),
        ]:
            ast.parse(path.read_text(encoding="utf-8"))

    def test_required_tokens_present(self) -> None:
        text = Path("research/expanded_dynamic_threshold_revalidation_engine.py").read_text(encoding="utf-8") + "\n" + Path("research/expanded_dynamic_threshold_revalidation_constants.py").read_text(encoding="utf-8")
        for token in [
            "EXPANDED_DYNAMIC_THRESHOLD_REVALIDATION_REAL_DATA_VIRTUAL_TRADER_ONLY",
            "dynamic_threshold_computation_enabled",
            "regime_aware_thresholds_enabled",
            "manual_values_used_as_guardrails_only",
            "expanded_dynamic_threshold_matrix.csv",
            "expanded_dynamic_threshold_virtual_trader_decisions.csv",
            "run_intraday_opportunity_virtual_trader",
        ]:
            self.assertIn(token, text)

    def test_forbidden_real_execution_tokens_absent(self) -> None:
        joined = "\n".join(p.read_text(encoding="utf-8") for p in Path("research").glob("expanded_dynamic_threshold_revalidation*.py"))
        for token in ["send_order", "create_order", "real_order_request_created = True", "live_trading_enabled = True", "api_key_required = True"]:
            self.assertNotIn(token, joined)


if __name__ == "__main__":
    unittest.main()
