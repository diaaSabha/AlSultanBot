from __future__ import annotations
from pathlib import Path
import ast
import sys

REQUIRED = [
    "research/institutional_volatility_cost_r_risk_model_diagnostic.py",
    "data/institutional_volatility_cost_r_risk_model_diagnostic_r48_smoke.py",
    "docs/R48_9_R4_INSTITUTIONAL_VOLATILITY_COST_R_RISK_MODEL_DIAGNOSTIC.md",
    "README_R48_9_R4.txt",
]
MUST_CONTAIN = {
    "research/institutional_volatility_cost_r_risk_model_diagnostic.py": [
        "WINSORIZED_RMA_ATR_14",
        "WILDER_RMA_ATR_14",
        "EMA_ATR_14",
        "ADAPTIVE_RMA_ATR_7_14_21",
        "natr_cross_symbol_scalar_created",
        "no_repair_applied",
        "runtime_parameters_published",
        "next_controlled_paper_pilot_start_package_allowed",
        "paper_order_created",
        "real_order_created",
        "live_trading",
    ]
}
FORBIDDEN = [
    "send_order(", "create_order(", "requests.post", "api_key =", "apiSecret", "/api/v3/order",
]

def main() -> None:
    pass_count = 0
    fail = []
    for p in REQUIRED:
        if Path(p).exists():
            print(f"[PASS] REQUIRED_FILE :: {p}"); pass_count += 1
        else:
            print(f"[FAIL] REQUIRED_FILE :: {p}"); fail.append(p)
    for p, needles in MUST_CONTAIN.items():
        text = Path(p).read_text(encoding="utf-8") if Path(p).exists() else ""
        for n in needles:
            if n in text:
                print(f"[PASS] CONTAINS::{n} :: {p}"); pass_count += 1
            else:
                print(f"[FAIL] CONTAINS::{n} :: {p}"); fail.append(f"{p}:{n}")
    for p in REQUIRED:
        if p.endswith(".py") and Path(p).exists():
            try:
                ast.parse(Path(p).read_text(encoding="utf-8"))
                print(f"[PASS] AST_PARSE :: {p}"); pass_count += 1
            except Exception as e:
                print(f"[FAIL] AST_PARSE :: {p} :: {e}"); fail.append(f"AST:{p}")
    all_text = "\n".join(Path(p).read_text(encoding="utf-8") for p in REQUIRED if Path(p).exists())
    for bad in FORBIDDEN:
        if bad in all_text:
            print(f"[FAIL] FORBIDDEN_TEXT::{bad}"); fail.append(f"FORBIDDEN:{bad}")
        else:
            print(f"[PASS] FORBIDDEN_TEXT::{bad}"); pass_count += 1
    print("r48_9_r4_audit_status=" + ("PASS" if not fail else "FAIL"))
    print(f"r48_9_r4_audit_pass_count={pass_count}")
    print(f"r48_9_r4_audit_fail_count={len(fail)}")
    if fail:
        sys.exit(1)
if __name__ == "__main__":
    main()
