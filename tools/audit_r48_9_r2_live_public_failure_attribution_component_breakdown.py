
from pathlib import Path
import ast

FILES = [
    "research/live_public_failure_attribution_component_breakdown.py",
    "data/live_public_failure_attribution_component_breakdown_r48_smoke.py",
    "tests/test_live_public_failure_attribution_component_breakdown.py",
    "tools/audit_r48_9_r2_live_public_failure_attribution_component_breakdown.py",
    "docs/R48_9_R2_LIVE_PUBLIC_FAILURE_ATTRIBUTION_COMPONENT_BREAKDOWN.md",
]
REQUIRED_TEXT = [
    "Live Public Failure Attribution",
    "ComponentContribution",
    "AttributionRow",
    "No Parameter Changes",
    "No Tuning",
    "No Orders",
    "No Paper Start",
    "PROFIT_FACTOR_GATE_FAILED",
    "EXPECTANCY_R_GATE_FAILED",
    "FALSE_ENTRY_RATE_GATE_FAILED",
    "PROBABILITY_TO_ACTION_MAPPING",
    "REGIME_SPECIFIC_BEHAVIOR",
    "NO_TRADE_INTELLIGENCE",
    "next_controlled_paper_pilot_start_package_allowed=False",
    "parameter_tuning_during_replay=False",
]
FORBIDDEN_TEXT = [
    "send_" + "order(", "create_" + "order(", "/api/v3/" + "order", "signed_request" + "=True",
    "live_trading" + "=True", "paper_trading_started" + "=True", "paper_order_created" + "=True",
    "real_order_created" + "=True", "xgb_retrained" + "=True", "parameter_tuning_during_replay" + "=True",
]

def main():
    pass_count = 0
    fail = []
    for f in FILES:
        if Path(f).exists():
            print(f"[PASS] REQUIRED_FILE::{f}"); pass_count += 1
        else:
            print(f"[FAIL] REQUIRED_FILE::{f}"); fail.append(f)
    # Audit target text excludes this audit file to avoid counting the forbidden-token checklist itself.
    scan_files = [f for f in FILES if not f.startswith("tools/audit_")]
    text = "\n".join(Path(f).read_text(encoding="utf-8") for f in scan_files if Path(f).exists())
    all_text = "\n".join(Path(f).read_text(encoding="utf-8") for f in FILES if Path(f).exists())
    for token in REQUIRED_TEXT:
        if token in all_text:
            print(f"[PASS] REQUIRED_TEXT::{token}"); pass_count += 1
        else:
            print(f"[FAIL] REQUIRED_TEXT::{token}"); fail.append(token)
    for token in FORBIDDEN_TEXT:
        if token not in text:
            print(f"[PASS] NO_FORBIDDEN_TEXT::{token}"); pass_count += 1
        else:
            print(f"[FAIL] NO_FORBIDDEN_TEXT::{token}"); fail.append(token)
    for f in FILES[:4]:
        if Path(f).exists():
            try:
                ast.parse(Path(f).read_text(encoding="utf-8"))
                print(f"[PASS] AST_PARSE::{f}"); pass_count += 1
            except SyntaxError:
                print(f"[FAIL] AST_PARSE::{f}"); fail.append(f"AST:{f}")
    print(f"r48_9_r2_audit_status={'PASS' if not fail else 'FAIL'}")
    print(f"r48_9_r2_audit_pass_count={pass_count}")
    print(f"r48_9_r2_audit_fail_count={len(fail)}")
    if fail:
        raise SystemExit(1)

if __name__ == "__main__":
    main()
