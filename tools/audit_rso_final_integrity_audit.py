"""Static audit for CleanFull v0.45.6.11-r9-r10 RSO Final Integrity Audit."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REQUIRED_FILES = [
    "research/rso_final_integrity_audit_constants.py",
    "research/rso_final_integrity_audit_engine.py",
    "tests/test_rso_final_integrity_audit_static.py",
    "docs/RSO_FINAL_INTEGRITY_LEAKAGE_TIME_AUDIT.md",
    "requirements-rso-final-integrity-audit.txt",
    "RUN_CLEANFULL_v0.45.6.11-r9-r10.ps1",
]
REQUIRED_TOKENS = {
    "research/rso_final_integrity_audit_engine.py": [
        "RSO Final Integrity + Leakage + Time Concentration Audit",
        "run_rso_final_integrity_audit",
        "_time_concentration",
        "_trade_contribution",
        "_rule_contribution",
        "_leakage_column_audit",
        "_cmab_online_order_integrity",
        "_symbol_adjusted_diagnostic_only",
        "No Real Money Execution",
        "GOVERNANCE_LOCKS",
    ],
    "research/rso_final_integrity_audit_constants.py": [
        "MAX_TOP_TIME_WINDOW_PNL_CONCENTRATION_PERCENT",
        "MAX_TOP_10_TRADE_PNL_CONCENTRATION_PERCENT",
        "REQUIRED_SOURCE_DECISION",
        "GOVERNANCE_LOCKS",
    ],
    "docs/RSO_FINAL_INTEGRITY_LEAKAGE_TIME_AUDIT.md": [
        "Time Concentration",
        "Leakage",
        "CMAB online-order",
        "Virtual Trader Only",
    ],
}
FORBIDDEN_TOKENS = [
    "send_order(",
    "create_order(",
    "place_order(",
    "SIGNED",
    "live_trading_enabled = True",
]


def main():
    pass_count = 0
    fail_count = 0
    failures = []
    for rel in REQUIRED_FILES:
        p = ROOT / rel
        if p.exists():
            pass_count += 1
        else:
            fail_count += 1
            failures.append(f"MISSING_FILE:{rel}")
    for rel, tokens in REQUIRED_TOKENS.items():
        p = ROOT / rel
        txt = p.read_text(encoding="utf-8") if p.exists() else ""
        for token in tokens:
            if token in txt:
                pass_count += 1
            else:
                fail_count += 1
                failures.append(f"MISSING_TOKEN:{rel}:{token}")
    scan_files = [ROOT / "research/rso_final_integrity_audit_engine.py", ROOT / "research/rso_final_integrity_audit_constants.py"]
    for p in scan_files:
        txt = p.read_text(encoding="utf-8") if p.exists() else ""
        for token in FORBIDDEN_TOKENS:
            if token in txt:
                fail_count += 1
                failures.append(f"FORBIDDEN_TOKEN:{p.name}:{token}")
            else:
                pass_count += 1
    status = "PASS" if fail_count == 0 else "FAIL"
    print(f"overall_status={status}")
    print(f"pass_count={pass_count}")
    print(f"fail_count={fail_count}")
    for f in failures:
        print(f"failure={f}")
    if fail_count:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
