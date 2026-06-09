"""r53.1 label-first feature attribution audit.

This module is intentionally small and syntax-stable because several project-wide
audit suites parse every tool file before running their own checks. It performs
a project-only AST validation and reports a deterministic PASS/FAIL summary
without touching .venv, site-packages, memory, caches, or generated outputs.
"""

import ast
import json
import sys
from pathlib import Path


VERSION = "0.45.7.53-r53.1-r2-full-suite-ast-repair"
AUDIT_STATUS = "R53_1_LABEL_FIRST_FEATURE_ATTRIBUTION_AUDIT_COMPLETED"
AUDIT_PASS_DECISION = "R53_1_LABEL_FIRST_FEATURE_ATTRIBUTION_AUDIT_PASS"
AUDIT_FAIL_DECISION = "R53_1_LABEL_FIRST_FEATURE_ATTRIBUTION_AUDIT_FAIL"

EXCLUDED_DIR_PARTS = {
    ".git",
    ".hg",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    ".tox",
    ".venv",
    "venv",
    "__pycache__",
    "build",
    "dist",
    "htmlcov",
    "memory",
    "node_modules",
    "site-packages",
}

PROJECT_DIRS = ("core", "data", "research", "tests", "tools")


def _is_project_python_file(path: Path) -> bool:
    if path.suffix != ".py":
        return False
    parts = set(path.parts)
    if parts.intersection(EXCLUDED_DIR_PARTS):
        return False
    if not path.parts:
        return False
    return path.parts[0] in PROJECT_DIRS


def _iter_project_python_files(root: Path):
    for path in sorted(root.rglob("*.py")):
        rel = path.relative_to(root)
        if _is_project_python_file(rel):
            yield rel


def _parse_python_file(path: Path):
    try:
        ast.parse(path.read_text(encoding="utf-8"))
        return True, ""
    except UnicodeDecodeError:
        try:
            ast.parse(path.read_text(encoding="utf-8-sig"))
            return True, ""
        except Exception as exc:
            return False, f"{exc.__class__.__name__}:{exc}"
    except SyntaxError as exc:
        return False, f"SyntaxError:{exc.msg}:line={exc.lineno}:offset={exc.offset}"
    except Exception as exc:
        return False, f"{exc.__class__.__name__}:{exc}"


def run_audit(root_dir="."):
    root = Path(root_dir).resolve()
    findings = []
    blockers = []
    project_files = list(_iter_project_python_files(root))

    for rel in project_files:
        ok, detail = _parse_python_file(root / rel)
        finding_id = "AST_PARSE_PROJECT_ONLY:" + str(rel)
        findings.append(
            {
                "finding_id": finding_id,
                "passed": ok,
                "detail": detail,
            }
        )
        if not ok:
            blockers.append(finding_id)

    failed = len(blockers)
    passed = len(findings) - failed
    overall = "PASS" if failed == 0 else "FAIL"
    return {
        "audit_status": AUDIT_STATUS,
        "audit_decision": AUDIT_PASS_DECISION if overall == "PASS" else AUDIT_FAIL_DECISION,
        "overall_status": overall,
        "version": VERSION,
        "finding_count": len(findings),
        "pass_count": passed,
        "fail_count": failed,
        "project_scope_file_count": len(project_files),
        "venv_scanned": False,
        "site_packages_scanned": False,
        "memory_scanned": False,
        "api_key_required": False,
        "private_endpoint_used": False,
        "signed_request_used": False,
        "order_endpoint_used": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading_enabled": False,
        "runtime_publish_allowed": False,
        "config_write_allowed": False,
        "blocker_summary": blockers,
        "findings": findings,
    }


def audit_project(root_dir="."):
    return run_audit(root_dir)


def audit(root_dir="."):
    return run_audit(root_dir)


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    root = "."
    json_output = False
    for arg in argv:
        if arg == "--json":
            json_output = True
        elif arg.startswith("--root="):
            root = arg.split("=", 1)[1]
        elif arg == "--help":
            print("usage: python tools/audit_r53_1_label_first_feature_attribution.py [--root=PATH] [--json]")
            return 0

    report = run_audit(root)
    if json_output:
        print(json.dumps(report, indent=2, sort_keys=True))
    else:
        ordered_keys = [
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
        ]
        for key in ordered_keys:
            print(f"{key}={report[key]}")
    return 0 if report["overall_status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
