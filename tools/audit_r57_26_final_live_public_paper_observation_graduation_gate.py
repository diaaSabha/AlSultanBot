from __future__ import annotations

import ast
from pathlib import Path

VERSION = "0.45.7.57-r57.26-audit"
MODULE = Path("data/final_live_public_paper_observation_graduation_gate_r57_26.py")
TEST = Path("tests/test_final_live_public_paper_observation_graduation_gate_r57_26.py")

REQUIRED_TOKENS = [
    "SOURCE_R57_25_REPORT",
    "SOURCE_R57_25_PORTFOLIO_TS",
    "SOURCE_R57_25_POSITION_TS",
    "SOURCE_R57_25_SAFETY",
    "r57_26_final_live_public_paper_observation_graduation_gate_report.json",
    "r57_26_performance_attribution.csv",
    "r57_26_stability_attribution.csv",
    "r57_26_budget_decision.json",
    "r57_26_final_runtime_plan.json",
    "R57_26_FINAL_GATE_COMPLETED_EXTEND_72H_PUBLIC_PAPER_OBSERVATION_NO_BUDGET_EXPANSION",
    "budget_expansion_allowed_now",
    "activation_allowed",
    "runtime_change_allowed",
    "order_creation_allowed",
    "paper_order_request_created",
    "real_order_request_created",
    "real_order_submitted",
    "private_endpoint_used",
    "signed_request_used",
    "order_endpoint_used",
    "live_trading",
    "network_used",
    "review_only",
]
FORBIDDEN_TOKENS = [
    "urlopen(",
    "Request(",
    "/api/v3/order",
    "/api/v3/account",
    "/sapi/",
    "api_key",
    "secret_key",
    "signed_request_used = True",
    "order_endpoint_used = True",
    "real_order_submitted = True",
    "live_trading = True",
    "budget_expansion_allowed_now = True",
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
        "r57_26_final_live_public_paper_observation_graduation_gate_audit_status": "PASS" if fail_count == 0 else "FAIL",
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
