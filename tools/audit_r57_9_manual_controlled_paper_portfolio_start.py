"""Static audit for r57.9 Manual Controlled Paper Portfolio Start Package."""
from __future__ import annotations

import json
from pathlib import Path

VERSION = "0.45.7.57-r57.9-audit"
REQUIRED_FILES = [
    "data/autoedge_manual_controlled_paper_portfolio_start_r57_9.py",
    "tools/audit_r57_9_manual_controlled_paper_portfolio_start.py",
    "tests/test_autoedge_manual_controlled_paper_portfolio_start_r57_9.py",
    "docs/R57_9_MANUAL_CONTROLLED_PAPER_PORTFOLIO_START.md",
    "README_R57_9.txt",
]
REQUIRED_TOKENS = [
    "NEW_SESSION_PRESERVE_HISTORY",
    "prior_artifacts_preserved",
    "previous_runtime_state_reset",
    "legacy_runtime_state_continued",
    "legacy_open_positions_carried_forward",
    "max_paper_positions",
    "R57_8_R1",
    "paper_order_request_created",
    "real_order_request_created",
    "live_trading",
    "network_used",
    "runner_execution_started",
]
FORBIDDEN_TOKENS = [
    "requests.post",
    "requests.put",
    "requests.delete",
    "create_order",
    "fapiPrivate",
    "/api/v3/order",
    "/fapi/v1/order",
    "signed_request",
    "api_secret",
    "live_trading=True",
    "real_order_submitted=True",
    "shutil.rmtree",
]


def audit(root: Path | None = None) -> dict:
    root = Path.cwd() if root is None else Path(root)
    findings = []

    for rel in REQUIRED_FILES:
        path = root / rel
        findings.append({"check": f"file_exists:{rel}", "passed": path.exists()})

    module_path = root / "data/autoedge_manual_controlled_paper_portfolio_start_r57_9.py"
    module_text = module_path.read_text(encoding="utf-8") if module_path.exists() else ""

    for token in REQUIRED_TOKENS:
        findings.append({"check": f"required_token:{token}", "passed": token in module_text})

    for token in FORBIDDEN_TOKENS:
        findings.append({"check": f"forbidden_token_absent:{token}", "passed": token not in module_text})

    # The step must preserve earlier artifacts and start a new isolated paper portfolio session.
    findings.append({"check": "does_not_reset_previous_runtime_state", "passed": '"previous_runtime_state_reset": previous_runtime_state_reset' in module_text})
    findings.append({"check": "starts_new_session_not_legacy_continuation", "passed": '"legacy_runtime_state_continued": legacy_runtime_state_continued' in module_text})
    findings.append({"check": "position_cap_5_default", "passed": "DEFAULT_MAX_PAPER_POSITIONS = 5" in module_text})

    failures = [f for f in findings if not f["passed"]]
    result = {
        "r57_9_audit_status": "PASS" if not failures else "FAIL",
        "overall_status": "PASS" if not failures else "FAIL",
        "version": VERSION,
        "finding_count": len(findings),
        "pass_count": len(findings) - len(failures),
        "fail_count": len(failures),
        "failures": failures,
    }
    return result


def main() -> int:
    result = audit()
    print(f"r57_9_audit_status={result['r57_9_audit_status']}")
    print(f"overall_status={result['overall_status']}")
    print(f"version={result['version']}")
    print(f"finding_count={result['finding_count']}")
    print(f"pass_count={result['pass_count']}")
    print(f"fail_count={result['fail_count']}")
    print(f"failures={json.dumps(result['failures'], ensure_ascii=False)}")
    return 0 if result["overall_status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
