"""Static audit for r56.9 operator approval artifact issuance."""
from __future__ import annotations

import re
from pathlib import Path

VERSION = "0.45.7.56-r56.9-audit"
TARGETS = [
    Path("research/operator_approval_artifact_r56_9.py"),
    Path("data/operator_approval_artifact_r56_9.py"),
    Path("tests/test_operator_approval_artifact_r56_9.py"),
]

FORBIDDEN_CALL_PATTERNS = [
    r"import\s+requests",
    r"\bhttpx\.",
    r"\baiohttp\.",
    r"\bClient\(",
    r"\bcreate_order\s*\(",
    r"\bsubmit_order\s*\(",
    r"\bsend_order\s*\(",
    r"\blive_order\s*\(",
    r"\breal_order_submit\s*\(",
    r"\bprivate_endpoint\s*\(",
    r"\bsigned_request\s*\(",
    r"\bload_api_key\s*\(",
    r"\bos\.environ\[[\'\"]BINANCE",
    r"\bos\.environ\[[\'\"]BYBIT",
]
REQUIRED_SNIPPETS = {
    "research/operator_approval_artifact_r56_9.py": [
        "APPROVAL_SIGNATURE",
        "PAPER_RUNTIME_MANUAL_START_READINESS_CONTRACT",
        "paper_runtime_autostart_enabled",
        "real_credentials_loaded",
        "real_order_request_created",
        "run_operator_approval_artifact_r56_9",
        "r56_9_dashboard_status.json",
    ],
    "data/operator_approval_artifact_r56_9.py": ["main"],
    "tests/test_operator_approval_artifact_r56_9.py": [
        "test_default_run_waits_for_approval_artifact",
        "test_issue_operator_approval_creates_valid_manual_start_readiness",
    ],
}


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8") if path.exists() else ""


def run_audit() -> dict:
    findings = []
    failures = []

    for path in TARGETS:
        exists = path.exists()
        findings.append((f"TARGET_EXISTS:{path}", exists))
        if not exists:
            failures.append(f"MISSING_TARGET:{path}")
            continue
        text = _read(path)
        for pattern in FORBIDDEN_CALL_PATTERNS:
            if re.search(pattern, text):
                failures.append(f"FORBIDDEN_CALL_PATTERN:{path}:{pattern}")
        for snippet in REQUIRED_SNIPPETS.get(str(path), []):
            if snippet not in text:
                failures.append(f"MISSING_REQUIRED_SNIPPET:{path}:{snippet}")

    # Contract-level checks.
    research_text = _read(Path("research/operator_approval_artifact_r56_9.py"))
    contract_checks = {
        "approval_artifact_template_created": "r56_9_operator_approval_artifact_template.json" in research_text,
        "approval_artifact_path_created": "r56_9_operator_approval_artifact.json" in research_text,
        "manual_start_contract_created": "r56_9_paper_runtime_manual_start_contract.json" in research_text,
        "no_auto_start_guard": '"paper_runtime_autostart_enabled": False' in research_text,
        "no_runtime_started_guard": '"paper_runtime_started": False' in research_text,
        "no_real_credentials_guard": '"real_credentials_loaded": False' in research_text,
        "no_paper_order_guard": '"paper_order_request_created": False' in research_text,
        "no_live_trading_guard": '"live_trading": False' in research_text,
    }
    for name, passed in contract_checks.items():
        findings.append((name, bool(passed)))
        if not passed:
            failures.append(f"CONTRACT_CHECK_FAILED:{name}")

    report = {
        "r56_9_operator_approval_artifact_audit_status": "PASS" if not failures else "FAIL",
        "overall_status": "PASS" if not failures else "FAIL",
        "version": VERSION,
        "finding_count": len(findings),
        "pass_count": sum(1 for _, passed in findings if passed),
        "fail_count": len(failures),
        "failures": failures,
        "network_used": False,
        "api_key_required": False,
        "private_endpoint_used": False,
        "signed_request_used": False,
        "order_endpoint_used": False,
        "paper_order_request_created": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "paper_runtime_autostart_enabled": False,
        "live_trading_enabled": False,
        "runtime_publish_allowed": False,
        "config_write_allowed": False,
    }
    return report


def main() -> None:
    report = run_audit()
    for key, value in report.items():
        print(f"{key}={value}")
    if report["overall_status"] != "PASS":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
