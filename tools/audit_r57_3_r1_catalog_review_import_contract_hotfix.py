from __future__ import annotations

from pathlib import Path
import ast
import sys

VERSION = "0.45.7.57-r57.3-r1-audit"
MODULE_PATH = Path("data/autoedge_long_counter_edge_catalog_review_r57_3.py")
TEST_PATH = Path("tests/test_autoedge_long_counter_edge_catalog_review_r57_3.py")
REQUIRED_MODULE_CONSTANTS = {
    "SOURCE_TRAIN_CANDIDATES_CSV",
    "SOURCE_HOLDOUT_CANDIDATES_CSV",
    "SOURCE_SOURCE_TRAIN_CANDIDATES_CSV",
    "SOURCE_SOURCE_HOLDOUT_CANDIDATES_CSV",
    "SOURCE_REPORT_NAME",
    "REPORT_NAME",
    "CATALOG_CSV",
}
FORBIDDEN_TEST_IMPORT_TOKENS = {
    "SOURCE_SOURCE_TRAIN_CANDIDATES_CSV",
    "SOURCE_SOURCE_HOLDOUT_CANDIDATES_CSV",
}
REQUIRED_TEST_IMPORTS = {
    "SOURCE_TRAIN_CANDIDATES_CSV",
    "SOURCE_HOLDOUT_CANDIDATES_CSV",
}


def _assigned_names(tree: ast.AST) -> set[str]:
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name):
                    names.add(target.id)
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            names.add(node.target.id)
    return names


def _imported_from_module(tree: ast.AST) -> set[str]:
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module == "data.autoedge_long_counter_edge_catalog_review_r57_3":
            for alias in node.names:
                names.add(alias.name)
    return names


def main() -> int:
    failures: list[str] = []
    if not MODULE_PATH.exists():
        failures.append(f"MISSING_MODULE:{MODULE_PATH}")
    if not TEST_PATH.exists():
        failures.append(f"MISSING_TEST:{TEST_PATH}")
    module_names: set[str] = set()
    test_imports: set[str] = set()
    if MODULE_PATH.exists():
        module_tree = ast.parse(MODULE_PATH.read_text(encoding="utf-8"))
        module_names = _assigned_names(module_tree)
        missing_module = sorted(REQUIRED_MODULE_CONSTANTS - module_names)
        failures.extend(f"MISSING_MODULE_CONSTANT:{name}" for name in missing_module)
    if TEST_PATH.exists():
        test_text = TEST_PATH.read_text(encoding="utf-8")
        test_tree = ast.parse(test_text)
        test_imports = _imported_from_module(test_tree)
        missing_test_imports = sorted(REQUIRED_TEST_IMPORTS - test_imports)
        failures.extend(f"MISSING_TEST_IMPORT:{name}" for name in missing_test_imports)
        forbidden_imports = sorted(FORBIDDEN_TEST_IMPORT_TOKENS & test_imports)
        failures.extend(f"FORBIDDEN_TEST_IMPORT_REMAINS:{name}" for name in forbidden_imports)
        if "SOURCE_SOURCE_HOLDOUT_CANDIDATES_CSV" in test_text or "SOURCE_SOURCE_TRAIN_CANDIDATES_CSV" in test_text:
            failures.append("SOURCE_SOURCE_TYPOS_STILL_PRESENT_IN_TEST_TEXT")
    pass_count = 9 - len(failures)
    if pass_count < 0:
        pass_count = 0
    status = "PASS" if not failures else "FAIL"
    print(f"r57_3_r1_audit_status={status}")
    print(f"overall_status={status}")
    print(f"version={VERSION}")
    print("finding_count=9")
    print(f"pass_count={pass_count}")
    print(f"fail_count={len(failures)}")
    print(f"failures={failures}")
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
