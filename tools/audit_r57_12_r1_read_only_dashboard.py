
from __future__ import annotations
from pathlib import Path

VERSION = "0.45.7.57-r57.12-r1-dashboard-audit"
ROOT = Path(__file__).resolve().parents[1]
REQUIRED = [
    ROOT / "dashboard" / "r57_12_r1_read_only_dashboard.py",
    ROOT / "tests" / "test_r57_12_r1_read_only_dashboard.py",
    ROOT / "docs" / "R57_12_R1_READ_ONLY_DASHBOARD.md",
]
REQUIRED_TOKENS = {
    ROOT / "dashboard" / "r57_12_r1_read_only_dashboard.py": [
        "position_ttl_cycles",
        "minimum_close_age_cycles",
        "continuous_pump_refill_enabled",
        "Open Unrealized PnL",
        "Total Session PnL",
        "Closed Win Rate",
        "Open Positive Share",
        "Dashboard is read-only",
    ]
}
FORBIDDEN_TOKENS = [
    "create_order(",
    "order_endpoint",
    "signed_request",
    "private_endpoint",
    "api_key_required=True",
    "live_trading=True",
    "payload_writer_enabled=True",
    "market_data_fetch_enabled=True",
]


def run_audit():
    findings = []
    for path in REQUIRED:
        findings.append((f"exists:{path.relative_to(ROOT)}", path.exists()))
    for path, tokens in REQUIRED_TOKENS.items():
        text = path.read_text(encoding="utf-8") if path.exists() else ""
        for token in tokens:
            findings.append((f"token:{token}", token in text))
    combined = "\n".join(path.read_text(encoding="utf-8", errors="ignore") for path in REQUIRED if path.exists())
    for token in FORBIDDEN_TOKENS:
        findings.append((f"forbidden_absent:{token}", token not in combined))
    failures = [name for name, passed in findings if not passed]
    return {
        "r57_12_r1_dashboard_audit_status": "PASS" if not failures else "FAIL",
        "overall_status": "PASS" if not failures else "FAIL",
        "version": VERSION,
        "finding_count": len(findings),
        "pass_count": len(findings) - len(failures),
        "fail_count": len(failures),
        "failures": failures,
    }


if __name__ == "__main__":
    report = run_audit()
    for key, value in report.items():
        print(f"{key}={value}")
    raise SystemExit(0 if report["overall_status"] == "PASS" else 1)
