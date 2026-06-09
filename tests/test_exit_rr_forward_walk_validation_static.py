import ast
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class ExitRRForwardWalkValidationStaticTests(unittest.TestCase):
    def test_required_files_exist(self):
        required = [
            ROOT / "research" / "exit_rr_forward_walk_validation_constants.py",
            ROOT / "research" / "exit_rr_forward_walk_validation_engine.py",
            ROOT / "tools" / "audit_exit_rr_forward_walk_validation.py",
            ROOT / "docs" / "EXIT_RR_FORWARD_WALK_VALIDATION.md",
            ROOT / "requirements-exit-rr-forward-walk-validation.txt",
            ROOT / "RUN_CLEANFULL_v0.45.6.9.ps1",
        ]
        for path in required:
            self.assertTrue(path.exists(), str(path))

    def test_python_files_parse(self):
        for path in [
            ROOT / "research" / "exit_rr_forward_walk_validation_constants.py",
            ROOT / "research" / "exit_rr_forward_walk_validation_engine.py",
            ROOT / "tools" / "audit_exit_rr_forward_walk_validation.py",
        ]:
            ast.parse(path.read_text(encoding="utf-8"))

    def test_engine_contains_forward_walk_tokens(self):
        text = (ROOT / "research" / "exit_rr_forward_walk_validation_engine.py").read_text(encoding="utf-8") + "\n" + (ROOT / "research" / "exit_rr_forward_walk_validation_constants.py").read_text(encoding="utf-8")
        required_tokens = [
            "FORWARD_WALK_VALIDATION_OPTIMIZED_EXIT_RR_REAL_DATA_VIRTUAL_TRADER_ONLY",
            "TRAIN_SELECTION_CONTEXT",
            "FORWARD_VALIDATION",
            "FORWARD_TEST",
            "forward_walk_oos_net_pnl_points",
            "oos_positive_window_share_percent",
            "cell_stability_action",
        ]
        for token in required_tokens:
            self.assertIn(token, text)

    def test_forbidden_runtime_tokens_absent(self):
        combined = "\n".join(
            p.read_text(encoding="utf-8")
            for p in [
                ROOT / "research" / "exit_rr_forward_walk_validation_engine.py",
                ROOT / "research" / "exit_rr_forward_walk_validation_constants.py",
            ]
        )
        for token in ["send_order(", "create_" "order(", "live_trading_enabled = True", "api_key_required = True"]:
            self.assertNotIn(token, combined)


if __name__ == "__main__":
    unittest.main()
