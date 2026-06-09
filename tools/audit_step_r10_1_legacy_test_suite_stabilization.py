from __future__ import annotations

import ast
import json
from pathlib import Path

AUDIT_FILES = [
    Path("tools/audit_clean_full_project.py"),
    Path("tools/audit_market_state_labeler_validation_diagnostics.py"),
    Path("tools/audit_professional_labeling_architecture.py"),
    Path("tools/audit_professional_triple_barrier_labeler.py"),
    Path("tools/audit_walk_forward_failure_attribution_diagnostics.py"),
]
EXIT_RR_FILE = Path("research/exit_rr_pnl_integrity_repair_engine.py")


def check_file(path: Path) -> dict:
    item = {"path": str(path), "exists": path.exists(), "ast_ok": False, "safe_read_helper": False, "recursive_safe_read": False}
    if not path.exists():
        return item
    text = path.read_text(encoding="utf-8")
    item["safe_read_helper"] = "_r10_1_safe_read_text" in text
    item["recursive_safe_read"] = "return _safe_read_text(path) if path.exists() and path.is_file() else" in text
    try:
        ast.parse(text)
        item["ast_ok"] = True
    except SyntaxError as exc:
        item["ast_error"] = str(exc)
    return item


def main() -> int:
    audit_results = [check_file(path) for path in AUDIT_FILES]
    exit_item = {"path": str(EXIT_RR_FILE), "exists": EXIT_RR_FILE.exists(), "wrapper_present": False, "ast_ok": False}
    if EXIT_RR_FILE.exists():
        text = EXIT_RR_FILE.read_text(encoding="utf-8")
        exit_item["wrapper_present"] = "STEP_R10_1_EXIT_RR_TEST_ISOLATION_WRAPPER" in text
        try:
            ast.parse(text)
            exit_item["ast_ok"] = True
        except SyntaxError as exc:
            exit_item["ast_error"] = str(exc)
    failures = []
    for item in audit_results:
        if not item["exists"] or not item["ast_ok"] or not item["safe_read_helper"] or item["recursive_safe_read"]:
            failures.append(item)
    if not exit_item["exists"] or not exit_item["ast_ok"] or not exit_item["wrapper_present"]:
        failures.append(exit_item)
    report = {
        "audit_name": "audit_step_r10_1_legacy_test_suite_stabilization",
        "overall_status": "PASS" if not failures else "FAIL",
        "fail_count": len(failures),
        "audit_results": audit_results,
        "exit_rr_result": exit_item,
        "failures": failures,
    }
    print(json.dumps(report, indent=2))
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
