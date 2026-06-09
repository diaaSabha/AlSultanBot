from __future__ import annotations

import ast
from pathlib import Path

REQUIRED_FILES = [
    "data/live_public_paper_observation_pipeline_bound_r60_15.py",
    "tools/audit_r60_15_pre_entry_pipeline_binding.py",
    "tests/test_pre_entry_pipeline_binding_r60_15.py",
]

REQUIRED_TERMS = [
    "R60_15_PRE_ENTRY_PIPELINE_BINDING_CANDIDATE_HANDOFF_GUARD_HF3_COMPLETED",
    "candidate_handoff_guard_enabled",
    "R60_14_UNBOUND_DELEGATION_BLOCKED_BY_HF3_HANDOFF_GUARD",
    "bound_candidate_contract_created",
    "r60_15_bound_candidate_contract_latest.json",
    "invalid_unbound_r60_14_observation_detected",
    "R60_14_BOUND_CANDIDATE_CONSUMER_REQUIRED",
    "fresh_pipeline_ran_before_entry",
    "public_network_allowed_for_r60_1_precheck",
    "semantic_layer_pass_enforced",
    "--allow-public-network",
    "FRESH_PIPELINE_LAYER_SEMANTIC_FAILURE",
    "entry_from_cached_regime_allowed",
    "entry_without_r60_7_r1_approval_allowed",
    "WAIT_AND_RECHECK_FRESH_PIPELINE_NEXT_CYCLE",
    "r60.2_regime_classifier",
    "r60.3_signal_generator",
    "r60.4_entry_quality_gate",
    "r60.7-r1_dry_cycle_rerun",
    "pipeline_approved",
    "paper_observation_opened",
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

    module_path = root / "data/live_public_paper_observation_pipeline_bound_r60_15.py"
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
        "audit_name": "R60_15_HF3_CANDIDATE_HANDOFF_GUARD_AUDIT",
        "overall_status": "PASS" if fail_count == 0 else "FAIL",
        "pass_count": len(findings) - fail_count,
        "fail_count": fail_count,
        "findings": findings,
    }


def main() -> None:
    report = run_audit()
    print(f"r60_15_hf3_candidate_handoff_guard_audit_status={report['overall_status']}")
    print(f"pass_count={report['pass_count']}")
    print(f"fail_count={report['fail_count']}")
    print(f"failures={[f for f in report['findings'] if f['status'] == 'FAIL']}")


if __name__ == "__main__":
    main()
