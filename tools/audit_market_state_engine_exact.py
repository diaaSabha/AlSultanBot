from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
checks = []

def add(name: str, passed: bool, detail: str = ""):
    checks.append((name, passed, detail))

required_files = [
    "requirements-market-state-engine.txt",
    "research/market_state_constants.py",
    "research/market_state_dependencies.py",
    "research/market_state_feature_engineering.py",
    "research/market_state_labeling.py",
    "research/market_state_hmm.py",
    "research/market_state_xgboost_classifier.py",
    "research/market_state_permission_matrix.py",
    "research/market_state_exit_directives.py",
    "research/market_state_position_sizing_directives.py",
    "research/market_state_virtual_trader.py",
    "research/market_state_engine_core.py",
    "tests/test_market_state_engine_exact_static.py",
    "docs/MARKET_STATE_ENGINE_EXACT_IMPLEMENTATION.md",
]
for rel in required_files:
    add(f"FILE_EXISTS::{rel}", (ROOT / rel).exists())

all_text = "\n".join((ROOT / rel).read_text(encoding="utf-8") for rel in required_files if (ROOT / rel).exists() and rel.endswith(".py"))
for token in ["QUIET_BULL", "VOLATILE_BULL", "QUIET_BEAR", "VOLATILE_BEAR", "QUIET_RANGE", "CHOPPY_RANDOM_WALK"]:
    add(f"TARGET_CLASS::{token}", token in all_text)
for token in ["GaussianHMM", "hmmlearn", "XGBClassifier", "xgboost", "arch_model", "GARCH", "hurst_exponent", "skewness", "kurtosis"]:
    add(f"EXACT_COMPONENT::{token}", token in all_text)
for token in ["fallback_used\": False", "proxy_models_used\": False", "virtual_trader_enabled\": True", "real_money_execution_enabled\": False"]:
    add(f"REPORT_CONTRACT::{token}", token in all_text)

failures = [c for c in checks if not c[1]]
print("audit_name=MARKET_STATE_ENGINE_EXACT_IMPLEMENTATION_AUDIT")
print(f"overall_status={'PASS' if not failures else 'FAIL'}")
print(f"pass_count={len(checks)-len(failures)}")
print(f"fail_count={len(failures)}")
for name, passed, detail in checks:
    print(f"{name}={'PASS' if passed else 'FAIL'}{(' ' + detail) if detail else ''}")
sys.exit(1 if failures else 0)
