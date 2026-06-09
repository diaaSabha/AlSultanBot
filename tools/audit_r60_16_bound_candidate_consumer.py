from __future__ import annotations

import ast
from pathlib import Path

REQUIRED_FILES = [
    "data/bound_candidate_paper_observation_consumer_r60_16.py",
    "tools/audit_r60_16_bound_candidate_consumer.py",
    "tests/test_bound_candidate_paper_observation_consumer_r60_16.py",
]

REQUIRED_TERMS = [
    "R60_16_BOUND_CANDIDATE_CONSUMER_COMPLETED",
    "r60_15_bound_candidate_contract_latest.json",
    "candidate_match_verified",
    "BOUND_CANDIDATE_CONTRACT_MISSING",
    "SOURCE_PIPELINE_NOT_APPROVED",
    "source_dry_candidate_carry_forward",
    "candidate_symbol",
    "candidate_edge_type",
    "candidate_direction",
    "paper_order_request_created",
    "real_order_request_created",
    "real_order_submitted",
    "live_trading",
    "private_endpoint_used",
    "signed_request_used",
    "order_endpoint_used",
    "/api/v3/ticker/price",
    "/api/v3/klines",
]

_FORBIDDEN_PARTS = [
    (".", "create_order", "("),
    (".", "submit_order", "("),
    ("private_endpoint_used", "=", "True"),
    ("signed_request_used", "=", "True"),
    ("order_endpoint_used", "=", "True"),
    ("real_order_submitted", "=", "True"),
    ("live_trading", "=", "True"),
    ("runtime_publish_allowed", "=", "True"),
    ("config_write_allowed", "=", "True"),
]


def _forbidden_terms() -> list[str]:
    return ["".join(parts) for parts in _FORBIDDEN_PARTS]


def run_audit() -> dict:
    root = Path.cwd()
    findings = []

    def add(check: str, detail: str, passed: bool):
        findings.append({"check": check, "detail": detail, "status": "PASS" if passed else "FAIL"})

    for rel in REQUIRED_FILES:
        add("REQUIRED_FILE", rel, (root / rel).exists())

    module_path = root / "data/bound_candidate_paper_observation_consumer_r60_16.py"
    text = module_path.read_text(encoding="utf-8") if module_path.exists() else ""

    try:
        ast.parse(text)
        add("AST_PARSE", str(module_path), True)
    except Exception as exc:
        add("AST_PARSE", repr(exc), False)

    for term in REQUIRED_TERMS:
        add(f"REQUIRED_TERM::{term}", term, term in text)

    for term in _forbidden_terms():
        add(f"FORBIDDEN_TERM::{term}", term, term not in text)

    fail_count = sum(1 for f in findings if f["status"] == "FAIL")
    return {
        "audit_name": "R60_16_BOUND_CANDIDATE_CONSUMER_AUDIT",
        "overall_status": "PASS" if fail_count == 0 else "FAIL",
        "pass_count": len(findings) - fail_count,
        "fail_count": fail_count,
        "findings": findings,
    }


def main() -> None:
    report = run_audit()
    print(f"r60_16_bound_candidate_consumer_audit_status={report['overall_status']}")
    print(f"pass_count={report['pass_count']}")
    print(f"fail_count={report['fail_count']}")
    print(f"failures={[f for f in report['findings'] if f['status'] == 'FAIL']}")


if __name__ == "__main__":
    main()
