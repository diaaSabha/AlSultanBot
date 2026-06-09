"""Audit for Mega Step r43.0-r1-r1 files.

This audit is intentionally local-only. It checks required files, importability,
report generation in a temporary project, and safety-lock text patterns.
"""

from __future__ import annotations

import importlib
import json
import sys
import tempfile
from pathlib import Path

REQUIRED_FILES = (
    "research/legacy_r43_test_contract_repair_full_suite_stabilization.py",
    "tests/test_legacy_r43_test_contract_repair_full_suite_stabilization.py",
    "docs/LEGACY_R43_TEST_CONTRACT_REPAIR_FULL_SUITE_STABILIZATION.md",
    "tools/audit_legacy_r43_test_contract_repair.py",
)

FORBIDDEN_RUNTIME_PATTERNS = (
    "requests.post",
    "create_order(",
    "new_order(",
    "X-" + "MBX-" + "APIKEY",
    "api_secret =",
    "secret_key =",
)


def project_root() -> Path:
    return Path.cwd().resolve()


def main() -> int:
    root = project_root()
    results = []

    for rel in REQUIRED_FILES:
        path = root / rel
        results.append((f"FILE_PRESENT::{rel}", path.exists()))

    for rel in REQUIRED_FILES:
        path = root / rel
        if not path.exists() or path.suffix != ".py":
            continue
        if rel.startswith("tools/audit_"):
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        for pattern in FORBIDDEN_RUNTIME_PATTERNS:
            results.append((f"FORBIDDEN_PATTERN_ABSENT::{rel}::{pattern}", pattern not in text))

    try:
        module = importlib.import_module("research.legacy_r43_test_contract_repair_full_suite_stabilization")
        results.append(("IMPORT_MODULE", True))
        results.append(("STEP_ID_LOCKED", getattr(module, "STEP_ID", None) == "r43.0-r1-r1"))
        results.append(("VERSION_LOCKED", getattr(module, "VERSION", None) == "0.43.0-r1-r1"))
    except Exception as exc:  # pragma: no cover
        module = None
        results.append((f"IMPORT_MODULE::{exc}", False))

    if module is not None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = Path(tmp)
            (tmp_root / "tests").mkdir()
            (tmp_root / "research").mkdir()
            (tmp_root / "memory" / "r43_public_report").mkdir(parents=True)
            (tmp_root / "memory" / "r43_public_report" / "report.json").write_text(
                json.dumps(
                    {
                        "step_id": "r43.0-r1",
                        "mega_step_decision": "SHADOW_VALIDATION_REPAIR_READY_FOR_REVIEW_NO_ACTIVATION",
                        "network_used": True,
                        "public_network_requests_executed": True,
                        "private_endpoint_used": False,
                        "signed_request_used": False,
                        "order_endpoint_used": False,
                        "real_order_request_created": False,
                        "real_order_submitted": False,
                        "live_trading_enabled": False,
                    }
                ),
                encoding="utf-8",
            )
            report = module.run_default_legacy_r43_test_contract_repair_full_suite_stabilization(
                project_root=str(tmp_root), overwrite=True, progress=False
            )
            results.append(("TEMP_RUN_COMPLETED", report.get("legacy_r43_contract_repair_status") == module.STATUS_COMPLETED))
            results.append(("TEMP_RUN_SAFETY_PASSED", report.get("safety_contract_passed") is True))
            results.append(("TEMP_RUN_NO_ACTIVATION", report.get("activation_allowed") is False))
            results.append(("TEMP_RUN_NO_ORDERS", report.get("real_order_request_created") is False and report.get("real_order_submitted") is False))
            results.append(("TEMP_RUN_NO_LIVE", report.get("live_trading_enabled") is False))

    pass_count = sum(1 for _, passed in results if passed)
    fail_count = sum(1 for _, passed in results if not passed)
    for name, passed in results:
        print(f"{name}={'PASS' if passed else 'FAIL'}")
    print(f"audit_status={'PASS' if fail_count == 0 else 'FAIL'}")
    print(f"pass_count={pass_count}")
    print(f"fail_count={fail_count}")
    return 0 if fail_count == 0 else 2


if __name__ == "__main__":
    raise SystemExit(main())
