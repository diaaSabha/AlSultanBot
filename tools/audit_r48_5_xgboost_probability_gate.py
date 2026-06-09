
from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REQUIRED_FILES = [
    "research/xgboost_probability_gate.py",
    "data/xgboost_probability_gate_r48_smoke.py",
    "tests/test_xgboost_probability_gate.py",
    "tools/audit_r48_5_xgboost_probability_gate.py",
    "docs/R48_5_XGBOOST_PROBABILITY_GATE.md",
]
REQUIRED_TOKENS = [
    "XGB_BASE_PARAMS",
    "max_depth",
    "min_child_weight",
    "n_estimators",
    "learning_rate",
    "FEATURE_NAMES",
    "MOMENTUM_FEATURES",
    "VOLATILITY_FEATURES",
    "STRUCTURE_FEATURES",
    "VOLUME_FEATURES",
    "build_feature_matrix",
    "build_labels",
    "Triple Barrier",
    "PURGE_BARS",
    "EMBARGO_BARS",
    "build_expanding_window_boundaries",
    "PlattScaler",
    "kelly_from_xgboost",
    "CONFIDENCE_TIERS",
    "FeatureImportanceRow",
    "CalibrationReportRow",
    "XGBResult",
    "no_temporal_leakage",
    "purge_bars_applied",
    "no_future_features",
]
FORBIDDEN_TOKENS = [
    "train_test_split",
    "create_order",
    "submit_order",
    "send_order",
    "market_order",
    "LIMIT_BUY",
    "LIMIT_SELL",
    "live_trading_enabled=True",
    "xgb_signal_publishable=True",
]


def main() -> None:
    checks = []
    for rel in REQUIRED_FILES:
        checks.append((f"REQUIRED_FILE::{rel}", (ROOT / rel).exists()))
    core_path = ROOT / "research/xgboost_probability_gate.py"
    text = core_path.read_text(encoding="utf-8") if core_path.exists() else ""
    for token in REQUIRED_TOKENS:
        checks.append((f"REQUIRED_TOKEN::{token}", token in text))
    for token in FORBIDDEN_TOKENS:
        checks.append((f"NO_FORBIDDEN_TOKEN::{token}", token not in text))
    for rel in REQUIRED_FILES:
        path = ROOT / rel
        if path.exists() and path.suffix == ".py":
            try:
                ast.parse(path.read_text(encoding="utf-8"))
                ok = True
            except SyntaxError:
                ok = False
            checks.append((f"AST_PARSE::{rel}", ok))
    passed = sum(1 for _, ok in checks if ok)
    failed = [(name, ok) for name, ok in checks if not ok]
    print("R48_5_XGBOOST_PROBABILITY_GATE_AUDIT")
    print(f"r48_5_audit_status={'PASS' if not failed else 'FAIL'}")
    print(f"r48_5_audit_pass_count={passed}")
    print(f"r48_5_audit_fail_count={len(failed)}")
    print(f"r48_5_audit_failures={[name for name, _ in failed]}")
    for name, ok in checks:
        print(f"[{'PASS' if ok else 'FAIL'}] {name}")
    raise SystemExit(0 if not failed else 1)


if __name__ == "__main__":
    main()
