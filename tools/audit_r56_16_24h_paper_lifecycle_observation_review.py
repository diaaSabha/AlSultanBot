"""Static audit for r56.16 24h paper lifecycle observation review package."""
from __future__ import annotations

import ast
import json
from pathlib import Path

VERSION = "0.45.7.56-r56.16-audit"
ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / "data" / "paper_lifecycle_observation_review_r56_16.py"
TEST_FILE = ROOT / "tests" / "test_paper_lifecycle_observation_review_r56_16.py"
DOC_FILE = ROOT / "docs" / "R56_16_24H_PAPER_LIFECYCLE_OBSERVATION_REVIEW.md"
REPORT_PATH = ROOT / "memory" / "auto_edge_discovery_engine_r56" / "r56_16_24h_paper_lifecycle_observation_review_report.json"

REQUIRED_STRINGS = [
    "0.45.7.56-r56.16",
    "R56_16_24H_PAPER_LIFECYCLE_OBSERVATION_REVIEW_COMPLETED",
    "short_delta_exposure_review",
    "long_counter_edge_required",
    "price_integrity_passed",
    "paper_order_request_created",
    "real_order_request_created",
    "live_trading",
]

FORBIDDEN_IMPORTS = {"requests", "urllib", "http", "socket", "websocket", "ccxt", "binance"}
FORBIDDEN_LITERALS = [
    "/api/v3/order",
    "/fapi/v1/order",
    "order/test",
    "SIGNED",
    "apiKey",
    "secretKey",
    "create_order",
    "real_order_submitted=True",
    "live_trading=True",
]


def _record(findings, name: str, passed: bool, detail: str = "") -> None:
    findings.append({"name": name, "passed": bool(passed), "detail": detail})


def _module_imports(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    imports: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                imports.add(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom) and node.module:
            imports.add(node.module.split(".")[0])
    return imports


def run_audit() -> dict:
    findings = []
    _record(findings, "MODULE_EXISTS", MODULE.exists(), str(MODULE))
    _record(findings, "TEST_FILE_EXISTS", TEST_FILE.exists(), str(TEST_FILE))
    _record(findings, "DOC_FILE_EXISTS", DOC_FILE.exists(), str(DOC_FILE))
    if MODULE.exists():
        text = MODULE.read_text(encoding="utf-8")
        for required in REQUIRED_STRINGS:
            _record(findings, f"REQUIRED_STRING_PRESENT::{required}", required in text)
        for forbidden in FORBIDDEN_LITERALS:
            _record(findings, f"FORBIDDEN_LITERAL_ABSENT::{forbidden}", forbidden not in text)
        imports = _module_imports(MODULE)
        _record(findings, "NO_NETWORK_OR_EXCHANGE_IMPORTS", not (imports & FORBIDDEN_IMPORTS), f"imports={sorted(imports)}")
        _record(findings, "RUN_REVIEW_FUNCTION_PRESENT", "def run_review" in text)
        _record(findings, "NO_RUNTIME_START_FUNCTION_PRESENT", "runner_execution_started = True" not in text and "paper_runtime_started = True" not in text)
        _record(findings, "OPEN_EXPOSURE_NOT_MIXED_WITH_REALIZED_FLAG", "open_exposure_not_in_realized_pnl" in text)
    if TEST_FILE.exists():
        test_text = TEST_FILE.read_text(encoding="utf-8")
        _record(findings, "TESTS_COVER_SHORT_DELTA", "short_delta_exposure" in test_text)
        _record(findings, "TESTS_COVER_PRICE_INTEGRITY_BLOCK", "PRICE_INTEGRITY_NOT_PASSED" in test_text)
        _record(findings, "TESTS_COVER_OPEN_EXPOSURE", "open_exposure_not_in_realized_pnl" in test_text)
    if DOC_FILE.exists():
        doc_text = DOC_FILE.read_text(encoding="utf-8")
        _record(findings, "DOC_NO_REAL_ORDERS_BOUNDARY", "No real orders" in doc_text)
        _record(findings, "DOC_NO_ACTIVATION_BOUNDARY", "No activation" in doc_text)
    if REPORT_PATH.exists():
        try:
            report = json.loads(REPORT_PATH.read_text(encoding="utf-8"))
            _record(findings, "LATEST_REPORT_R56_16_VERSION", report.get("version") == "0.45.7.56-r56.16")
            for field in [
                "api_key_required", "private_endpoint_used", "signed_request_used", "order_endpoint_used",
                "paper_order_request_created", "real_order_request_created", "real_order_submitted",
                "live_trading", "runtime_publish_allowed", "config_write_allowed",
            ]:
                _record(findings, f"LATEST_REPORT_SAFETY_FALSE::{field}", report.get(field) is False, str(report.get(field)))
        except Exception as exc:  # pragma: no cover
            _record(findings, "LATEST_REPORT_READABLE", False, repr(exc))
    else:
        _record(findings, "LATEST_REPORT_OPTIONAL_NOT_CREATED_YET", True, "run module to create report")
    failed = [f for f in findings if not f["passed"]]
    result = {
        "r56_16_audit_status": "PASS" if not failed else "FAIL",
        "overall_status": "PASS" if not failed else "FAIL",
        "version": VERSION,
        "finding_count": len(findings),
        "pass_count": len(findings) - len(failed),
        "fail_count": len(failed),
        "failures": failed,
    }
    return result


def main() -> None:
    result = run_audit()
    for key in ["r56_16_audit_status", "overall_status", "version", "finding_count", "pass_count", "fail_count"]:
        print(f"{key}={result[key]}")
    print(f"failures={result['failures']}")
    raise SystemExit(0 if result["overall_status"] == "PASS" else 1)


if __name__ == "__main__":
    main()
