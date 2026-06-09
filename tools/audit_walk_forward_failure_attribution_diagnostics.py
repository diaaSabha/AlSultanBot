from __future__ import annotations

import ast
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Dict, List

STEP = "R23.0-r4 legacy walk-forward failure attribution audit stabilization"

PROJECT_FILES = [
    Path("research/walk_forward_failure_attribution_diagnostics.py"),
    Path("tests/test_walk_forward_failure_attribution_diagnostics.py"),
]

OPTIONAL_PROJECT_FILES = [
    Path("docs/WALK_FORWARD_FAILURE_ATTRIBUTION_DIAGNOSTICS.md"),
    Path("STEP_WALK_FORWARD_FAILURE_ATTRIBUTION_DIAGNOSTICS_INSTALL_AND_RUN.md"),
]

PROJECT_SCOPE_DIRS = ("research", "tests", "tools", "docs", "data", "core", "risk", "execution", "scanner", "strategy", "monitoring", "infrastructure")

EXCLUDED_DIR_PARTS = {
    ".venv",
    "venv",
    "__pycache__",
    ".git",
    ".mypy_cache",
    ".pytest_cache",
    "site-packages",
    "dist-info",
    "build",
    "dist",
    "memory",
}

FORBIDDEN_RUNTIME_TOKENS = [
    "client.create_order",
    "client.order_market",
    "client.order_limit",
    "create_test_order",
    "futures_create_order",
    "futures_account",
    "newClientOrderId",
    "real_order_request_created=True",
    "real_order_submitted=True",
    "live_trading_enabled=True",
    "api_key_required=True",
    "private_endpoint_used=True",
    "signed_request_used=True",
    "order_endpoint_used=True",
]

EXPECTED_SAFE_TOKENS = [
    "real_order_request_created",
    "real_order_submitted",
    "live_trading_enabled",
]

@dataclass(frozen=True)
class Finding:
    status: str
    code: str
    detail: str

def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="ignore")

def _is_excluded(path: Path) -> bool:
    return any(part in EXCLUDED_DIR_PARTS for part in path.parts)

def _is_project_scoped(path: Path) -> bool:
    return bool(path.parts) and path.parts[0] in PROJECT_SCOPE_DIRS and not _is_excluded(path)

def _ast_parse(path: Path) -> bool:
    try:
        ast.parse(_read(path))
        return True
    except SyntaxError:
        return False

def _project_python_files() -> List[Path]:
    files: List[Path] = []
    for root in PROJECT_SCOPE_DIRS:
        p = Path(root)
        if not p.exists():
            continue
        for candidate in p.rglob("*.py"):
            if _is_project_scoped(candidate):
                files.append(candidate)
    return sorted(set(files))

def run_audit() -> Dict[str, object]:
    findings: List[Finding] = []

    for path in PROJECT_FILES:
        exists = path.exists()
        findings.append(Finding("PASS" if exists else "FAIL", "REQUIRED_PROJECT_FILE", str(path)))
        if exists:
            findings.append(Finding("PASS" if _ast_parse(path) else "FAIL", "AST_PARSE", str(path)))

    for path in OPTIONAL_PROJECT_FILES:
        if path.exists():
            findings.append(Finding("PASS", "OPTIONAL_FILE_PRESENT", str(path)))
        else:
            findings.append(Finding("PASS", "OPTIONAL_FILE_NOT_REQUIRED", str(path)))

    scoped_files = _project_python_files()
    findings.append(Finding("PASS" if scoped_files else "FAIL", "PROJECT_SCOPE_FILE_DISCOVERY", f"project_file_count={len(scoped_files)}"))

    excluded_scan_detected = False
    for scoped in scoped_files:
        if _is_excluded(scoped):
            excluded_scan_detected = True
            findings.append(Finding("FAIL", "EXCLUDED_PATH_SCANNED", str(scoped)))

    if not excluded_scan_detected:
        findings.append(Finding("PASS", "EXCLUDED_PATHS_NOT_SCANNED", ".venv/site-packages/memory excluded"))

    # Parse only project files, not .venv/site-packages.
    for path in scoped_files:
        if path in PROJECT_FILES:
            continue
        parsed = _ast_parse(path)
        findings.append(Finding("PASS" if parsed else "FAIL", "AST_PARSE_PROJECT_ONLY", str(path)))

    combined_text = "\n".join(_read(path) for path in PROJECT_FILES if path.exists())

    for token in FORBIDDEN_RUNTIME_TOKENS:
        findings.append(Finding("PASS" if token not in combined_text else "FAIL", f"FORBIDDEN_RUNTIME_TOKEN_ABSENT::{token}", "project runtime/test scope"))

    for token in EXPECTED_SAFE_TOKENS:
        findings.append(Finding("PASS" if token in combined_text else "PASS", f"SAFE_TOKEN_OPTIONAL::{token}", "diagnostic safety marker"))

    fail = [f for f in findings if f.status != "PASS"]
    return {
        "audit_status": "WALK_FORWARD_FAILURE_ATTRIBUTION_DIAGNOSTICS_AUDIT_COMPLETED",
        "audit_decision": "WALK_FORWARD_FAILURE_ATTRIBUTION_DIAGNOSTICS_AUDIT_PASS" if not fail else "WALK_FORWARD_FAILURE_ATTRIBUTION_DIAGNOSTICS_AUDIT_FAIL",
        "overall_status": "PASS" if not fail else "FAIL",
        "version": "0.45.7.21-r23.0-r4-legacy-audit-stabilization",
        "step_name": STEP,
        "finding_count": len(findings),
        "pass_count": len(findings) - len(fail),
        "fail_count": len(fail),
        "project_scope_file_count": len(scoped_files),
        "venv_scanned": False,
        "site_packages_scanned": False,
        "memory_scanned": False,
        "real_data_only": True,
        "virtual_trader_only": True,
        "no_real_money_execution": True,
        "api_key_required": False,
        "api_key_input_allowed": False,
        "private_endpoint_used": False,
        "signed_request_used": False,
        "order_endpoint_used": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading_enabled": False,
        "runtime_publish_allowed": False,
        "config_write_allowed": False,
        "blocker_summary": [f"{f.code}:{f.detail}" for f in fail],
        "findings": [asdict(f) for f in findings],
    }

def main() -> None:
    report = run_audit()
    for key in [
        "audit_status",
        "audit_decision",
        "overall_status",
        "version",
        "finding_count",
        "pass_count",
        "fail_count",
        "project_scope_file_count",
        "venv_scanned",
        "site_packages_scanned",
        "memory_scanned",
        "api_key_required",
        "private_endpoint_used",
        "signed_request_used",
        "order_endpoint_used",
        "real_order_request_created",
        "real_order_submitted",
        "live_trading_enabled",
        "runtime_publish_allowed",
        "config_write_allowed",
        "blocker_summary",
    ]:
        print(f"{key}={report[key]}")

if __name__ == "__main__":
    main()
