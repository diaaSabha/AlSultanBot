from __future__ import annotations

import ast
from pathlib import Path

VERSION = "0.45.7.57-r57.22-audit"
MODULE = Path("data/regime_aware_paper_observation_final_attribution_r57_22.py")
TEST = Path("tests/test_regime_aware_paper_observation_final_attribution_r57_22.py")

REQUIRED_TOKENS = [
    "SOURCE_R57_21_REPORT",
    "SOURCE_R57_21_FINAL_REVIEW",
    "SOURCE_R57_21_PNL_TIMESERIES",
    "POSITION_ATTRIBUTION_CSV",
    "REGIME_ATTRIBUTION_CSV",
    "RISK_ATTRIBUTION_CSV",
    "PERFORMANCE_SUMMARY_JSON",
    "NEXT_STEP_RECOMMENDATION_JSON",
    "SAFETY_BOUNDARY_REVIEW_CSV",
    "budget_expansion_allowed_now",
    "paper_order_request_created",
    "real_order_request_created",
    "private_endpoint_used",
    "signed_request_used",
    "order_endpoint_used",
    "live_trading",
    "r57_22_passed",
]

BANNED_RUNTIME_TOKENS = [
    "requests.post",
    "requests.delete",
    "create_order",
    "submit_order",
    "SIGNED_ENDPOINT",
    "PRIVATE_ENDPOINT",
    "api_secret",
]


def _syntax_ok(path: Path) -> tuple[bool, str]:
    try:
        ast.parse(path.read_text(encoding="utf-8"))
        return True, "syntax ok"
    except SyntaxError as exc:
        return False, f"syntax error: {exc}"


def run_audit() -> dict:
    findings = []
    for path in (MODULE, TEST):
        findings.append({"check": f"{path}_exists", "passed": path.exists(), "detail": str(path)})
        if path.exists():
            ok, detail = _syntax_ok(path)
            findings.append({"check": f"{path}_syntax", "passed": ok, "detail": detail})

    text = MODULE.read_text(encoding="utf-8") if MODULE.exists() else ""
    for token in REQUIRED_TOKENS:
        findings.append({"check": f"required_token_{token}", "passed": token in text, "detail": token})
    for token in BANNED_RUNTIME_TOKENS:
        findings.append({"check": f"banned_token_absent_{token}", "passed": token not in text, "detail": token})

    findings.append({"check": "final_attribution_is_review_only", "passed": "FINAL_ATTRIBUTION_REVIEW_ONLY" in text and "runtime_change_allowed" in text, "detail": "review-only final attribution"})
    findings.append({"check": "budget_expansion_blocked", "passed": "budget_expansion_allowed_now" in text and "False" in text, "detail": "no immediate budget expansion"})
    findings.append({"check": "no_production_asserts", "passed": "assert " not in text, "detail": "production module must not use assert"})

    failures = [item for item in findings if not item["passed"]]
    report = {
        "r57_22_24h_regime_aware_paper_observation_final_attribution_audit_status": "PASS" if not failures else "FAIL",
        "overall_status": "PASS" if not failures else "FAIL",
        "version": VERSION,
        "finding_count": len(findings),
        "pass_count": len(findings) - len(failures),
        "fail_count": len(failures),
        "failures": failures,
    }
    return report


def main() -> None:
    report = run_audit()
    print(f"r57_22_24h_regime_aware_paper_observation_final_attribution_audit_status={report['r57_22_24h_regime_aware_paper_observation_final_attribution_audit_status']}")
    print(f"overall_status={report['overall_status']}")
    print(f"version={report['version']}")
    print(f"finding_count={report['finding_count']}")
    print(f"pass_count={report['pass_count']}")
    print(f"fail_count={report['fail_count']}")
    print(f"failures={report['failures']}")


if __name__ == "__main__":
    main()
