"""Static audit for r56.11 local read-only paper runner dry-run package."""
from __future__ import annotations

from pathlib import Path

VERSION = "0.45.7.56-r56.11-audit"
REQUIRED_FILES = [
    Path("research/local_read_only_paper_runner_dry_run_r56_11.py"),
    Path("data/local_read_only_paper_runner_dry_run_r56_11.py"),
    Path("runtime/local_read_only_paper_runner_dry_run_r56_11.py"),
    Path("tests/test_local_read_only_paper_runner_dry_run_r56_11.py"),
    Path("docs/LOCAL_READ_ONLY_PAPER_RUNNER_DRY_RUN_R56_11.md"),
]

REQUIRED_TOKENS = [
    "LOCAL_READ_ONLY_PAPER_RUNNER_DRY_RUN_REVIEW_COMPLETED",
    "LOCAL_READ_ONLY_PAPER_RUNNER_DRY_RUN_REVIEW_PASSED_NO_ORDERS_NO_AUTO_START",
    "R56_11_LOCAL_READ_ONLY_DRY_RUN_HEARTBEAT",
    "r56_11_local_read_only_paper_runner_dry_run_ledger.csv",
    "r56_11_runner_health_snapshot.json",
    "r56_11_dashboard_status.json",
    "source_r56_10_report_loaded",
    "source_r56_10_passed",
    "local_read_only_paper_runner_bootstrap_ready",
    "dry_run_review_executed",
    "dry_run_review_passed",
    "paper_runtime_started",
    "paper_runtime_autostart_enabled",
    "runner_execution_started",
    "real_credentials_loaded",
    "api_key_required",
    "private_endpoint_used",
    "signed_request_used",
    "order_endpoint_used",
    "paper_order_request_created",
    "real_order_request_created",
    "real_order_submitted",
    "live_trading",
    "network_used",
]

FORBIDDEN_EXECUTABLE_PATTERNS = [
    "create_order(",
    "send_order(",
    "submit_order(",
    "place_order(",
    "execute_order(",
    "signed_request(",
    "private_client(",
    "load_real_credentials(",
    "start_live_trading(",
    "start_paper_runtime(",
    "while True:",
    "requests.get(",
    "requests.post(",
    "httpx.",
]


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return ""


def run_audit() -> dict:
    findings = []
    failures = []

    for path in REQUIRED_FILES:
        ok = path.exists()
        findings.append((f"REQUIRED_FILE:{path}", ok))
        if not ok:
            failures.append(f"MISSING_REQUIRED_FILE:{path}")

    combined = "\n".join(_read(path) for path in REQUIRED_FILES if path.exists())
    for token in REQUIRED_TOKENS:
        ok = token in combined
        findings.append((f"REQUIRED_TOKEN:{token}", ok))
        if not ok:
            failures.append(f"MISSING_REQUIRED_TOKEN:{token}")

    for pattern in FORBIDDEN_EXECUTABLE_PATTERNS:
        ok = pattern not in combined
        findings.append((f"FORBIDDEN_EXECUTABLE_PATTERN_ABSENT:{pattern}", ok))
        if not ok:
            failures.append(f"FORBIDDEN_EXECUTABLE_PATTERN:{pattern}")

    boundary_flags = {
        "network_used": False,
        "api_key_required": False,
        "private_endpoint_used": False,
        "signed_request_used": False,
        "order_endpoint_used": False,
        "paper_order_request_created": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "paper_runtime_autostart_enabled": False,
        "live_trading_enabled": False,
        "runtime_publish_allowed": False,
        "config_write_allowed": False,
    }

    return {
        "r56_11_local_read_only_paper_runner_dry_run_audit_status": "PASS" if not failures else "FAIL",
        "overall_status": "PASS" if not failures else "FAIL",
        "version": VERSION,
        "finding_count": len(findings),
        "pass_count": sum(1 for _, ok in findings if ok),
        "fail_count": sum(1 for _, ok in findings if not ok),
        "failures": failures,
        **boundary_flags,
    }


def main() -> None:
    report = run_audit()
    for key, value in report.items():
        print(f"{key}={value}")


if __name__ == "__main__":
    main()
