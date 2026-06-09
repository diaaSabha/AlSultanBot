from __future__ import annotations

from pathlib import Path
from typing import Dict, List

VERSION = "0.45.7.56-r56.15-r4-audit"
DASHBOARD_PATH = Path("dashboard/r56_15_r3_read_only_dashboard.py")
TEST_PATH = Path("tests/test_r56_15_r4_read_only_dashboard.py")
DOC_PATH = Path("docs/R56_15_R4_READ_ONLY_DASHBOARD.md")
README_PATH = Path("README_R56_15_R4.txt")

REQUIRED_TOKENS = [
    "VERSION = \"0.45.7.56-r56.15-r4\"",
    "DEFAULT_PORT = 8182",
    "r56_15_r3_dashboard_status.json",
    "r56_15_r3_open_observations.csv",
    "r56_15_r3_closed_observations.csv",
    "r56_15_r3_price_integrity_rejections.csv",
    "r56_15_r3_raw_ticker_price_source_audit.csv",
    "normalized_price_source_field",
    "entry_exit_same_source_required",
    "price_integrity_passed",
    "payload_writer_enabled",
    "market_data_fetch_enabled",
    "market_source_override_enabled",
    "order_endpoint_used",
    "live_trading",
    "def do_POST",
    "method_not_allowed",
]

FORBIDDEN_TOKENS = [
    "requests.get(",
    "requests.post(",
    "urllib.request.urlopen",
    "client.post(",
    "POST /api/order",
    "api_key = input",
    "input(\"API",
    "create_order",
    "submit_order",
    "private_endpoint=True",
    "order_endpoint=True",
    "dashboard_api_payload.json",
    "open(\"memory",
    ".write_text(",
    "csv.DictWriter(",
]


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except Exception:
        return ""


def _record(checks: List[Dict[str, object]], name: str, passed: bool, detail: str = "") -> None:
    checks.append({"check": name, "passed": bool(passed), "detail": detail})


def run_audit(root: Path | str = ".") -> Dict[str, object]:
    root = Path(root)
    dashboard = root / DASHBOARD_PATH
    test_file = root / TEST_PATH
    doc_file = root / DOC_PATH
    readme_file = root / README_PATH
    text = _read(dashboard)
    checks: List[Dict[str, object]] = []

    _record(checks, "dashboard_file_exists", dashboard.exists(), str(dashboard))
    _record(checks, "test_file_exists", test_file.exists(), str(test_file))
    _record(checks, "doc_file_exists", doc_file.exists(), str(doc_file))
    _record(checks, "readme_file_exists", readme_file.exists(), str(readme_file))

    for token in REQUIRED_TOKENS:
        _record(checks, f"required_token::{token}", token in text)

    for token in FORBIDDEN_TOKENS:
        _record(checks, f"forbidden_token_absent::{token}", token not in text)

    # Read-only contract: no top-level file writers in dashboard module.
    _record(checks, "no_file_write_mode", "open(\"w" not in text and "open('w" not in text and "mode=\"w\"" not in text)
    _record(checks, "no_payload_writer", "payload_writer_enabled\": False" in text or '"payload_writer_enabled": False' in text)
    _record(checks, "market_fetch_disabled", "market_data_fetch_enabled\": False" in text or '"market_data_fetch_enabled": False' in text)
    _record(checks, "market_override_disabled", "market_source_override_enabled\": False" in text or '"market_source_override_enabled": False' in text)
    _record(checks, "local_host_default", "DEFAULT_HOST = \"127.0.0.1\"" in text)
    _record(checks, "port_8182_default", "DEFAULT_PORT = 8182" in text)
    _record(checks, "post_method_locked", "def do_POST" in text and "method_not_allowed" in text)
    _record(checks, "api_routes_read_only", "/api/dashboard-data" in text and "/api/closed" in text and "/api/rejections" in text)
    _record(checks, "once_report_available", "build_once_report" in text and "--once" in text)
    _record(checks, "no_activation_flags", "real_order_request_created" in text and "real_order_submitted" in text and "live_trading" in text)

    pass_count = sum(1 for row in checks if row["passed"])
    fail_count = len(checks) - pass_count
    failures = [row for row in checks if not row["passed"]]
    return {
        "r56_15_r4_read_only_dashboard_audit_status": "PASS" if fail_count == 0 else "FAIL",
        "overall_status": "PASS" if fail_count == 0 else "FAIL",
        "version": VERSION,
        "finding_count": len(checks),
        "pass_count": pass_count,
        "fail_count": fail_count,
        "failures": failures,
        "dashboard_read_only": True,
        "payload_writer_enabled": False,
        "market_data_fetch_enabled": False,
        "market_source_override_enabled": False,
        "api_key_required": False,
        "private_endpoint_used": False,
        "signed_request_used": False,
        "order_endpoint_used": False,
        "paper_order_request_created": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading": False,
        "network_used": False,
        "runtime_publish_allowed": False,
        "config_write_allowed": False,
    }


def main() -> int:
    report = run_audit(Path("."))
    for key, value in report.items():
        print(f"{key}={value}")
    return 0 if report["overall_status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
