
"""Static audit for r48.4-r1 Adaptive Entry Intelligence MTF real WF repair."""
from __future__ import annotations

import ast
from pathlib import Path

REQUIRED_FILES = [
    "research/adaptive_entry_intelligence_mtf.py",
    "data/adaptive_entry_intelligence_r48_smoke.py",
    "tests/test_adaptive_entry_intelligence_mtf.py",
    "tools/audit_r48_4_adaptive_entry_intelligence_mtf.py",
    "docs/R48_4_ADAPTIVE_ENTRY_INTELLIGENCE_MTF.md",
]

REQUIRED_TOKENS = [
    "RANGE_ENTRY_THRESHOLDS",
    "MOMENTUM_OVERBOUGHT_Z",
    "MOMENTUM_OVERSOLD_Z",
    "hurst_signal_weight",
    "volume_participation_quality",
    "compute_mtf_entry_score",
    "ENTRY_LOGIC",
    "find_optimal_15m_entry",
    "compute_sl_tp",
    "ENTRY_SCORE_WEIGHTS",
    "ENTRY_SCORE_THRESHOLDS",
    "entry_score_to_size_multiplier",
    "EntryResult",
    "ENTRY_WF_CONFIG",
    "ACCEPTANCE_GATES",
    "evaluate_adaptive_entry",
    "build_walk_forward_summary_real",
    "optimize_thresholds",
    "evaluate_on_period",
    "time-based train/test splits",
    "wf_formula_proxy_used",
    "real_walk_forward_used",
]

FORBIDDEN_RUNTIME_TOKENS = [
    "create_order",
    "submit_order",
    "send_order",
    "market_order",
    "LIMIT_BUY",
    "LIMIT_SELL",
    "XGBClassifier",
    "api_key",
    "signed_request",
]


def main() -> int:
    checks = []
    failures = []
    def add(name: str, passed: bool, detail: str = "") -> None:
        checks.append((name, passed, detail))
        if not passed:
            failures.append(f"{name}:{detail}")

    for file in REQUIRED_FILES:
        add(f"REQUIRED_FILE::{file}", Path(file).exists())

    runtime_path = Path("research/adaptive_entry_intelligence_mtf.py")
    text = runtime_path.read_text(encoding="utf-8") if runtime_path.exists() else ""
    for token in REQUIRED_TOKENS:
        add(f"REQUIRED_TOKEN::{token}", token in text)
    add("NO_ASSERT_IN_R48_4_PRODUCTION", "assert " not in text)
    add("ENTRY_SIGNAL_NOT_PUBLISHABLE_DEFAULT", "entry_signal_publishable: bool = False" in text)
    add("NO_ORDER_CREATED_DEFAULT", "order_created: bool = False" in text)
    add("NO_LIVE_TRADING_DEFAULT", "live_trading: bool = False" in text)
    add("REAL_WF_NOT_SCORE_FORMULA", "0.53 +" not in text and "1 - win_rate - 0.05" not in text)

    for file in REQUIRED_FILES:
        path = Path(file)
        if path.exists() and path.suffix == ".py":
            try:
                ast.parse(path.read_text(encoding="utf-8"))
                add(f"AST_PARSE::{file}", True)
            except SyntaxError as exc:
                add(f"AST_PARSE::{file}", False, str(exc))

    scan_files = [f for f in REQUIRED_FILES if not f.startswith("tools/")]
    combined = "\n".join(Path(f).read_text(encoding="utf-8") for f in scan_files if Path(f).exists())
    for token in FORBIDDEN_RUNTIME_TOKENS:
        add(f"NO_RUNTIME_TOKEN::{token}", token not in combined)

    status = "PASS" if not failures else "FAIL"
    print("R48_4_ADAPTIVE_ENTRY_INTELLIGENCE_MTF_AUDIT")
    print(f"r48_4_audit_status={status}")
    print(f"r48_4_audit_pass_count={sum(1 for _, ok, _ in checks if ok)}")
    print(f"r48_4_audit_fail_count={len(failures)}")
    print(f"r48_4_audit_failures={failures}")
    for name, ok, detail in checks:
        print(f"[{'PASS' if ok else 'FAIL'}] {name}{(' :: ' + detail) if detail else ''}")
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
