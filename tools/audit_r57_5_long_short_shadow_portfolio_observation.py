"""Static audit for r57.5 LONG/SHORT Shadow Portfolio Observation."""
from __future__ import annotations

import ast
from pathlib import Path
from typing import Dict, List

VERSION = "0.45.7.57-r57.5-audit"
ROOT = Path.cwd()
MODULE = ROOT / "data" / "autoedge_long_short_shadow_portfolio_observation_r57_5.py"
TESTS = ROOT / "tests" / "test_autoedge_long_short_shadow_portfolio_observation_r57_5.py"
DOC = ROOT / "docs" / "R57_5_LONG_SHORT_SHADOW_PORTFOLIO_OBSERVATION.md"
README = ROOT / "README_R57_5.txt"

REQUIRED_STRINGS = [
    "SOURCE_R57_4_REPORT_JSON",
    "SOURCE_R57_4_TIMELINE_CSV",
    "OUTPUT_REPORT_JSON",
    "OUTPUT_OBSERVATIONS_CSV",
    "OUTPUT_CONTRACT_JSON",
    "shadow_observation_passed",
    "drawdown_guard_passed",
    "net_r_guard_passed",
    "LOCAL_REPLAY_SHADOW_OBSERVATION_FROM_R57_4_ARTIFACTS_NO_NETWORK",
    "R57_6_LONG_SHORT_PORTFOLIO_INTEGRATION_CONTRACT_REVIEW_NO_ACTIVATION",
]

FORBIDDEN_PATTERNS = [
    "requests.",
    "urllib.request",
    "http.client",
    "/api/v3/order",
    "/fapi/v1/order",
    "create_order(",
    "place_order(",
    "send_order(",
    "LIVE_TRADING = True",
    "NETWORK_USED = True",
    "PUBLIC_NETWORK_REQUESTS_EXECUTED = True",
    "RUNTIME_ACTIVATION_CREATED = True",
    "RUNNER_EXECUTION_STARTED = True",
    "CONFIG_WRITE_ALLOWED = True",
    "PARAMETER_TUNING_ALLOWED = True",
]

FALSE_CONSTANTS = [
    "NETWORK_USED",
    "PUBLIC_NETWORK_REQUESTS_EXECUTED",
    "PAPER_ORDER_REQUEST_CREATED",
    "REAL_ORDER_REQUEST_CREATED",
    "REAL_ORDER_SUBMITTED",
    "LIVE_TRADING",
    "RUNTIME_ACTIVATION_CREATED",
    "RUNNER_EXECUTION_STARTED",
    "CONFIG_WRITE_ALLOWED",
    "PARAMETER_TUNING_ALLOWED",
    "ORDER_ENDPOINT_USED",
    "SIGNED_REQUEST_USED",
    "PRIVATE_ENDPOINT_USED",
    "API_KEY_REQUIRED",
    "API_KEY_LOADED",
]


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8") if path.exists() else ""


def literal_constants(text: str) -> Dict[str, object]:
    values: Dict[str, object] = {}
    tree = ast.parse(text)
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name):
                    try:
                        values[target.id] = ast.literal_eval(node.value)
                    except Exception:
                        pass
    return values


def run_audit() -> Dict[str, object]:
    failures: List[str] = []
    checks: List[str] = []

    for path, label in [(MODULE, "MODULE"), (TESTS, "TESTS"), (DOC, "DOC"), (README, "README")]:
        if path.exists():
            checks.append(f"{label}_EXISTS")
        else:
            failures.append(f"{label}_MISSING:{path}")

    text = read_text(MODULE)
    if text:
        try:
            ast.parse(text)
            checks.append("MODULE_AST_PARSE_PASS")
        except SyntaxError as exc:
            failures.append(f"MODULE_AST_PARSE_FAIL:{exc}")

        for required in REQUIRED_STRINGS:
            if required in text:
                checks.append(f"REQUIRED_STRING_PRESENT:{required}")
            else:
                failures.append(f"REQUIRED_STRING_MISSING:{required}")

        for forbidden in FORBIDDEN_PATTERNS:
            if forbidden in text:
                failures.append(f"FORBIDDEN_PATTERN_PRESENT:{forbidden}")
            else:
                checks.append(f"FORBIDDEN_PATTERN_ABSENT:{forbidden}")

        constants = literal_constants(text)
        for name in FALSE_CONSTANTS:
            if constants.get(name) is False:
                checks.append(f"FALSE_CONSTANT_OK:{name}")
            else:
                failures.append(f"FALSE_CONSTANT_NOT_FALSE:{name}")

    overall_status = "PASS" if not failures else "FAIL"
    return {
        "r57_5_audit_status": overall_status,
        "overall_status": overall_status,
        "version": VERSION,
        "finding_count": len(checks) + len(failures),
        "pass_count": len(checks),
        "fail_count": len(failures),
        "failures": failures,
    }


def main() -> int:
    report = run_audit()
    for key in ["r57_5_audit_status", "overall_status", "version", "finding_count", "pass_count", "fail_count", "failures"]:
        print(f"{key}={report[key]}")
    return 0 if report["overall_status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
