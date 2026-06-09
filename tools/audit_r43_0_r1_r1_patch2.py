from __future__ import annotations

import ast
import importlib
import sys
from pathlib import Path

REQUIRED_FILES = [
    Path("research/paper_runtime_shadow_validation_controlled_micro_sizing_candidate.py"),
    Path("tests/test_paper_runtime_shadow_validation_controlled_micro_sizing_candidate_r1_r1_patch2.py"),
    Path("docs/R43_0_R1_R1_PATCH2_LEGACY_TEST_CONTRACT_REPAIR.md"),
]

FORBIDDEN_PATTERNS = [
    "api_key_input_allowed = True",
    "api_key_required = True",
    "private_endpoint_used = True",
    "signed_request_used = True",
    "order_endpoint_used = True",
    "real_order_request_created = True",
    "real_order_submitted = True",
    "live_trading_enabled = True",
    "candidate_activated = True",
]


def main() -> int:
    failures = []
    passes = []

    for path in REQUIRED_FILES:
        if path.exists():
            passes.append(f"FILE_PRESENT:{path}")
        else:
            failures.append(f"FILE_MISSING:{path}")

    module_path = Path("research/paper_runtime_shadow_validation_controlled_micro_sizing_candidate.py")
    if module_path.exists():
        text = module_path.read_text(encoding="utf-8")
        try:
            ast.parse(text)
            passes.append("MODULE_AST_PARSE_OK")
        except SyntaxError as exc:
            failures.append(f"MODULE_AST_PARSE_FAILED:{exc}")
        for pattern in FORBIDDEN_PATTERNS:
            if pattern in text:
                failures.append(f"FORBIDDEN_PATTERN:{pattern}")
            else:
                passes.append(f"FORBIDDEN_PATTERN_ABSENT:{pattern}")

    try:
        mod = importlib.import_module("research.paper_runtime_shadow_validation_controlled_micro_sizing_candidate")
        version = getattr(mod, "VERSION", "")
        if version == "0.43.0-r1-r1-patch2":
            passes.append("PATCH2_VERSION_IMPORTED")
        else:
            failures.append(f"PATCH2_VERSION_IMPORT_MISMATCH:{version}")
    except Exception as exc:
        failures.append(f"PATCH2_IMPORT_FAILED:{exc}")

    print(f"audit_status={'PASS' if not failures else 'FAIL'}")
    print(f"pass_count={len(passes)}")
    print(f"fail_count={len(failures)}")
    for item in failures:
        print(f"FAIL:{item}")
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
