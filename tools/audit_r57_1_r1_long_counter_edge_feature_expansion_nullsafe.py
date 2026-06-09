#!/usr/bin/env python3
"""Audit for r57.1-r1 LONG Counter-Edge Feature Expansion null-safe repair."""
from pathlib import Path
import ast

VERSION = "0.45.7.57-r57.1-r1-audit"
MODULE = Path("data/autoedge_long_counter_edge_feature_expansion_r57_1.py")
TEST = Path("tests/test_autoedge_long_counter_edge_feature_expansion_r57_1_r1.py")
DOC = Path("docs/R57_1_R1_LONG_COUNTER_EDGE_FEATURE_EXPANSION_NULLSAFE.md")


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8") if path.exists() else ""


def main() -> int:
    text = read(MODULE)
    findings = {
        "MODULE_PRESENT": MODULE.exists(),
        "TEST_PRESENT": TEST.exists(),
        "DOC_PRESENT": DOC.exists(),
        "VERSION_R1_PRESENT": 'VERSION = "0.45.7.57-r57.1-r1"' in text,
        "NULLSAFE_LIQUIDATION_SCALE_VALUE_PRESENT": "positive_part(scale_value(liquidation_v, liquidation_scale))" in text,
        "BUGGY_NONE_DIVISION_REMOVED": "positive_part(liquidation_v / max(1e-12, liquidation_scale))" not in text,
        "LONG_NET_R_LABEL_ONLY_PRESENT": "long_net_r" in text,
        "NO_BEST_NET_R_LEAKAGE_GUARD_PRESENT": "best_net_r" in text and "forbidden" in text.lower(),
        "NO_ORDER_GUARDS_PRESENT": "paper_order_request_created" in text and "real_order_request_created" in text,
        "NO_LIVE_TRADING_GUARD_PRESENT": "live_trading" in text,
        "SOURCE_R57_0_R1_DEPENDENCY_PRESENT": "r57_0_r1" in text,
        "AST_PARSE_PASS": False,
    }
    try:
        ast.parse(text)
        findings["AST_PARSE_PASS"] = True
    except SyntaxError:
        findings["AST_PARSE_PASS"] = False

    failures = [k for k, v in findings.items() if not v]
    print("r57_1_r1_audit_status=" + ("PASS" if not failures else "FAIL"))
    print("overall_status=" + ("PASS" if not failures else "FAIL"))
    print("version=" + VERSION)
    print("finding_count=" + str(len(findings)))
    print("pass_count=" + str(len(findings) - len(failures)))
    print("fail_count=" + str(len(failures)))
    print("failures=" + repr(failures))
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
