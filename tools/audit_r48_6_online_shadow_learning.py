
from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REQUIRED_FILES = [
    "research/online_shadow_learning.py",
    "data/online_shadow_learning_r48_smoke.py",
    "tests/test_online_shadow_learning.py",
    "tools/audit_r48_6_online_shadow_learning.py",
    "docs/R48_6_ONLINE_SHADOW_LEARNING.md",
]
REQUIRED_TOKENS = [
    "TradeOutcome",
    "RegimeBelief",
    "ShadowLearningStore",
    "RegimeLearningInsight",
    "RecalibrationRequest",
    "ShadowLearningSnapshot",
    "BELIEF_UPDATE_ALPHA",
    "ALPHA_BY_REGIME",
    "update_belief",
    "EMA-Based Belief Update",
    "compute_information_ratio",
    "SHADOW_ALERT_THRESHOLDS",
    "ShadowAlert",
    "RECALIBRATION_TRIGGERS",
    "requires_operator_approval",
    "auto_execute",
    "shadow_only",
    "affects_live_trading",
    "affects_paper_trading",
    "modifies_position_size",
    "run_default_online_shadow_learning",
    "r48_6_shadow_learning_store.json",
    "r48_6_trade_outcomes.csv",
    "r48_6_belief_timeline.csv",
    "r48_6_regime_insights.csv",
    "r48_6_alerts.csv",
    "r48_6_shadow_report.json",
]
FORBIDDEN_TOKENS = [
    "train_test_split",
    "gradient_descent",
    "backpropagation",
    "create_order",
    "submit_order",
    "send_order",
    "market_order",
    "LIMIT_BUY",
    "LIMIT_SELL",
    "live_trading_enabled=True",
    "modifies_position_size=True",
    "affects_live_trading=True",
    "affects_paper_trading=True",
    "auto_execute=True",
]


def main() -> None:
    checks = []
    for rel in REQUIRED_FILES:
        checks.append((f"REQUIRED_FILE::{rel}", (ROOT / rel).exists()))
    core_path = ROOT / "research/online_shadow_learning.py"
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
    print("R48_6_ONLINE_SHADOW_LEARNING_AUDIT")
    print(f"r48_6_audit_status={'PASS' if not failed else 'FAIL'}")
    print(f"r48_6_audit_pass_count={passed}")
    print(f"r48_6_audit_fail_count={len(failed)}")
    print(f"r48_6_audit_failures={[name for name, _ in failed]}")
    for name, ok in checks:
        print(f"[{'PASS' if ok else 'FAIL'}] {name}")
    raise SystemExit(0 if not failed else 1)


if __name__ == "__main__":
    main()
