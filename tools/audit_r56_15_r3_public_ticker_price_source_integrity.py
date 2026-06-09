from __future__ import annotations

from pathlib import Path
from typing import Dict, List

VERSION = "0.45.7.56-r56.15-r3-audit"

ROOT = Path(".")
REQUIRED_FILES = [
    Path("research/public_ticker_price_source_normalization_lifecycle_pnl_integrity_r56_15_r3.py"),
    Path("data/public_ticker_price_source_normalization_lifecycle_pnl_integrity_r56_15_r3.py"),
    Path("runtime/public_ticker_price_source_normalization_lifecycle_pnl_integrity_r56_15_r3.py"),
    Path("tools/audit_r56_15_r3_public_ticker_price_source_integrity.py"),
    Path("tests/test_public_ticker_price_source_integrity_r56_15_r3.py"),
    Path("docs/PUBLIC_TICKER_PRICE_SOURCE_INTEGRITY_R56_15_R3.md"),
    Path("README_R56_15_R3.txt"),
]

REQUIRED_TOKENS = [
    "PUBLIC_TICKER_PRICE_SOURCE_NORMALIZATION_LIFECYCLE_PNL_INTEGRITY_COMPLETED",
    "PUBLIC_TICKER_PRICE_SOURCE_NORMALIZATION_READY_FOR_24H_LIFECYCLE_OBSERVATION_NO_ORDERS",
    "NORMALIZED_PRICE_SOURCE_FIELD",
    "lastPrice",
    "entry_source_field",
    "exit_source_field",
    "same_snapshot_close_blocked",
    "MIN_OBSERVATION_AGE_CYCLES",
    "ABNORMAL_PRICE_JUMP_REJECTED",
    "PRICE_SOURCE_FIELD_MISMATCH",
    "r56_15_r3_raw_ticker_price_source_audit.csv",
    "r56_15_r3_price_integrity_rejections.csv",
    "rejected_price_source_mismatch_count",
    "rejected_same_snapshot_close_count",
    "rejected_abnormal_jump_count",
    "paper_order_request_created",
    "real_order_request_created",
    "real_order_submitted",
    "live_trading",
    "runtime_publish_allowed",
    "config_write_allowed",
]

FORBIDDEN_TOKENS = [
    "api_key_required = True",
    "private_endpoint_used = True",
    "signed_request_used = True",
    "order_endpoint_used = True",
    "paper_order_request_created = True",
    "real_order_request_created = True",
    "real_order_submitted = True",
    "live_trading = True",
    "runtime_publish_allowed = True",
    "config_write_allowed = True",
    "futures_create",
    "margin_create",
    "new_order(",
    "submit_order(",
    "send_order(",
    "place_order(",
    "Client(",
    "AsyncClient(",
    "requests.",
    "httpx.",
]

TEST_TOKENS = [
    "test_raw_ticker_audit_uses_last_price_only",
    "test_same_snapshot_or_min_age_close_is_blocked",
    "test_abnormal_jump_is_rejected",
    "test_lifecycle_outputs_no_orders",
    "test_audit_passes",
    "run_default_public_ticker_price_source_normalization_lifecycle_pnl_integrity",
]


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except Exception:
        return ""


def run_audit(root: Path | str = ROOT) -> Dict[str, object]:
    root = Path(root)
    findings: List[Dict[str, str]] = []
    for rel in REQUIRED_FILES:
        findings.append({"status": "PASS" if (root / rel).exists() else "FAIL", "code": "FILE_EXISTS", "detail": str(rel)})

    research_path = root / REQUIRED_FILES[0]
    test_path = root / Path("tests/test_public_ticker_price_source_integrity_r56_15_r3.py")
    research_text = _read(research_path)
    test_text = _read(test_path)

    for token in REQUIRED_TOKENS:
        findings.append({"status": "PASS" if token in research_text else "FAIL", "code": f"REQUIRED_TOKEN::{token}", "detail": str(research_path)})
    for token in FORBIDDEN_TOKENS:
        findings.append({"status": "PASS" if token not in research_text else "FAIL", "code": f"FORBIDDEN_TOKEN::{token}", "detail": str(research_path)})
    for token in TEST_TOKENS:
        findings.append({"status": "PASS" if token in test_text else "FAIL", "code": f"TEST_TOKEN::{token}", "detail": str(test_path)})

    fail_count = sum(1 for f in findings if f["status"] == "FAIL")
    return {
        "r56_15_r3_public_ticker_price_source_integrity_audit_status": "PASS" if fail_count == 0 else "FAIL",
        "overall_status": "PASS" if fail_count == 0 else "FAIL",
        "version": VERSION,
        "finding_count": len(findings),
        "pass_count": len(findings) - fail_count,
        "fail_count": fail_count,
        "failures": [f for f in findings if f["status"] == "FAIL"],
        "network_used": False,
        "api_key_required": False,
        "private_endpoint_used": False,
        "signed_request_used": False,
        "order_endpoint_used": False,
        "paper_order_request_created": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading_enabled": False,
        "runtime_publish_allowed": False,
        "config_write_allowed": False,
    }


def main() -> None:
    report = run_audit()
    for key in [
        "r56_15_r3_public_ticker_price_source_integrity_audit_status", "overall_status", "version", "finding_count", "pass_count", "fail_count", "failures",
        "network_used", "api_key_required", "private_endpoint_used", "signed_request_used", "order_endpoint_used", "paper_order_request_created", "real_order_request_created", "real_order_submitted", "live_trading_enabled", "runtime_publish_allowed", "config_write_allowed",
    ]:
        print(f"{key}={report[key]}")


if __name__ == "__main__":
    main()
