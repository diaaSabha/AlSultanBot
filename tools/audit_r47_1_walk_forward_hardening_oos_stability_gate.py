from __future__ import annotations

import ast
from pathlib import Path

REQUIRED_FILES = [
    "data/walk_forward_hardening_oos_stability_gate.py",
    "tests/test_walk_forward_hardening_oos_stability_gate.py",
    "docs/WALK_FORWARD_HARDENING_OOS_STABILITY_GATE.md",
    "README_R47_1_R1.txt",
]

REQUIRED_STRINGS = [
    "VERSION = \"0.45.7.47-r47.1-r1\"",
    "window_pass_accounting_repaired",
    "parameter_variance_precision_repaired",
    "parameter_variance_gate_not_relaxed",
    "MAX_PARAMS_VARIANCE = 0.05",
    "MIN_OOS_WINDOWS_PASS = 4",
    "MIN_OOS_WIN_RATE_PERCENT = 52.0",
    "MIN_OOS_PROFIT_FACTOR = 1.20",
    "MAX_OOS_DRAWDOWN_R = 15.0",
    "real_order_request_created",
    "live_trading_enabled",
    "risk_final_authority",
]

FORBIDDEN_STRINGS = [
    "api/v3/order",
    "fapi/v1/order",
    "sapi/",
    "X-MBX-APIKEY",
    "HMAC",
    "SIGNED",
    "live_trading_enabled=True",
    "real_order_request_created=True",
    "real_order_submitted=True",
    "runtime_publish_allowed=True",
    "config_write_allowed=True",
]


def main() -> int:
    root = Path.cwd()
    fail = []
    passed = []

    for rel in REQUIRED_FILES:
        path = root / rel
        if path.exists():
            passed.append(f"FILE_PRESENT:{rel}")
        else:
            fail.append(f"FILE_MISSING:{rel}")

    module_path = root / "data" / "walk_forward_hardening_oos_stability_gate.py"
    text = module_path.read_text(encoding="utf-8") if module_path.exists() else ""
    try:
        ast.parse(text)
        passed.append("PYTHON_AST_PARSE_PASS:data/walk_forward_hardening_oos_stability_gate.py")
    except SyntaxError as exc:
        fail.append(f"PYTHON_AST_PARSE_FAIL:{exc}")

    for needle in REQUIRED_STRINGS:
        if needle in text:
            passed.append(f"REQUIRED_STRING_PRESENT:{needle}")
        else:
            fail.append(f"REQUIRED_STRING_MISSING:{needle}")

    for needle in FORBIDDEN_STRINGS:
        if needle in text:
            fail.append(f"FORBIDDEN_STRING_PRESENT:{needle}")
        else:
            passed.append(f"FORBIDDEN_STRING_ABSENT:{needle}")

    print("r47_1_r1_audit_status=" + ("PASS" if not fail else "FAIL"))
    print("r47_1_r1_audit_pass_count=" + str(len(passed)))
    print("r47_1_r1_audit_fail_count=" + str(len(fail)))
    for item in fail:
        print("FAIL=" + item)
    return 0 if not fail else 1


if __name__ == "__main__":
    raise SystemExit(main())
