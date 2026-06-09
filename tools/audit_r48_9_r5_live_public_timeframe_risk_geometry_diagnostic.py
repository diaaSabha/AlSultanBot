from __future__ import annotations
from pathlib import Path
import ast

REQUIRED = [
    "research/live_public_timeframe_risk_geometry_diagnostic.py",
    "data/live_public_timeframe_risk_geometry_diagnostic_r48_smoke.py",
    "docs/R48_9_R5_LIVE_PUBLIC_TIMEFRAME_RISK_GEOMETRY_DIAGNOSTIC.md",
    "README_R48_9_R5.txt",
]
MUST_CONTAIN = {
    "research/live_public_timeframe_risk_geometry_diagnostic.py": [
        "Live Public Timeframe Risk Geometry Diagnostic",
        "DEFAULT_INTERVALS = [\"5m\", \"15m\", \"1h\"]",
        "PUBLIC_KLINES_PATH = \"/api/v3/klines\"",
        "no_repair_applied",
        "no_parameter_changes",
        "runtime_parameters_published",
        "next_controlled_paper_pilot_start_package_allowed",
        "one_hour_cost_geometry_improved_vs_5m",
        "paper_order_created",
        "real_order_created",
        "live_trading",
    ]
}
FORBIDDEN = [
    "requests.post", "send_order(", "create_order(", "/api/v3/order", "apiSecret", "SIGNED", "X-MBX-APIKEY",
    "DEFAULT_INTERVAL = \"1h\"", "MIN_RISK_PCT = 0.010",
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
    print("r48_9_r5_audit_status=" + ("PASS" if not fail else "FAIL"))
    print(f"r48_9_r5_audit_pass_count={pass_count}")
    print(f"r48_9_r5_audit_fail_count={len(fail)}")
    if fail:
        raise SystemExit(1)

if __name__ == "__main__":
    main()
