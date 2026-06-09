from __future__ import annotations

import ast
from pathlib import Path

REQUIRED_FILES = [
    "research/live_public_cost_r_risk_geometry_diagnostic.py",
    "data/live_public_cost_r_risk_geometry_diagnostic_r48_smoke.py",
    "tests/test_live_public_cost_r_risk_geometry_diagnostic.py",
    "docs/R48_9_R3_LIVE_PUBLIC_COST_R_RISK_GEOMETRY_DIAGNOSTIC.md",
]
REQUIRED_TEXT = [
    "VERSION = \"0.45.7.48-r48.9-r3\"",
    "no_repair_applied",
    "no_parameter_changes",
    "next_controlled_paper_pilot_start_package_allowed=False",
    "FLOOR_BASED",
    "ATR_BASED",
    "required_break_even_win_rate",
    "cost_r_above_0_90_percent",
]
FORBIDDEN_TEXT = [
    "api_key_secret",
    "signed_request=True",
    "/api/v3/order",
    "/api/v3/account",
    "paper_trading_started=True",
    "live_trading=True",
    "xgb_retrained=True",
    "sizing_modified=True",
    "MIN_STOP_PCT = 0.010",
]


def main() -> None:
    passes = []
    fails = []
    for rel in REQUIRED_FILES:
        path = Path(rel)
        if path.exists():
            passes.append(f"REQUIRED_FILE::{rel}")
            if path.suffix == ".py":
                try:
                    ast.parse(path.read_text(encoding="utf-8"))
                    passes.append(f"AST_PARSE::{rel}")
                except SyntaxError as exc:
                    fails.append(f"AST_PARSE::{rel}:{exc}")
        else:
            fails.append(f"REQUIRED_FILE::{rel}")
    combined = "\n".join(Path(f).read_text(encoding="utf-8") for f in REQUIRED_FILES if Path(f).exists())
    for needle in REQUIRED_TEXT:
        if needle in combined:
            passes.append(f"REQUIRED_TEXT::{needle}")
        else:
            fails.append(f"REQUIRED_TEXT::{needle}")
    for needle in FORBIDDEN_TEXT:
        if needle in combined:
            fails.append(f"FORBIDDEN_TEXT::{needle}")
        else:
            passes.append(f"NO_FORBIDDEN_TEXT::{needle}")
    status = "PASS" if not fails else "FAIL"
    print("R48_9_R3_LIVE_PUBLIC_COST_R_RISK_GEOMETRY_DIAGNOSTIC_AUDIT")
    print(f"r48_9_r3_audit_status={status}")
    print(f"r48_9_r3_audit_pass_count={len(passes)}")
    print(f"r48_9_r3_audit_fail_count={len(fails)}")
    for item in passes:
        print(f"[PASS] {item}")
    for item in fails:
        print(f"[FAIL] {item}")
    raise SystemExit(0 if not fails else 1)


if __name__ == "__main__":
    main()
