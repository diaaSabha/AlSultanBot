from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Dict, List
import ast


@dataclass(frozen=True)
class Finding:
    status: str
    code: str
    detail: str


REQUIRED_FILES = [
    Path("tools/repair_project_root_archive_compatibility.py"),
    Path("tools/audit_root_runbook_archive_compatibility.py"),
    Path("tests/test_root_runbook_archive_compatibility.py"),
    Path("docs/ROOT_RUNBOOK_ARCHIVE_COMPATIBILITY_REPAIR.md"),
]

REQUIRED_TOKENS = [
    "repair_project_root_archive_compatibility",
    "RESTORED_ROOT_COMPATIBILITY_COPY_ARCHIVE_PRESERVED",
    "docs/project_runbooks_archive",
    "runtime_dirs_touched",
    "archive_preserved",
    "runtime_publish_allowed",
    "config_write_allowed",
    "paper_execution_enabled",
    "real_order_request_created",
    "real_order_submitted",
    "live_trading_enabled",
]


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="ignore")


def _ast_ok(path: Path) -> bool:
    try:
        ast.parse(_read(path))
        return True
    except SyntaxError:
        return False


def run_audit() -> Dict[str, object]:
    findings: List[Finding] = []
    for path in REQUIRED_FILES:
        findings.append(Finding("PASS" if path.exists() else "FAIL", "FILE_EXISTS", str(path)))
        if path.exists() and path.suffix == ".py":
            findings.append(Finding("PASS" if _ast_ok(path) else "FAIL", "AST_PARSE", str(path)))

    text = _read(Path("tools/repair_project_root_archive_compatibility.py")) if Path("tools/repair_project_root_archive_compatibility.py").exists() else ""
    for token in REQUIRED_TOKENS:
        findings.append(Finding("PASS" if token in text else "FAIL", f"REQUIRED_TOKEN::{token}", token))

    fail_count = sum(1 for item in findings if item.status == "FAIL")
    return {
        "audit_status": "ROOT_RUNBOOK_ARCHIVE_COMPATIBILITY_AUDIT_COMPLETED",
        "audit_decision": "ROOT_RUNBOOK_ARCHIVE_COMPATIBILITY_AUDIT_PASS" if fail_count == 0 else "ROOT_RUNBOOK_ARCHIVE_COMPATIBILITY_AUDIT_FAIL",
        "overall_status": "PASS" if fail_count == 0 else "FAIL",
        "finding_count": len(findings),
        "pass_count": sum(1 for item in findings if item.status == "PASS"),
        "fail_count": fail_count,
        "findings_as_dicts": [asdict(item) for item in findings],
        "runtime_dirs_touched": False,
        "runtime_publish_allowed": False,
        "config_write_allowed": False,
        "blocker_summary": sorted({item.code for item in findings if item.status == "FAIL"}),
    }


def main() -> None:
    report = run_audit()
    for key in [
        "audit_status",
        "audit_decision",
        "overall_status",
        "finding_count",
        "pass_count",
        "fail_count",
        "runtime_dirs_touched",
        "runtime_publish_allowed",
        "config_write_allowed",
        "blocker_summary",
    ]:
        print(f"{key}={report[key]}")


if __name__ == "__main__":
    main()
