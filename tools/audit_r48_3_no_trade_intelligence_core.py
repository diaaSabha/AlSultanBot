"""Static audit for r48.3 No-Trade Intelligence Core."""

from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

REQUIRED_FILES = [
    "research/no_trade_intelligence_core.py",
    "data/no_trade_intelligence_r48_smoke.py",
    "tests/test_no_trade_intelligence_core.py",
    "tools/audit_r48_3_no_trade_intelligence_core.py",
    "docs/R48_3_NO_TRADE_INTELLIGENCE_CORE.md",
]

REQUIRED_TOKENS = [
    "REGIME_TRADE_PERMISSION",
    "MIN_REGIME_CONFIDENCE",
    "DRIFT_TRADE_ACTION",
    "FEATURE_DRIFT_RESPONSE",
    "MTF_ALIGNMENT_RULES",
    "EDGE_GATES",
    "SESSION_MULTIPLIERS",
    "PORTFOLIO_RULES",
    "DRAWDOWN_RULES",
    "CONSECUTIVE_LOSS_RULES",
    "NoTradeReason",
    "NoTradeDecision",
    "NoTradeAnalytics",
    "EdgeAssessment",
    "check_directional_alignment",
    "check_portfolio_limits",
    "compute_drawdown_scalar",
    "evaluate_no_trade_decision",
]

FORBIDDEN_RUNTIME_TOKENS = [
    "create_order",
    "submit_order",
    "send_order",
    "market_order",
    "LIMIT_BUY",
    "LIMIT_SELL",
    "XGBClassifier",
    "xgboost",
]


def main() -> None:
    passes = []
    failures = []
    for rel in REQUIRED_FILES:
        path = ROOT / rel
        if path.exists():
            passes.append(f"REQUIRED_FILE::{rel}")
        else:
            failures.append(f"MISSING_FILE::{rel}")

    module_path = ROOT / "research" / "no_trade_intelligence_core.py"
    module_text = module_path.read_text(encoding="utf-8") if module_path.exists() else ""
    for token in REQUIRED_TOKENS:
        if token in module_text:
            passes.append(f"REQUIRED_TOKEN::{token}")
        else:
            failures.append(f"MISSING_TOKEN::{token}")

    if "assert " not in module_text:
        passes.append("NO_ASSERT_IN_R48_3_PRODUCTION")
    else:
        failures.append("ASSERT_FOUND_IN_R48_3_PRODUCTION")

    for rel in REQUIRED_FILES[:3]:
        path = ROOT / rel
        if not path.exists():
            continue
        try:
            ast.parse(path.read_text(encoding="utf-8"))
            passes.append(f"AST_PARSE::{rel}")
        except SyntaxError as exc:
            failures.append(f"AST_PARSE_FAILED::{rel}::{exc}")

    lowered = module_text.lower()
    for token in FORBIDDEN_RUNTIME_TOKENS:
        if token.lower() in lowered:
            failures.append(f"FORBIDDEN_RUNTIME_TOKEN::{token}")
        else:
            passes.append(f"NO_RUNTIME_TOKEN::{token}")

    print("R48_3_NO_TRADE_INTELLIGENCE_CORE_AUDIT")
    print(f"r48_3_audit_status={'PASS' if not failures else 'FAIL'}")
    print(f"r48_3_audit_pass_count={len(passes)}")
    print(f"r48_3_audit_fail_count={len(failures)}")
    print(f"r48_3_audit_failures={failures}")
    for item in passes:
        print(f"[PASS] {item}")
    for item in failures:
        print(f"[FAIL] {item}")
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
