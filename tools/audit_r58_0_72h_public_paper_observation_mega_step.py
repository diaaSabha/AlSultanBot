from __future__ import annotations

import ast
from pathlib import Path

VERSION = "0.45.7.58-r58.0-r1-audit"
MODULE = Path("data/seventy_two_hour_public_paper_observation_mega_step_r58_0.py")
TEST = Path("tests/test_72h_public_paper_observation_mega_step_r58_0.py")

REQUIRED_TOKENS = [
    "SOURCE_R57_26_REPORT",
    "SOURCE_R57_24_ENTRY_REPAIR",
    "r57_24_live_public_reference_integrity_multi_cycle_24h_attribution",
    "SOURCE_R57_26_PASSED",
    "SOURCE_ENTRY_REFERENCE_INTEGRITY_PASSED",
    "PUBLIC_NETWORK_EXPLICIT_FLAG_REQUIRED",
    "PUBLIC_MARKET_DATA_ONLY",
    "ENTRY_PRICE_REQUIRED_FOR_PNL",
    "REFERENCE_PRICE_MUST_NOT_EQUAL_BUDGET",
    "BUDGET_EXPANSION_BLOCKED",
    "r58_0_public_price_observation_cycles.csv",
    "r58_0_position_pnl_timeseries.csv",
    "r58_0_portfolio_pnl_timeseries.csv",
    "r58_0_final_observation_review.json",
    "budget_expansion_allowed_now",
    "private_endpoint_used",
    "signed_request_used",
    "order_endpoint_used",
    "real_order_submitted",
    "/api/v3/ticker/price",
]
FORBIDDEN_TOKENS = [
    "/api/v3/order",
    "/api/v3/account",
    "/sapi/",
    "api_key",
    "secret_key",
    "signed_request_used = True",
    "order_endpoint_used = True",
    "real_order_submitted = True",
    "live_trading = True",
]


def _check() -> dict:
    failures = []
    checks = []
    for path in [MODULE, TEST]:
        exists = path.exists()
        checks.append((f"exists:{path}", exists))
        if exists and path.suffix == ".py":
            try:
                ast.parse(path.read_text(encoding="utf-8"))
                checks.append((f"syntax:{path}", True))
            except SyntaxError as exc:
                checks.append((f"syntax:{path}", False))
                failures.append(f"SYNTAX_ERROR:{path}:{exc}")
    text = MODULE.read_text(encoding="utf-8") if MODULE.exists() else ""
    for token in REQUIRED_TOKENS:
        ok = token in text
        checks.append((f"required_token:{token}", ok))
        if not ok:
            failures.append(f"MISSING_REQUIRED_TOKEN:{token}")
    for token in FORBIDDEN_TOKENS:
        ok = token not in text
        checks.append((f"forbidden_token_absent:{token}", ok))
        if not ok:
            failures.append(f"FORBIDDEN_TOKEN_PRESENT:{token}")
    pass_count = sum(1 for _, ok in checks if ok)
    fail_count = len(checks) - pass_count
    return {
        "r58_0_72h_public_paper_observation_mega_step_audit_status": "PASS" if fail_count == 0 else "FAIL",
        "overall_status": "PASS" if fail_count == 0 else "FAIL",
        "version": VERSION,
        "finding_count": len(checks),
        "pass_count": pass_count,
        "fail_count": fail_count,
        "failures": failures,
    }


def main() -> int:
    report = _check()
    for key, value in report.items():
        print(f"{key}={value}")
    return 0 if report["overall_status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
