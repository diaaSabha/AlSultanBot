from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]

class MarketStateEngineExactStaticTests(unittest.TestCase):
    def test_required_modules_exist(self):
        required = [
            "research/market_state_engine_core.py",
            "research/market_state_feature_engineering.py",
            "research/market_state_labeling.py",
            "research/market_state_hmm.py",
            "research/market_state_xgboost_classifier.py",
            "research/market_state_permission_matrix.py",
            "research/market_state_exit_directives.py",
            "research/market_state_position_sizing_directives.py",
            "research/market_state_virtual_trader.py",
        ]
        for rel in required:
            self.assertTrue((ROOT / rel).exists(), rel)

    def test_no_fallback_or_proxy_in_report_contract(self):
        core = (ROOT / "research/market_state_engine_core.py").read_text(encoding="utf-8")
        self.assertIn('"fallback_used": False', core)
        self.assertIn('"proxy_models_used": False', core)
        self.assertIn('"hmmlearn.hmm.GaussianHMM"', core)
        self.assertIn('"arch.arch_model mean=Zero vol=GARCH p=1 q=1"', core)
        self.assertIn('"xgboost_validation_accuracy_percent"', core)

    def test_target_classes_exact(self):
        constants = (ROOT / "research/market_state_constants.py").read_text(encoding="utf-8")
        for state in ["QUIET_BULL", "VOLATILE_BULL", "QUIET_BEAR", "VOLATILE_BEAR", "QUIET_RANGE", "CHOPPY_RANDOM_WALK"]:
            self.assertIn(state, constants)

    def test_virtual_trader_connected_to_permission_exit_sizing(self):
        vt = (ROOT / "research/market_state_virtual_trader.py").read_text(encoding="utf-8")
        self.assertIn("permissions", vt)
        self.assertIn("exits", vt)
        self.assertIn("sizing", vt)
        self.assertIn("VIRTUAL_ENTER", vt)
        self.assertIn("VIRTUAL_EXIT", vt)
        self.assertIn("VIRTUAL_KILL_SWITCH_SKIP", vt)

if __name__ == "__main__":
    unittest.main()
