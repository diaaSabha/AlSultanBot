import ast
from pathlib import Path
import unittest


class ProfessionalDynamicThresholdStaticTests(unittest.TestCase):
    def test_required_files_exist(self):
        required = [
            Path("research/professional_dynamic_threshold_constants.py"),
            Path("research/professional_dynamic_threshold_engine.py"),
            Path("tools/audit_professional_dynamic_threshold_engine.py"),
            Path("docs/PROFESSIONAL_DYNAMIC_THRESHOLD_ENGINE.md"),
            Path("requirements-professional-dynamic-threshold-engine.txt"),
        ]
        for path in required:
            self.assertTrue(path.exists(), str(path))

    def test_engine_ast_parses(self):
        ast.parse(Path("research/professional_dynamic_threshold_engine.py").read_text(encoding="utf-8"))

    def test_exact_professional_tokens_present(self):
        text = Path("research/professional_dynamic_threshold_engine.py").read_text(encoding="utf-8")
        required = [
            "XGBRegressor",
            "ai_learned_k_multiplier",
            "Threshold_Price = rolling_mean_price +/- (AI_learned_K * sigma_dynamic)",
            "drawdown_penalty",
            "optimized_weight_search_enabled",
            "baseline_protection_passed",
            "PROFESSIONAL_DYNAMIC_UNDERPERFORMED_EDGE_DISABLE_BASELINE",
        ]
        for token in required:
            self.assertIn(token, text)

    def test_forbidden_execution_tokens_absent(self):
        text = Path("research/professional_dynamic_threshold_engine.py").read_text(encoding="utf-8")
        forbidden = ["send_order", "create_order", "real_order_request_created = True", "live_trading_enabled = True", "api_key_required = True"]
        for token in forbidden:
            self.assertNotIn(token, text)


if __name__ == "__main__":
    unittest.main()
