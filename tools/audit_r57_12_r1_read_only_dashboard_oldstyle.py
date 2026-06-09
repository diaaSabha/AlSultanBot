from __future__ import annotations

from pathlib import Path

REQUIRED_FILES = [
    Path("dashboard/r57_12_r1_read_only_dashboard.py"),
    Path("tests/test_r57_12_r1_read_only_dashboard_oldstyle.py"),
    Path("docs/R57_12_R1_READ_ONLY_DASHBOARD_OLDSTYLE.md"),
]
REQUIRED_TEXT = {
    Path("dashboard/r57_12_r1_read_only_dashboard.py"): [
        "VERSION = \"0.45.7.57-r57.12-r1-dashboard-oldstyle-r2\"",
        "STATUS_FILE = \"r57_12_r1_dashboard_status.json\"",
        "OPEN_FILE = \"r57_12_r1_open_positions.csv\"",
        "CLOSED_FILE = \"r57_12_r1_closed_positions.csv\"",
        "POSITION_TTL_CYCLES = 5",
        "MIN_CLOSE_AGE_CYCLES = 2",
        "Closed Observations",
        "Win Rate",
        "Net R",
        "Paper PnL",
        "Edge Breakdown",
        "Symbol Breakdown",
        "Open Observations",
        "Recent Closed Observations",
        "Raw Ticker Source Audit",
        "payload_writer_enabled",
    ],
}


def main() -> int:
    failures = []
    pass_count = 0
    for path in REQUIRED_FILES:
        if path.exists():
            pass_count += 1
        else:
            failures.append(f"missing:{path}")
    for path, needles in REQUIRED_TEXT.items():
        text = path.read_text(encoding="utf-8") if path.exists() else ""
        for needle in needles:
            if str(needle) in text:
                pass_count += 1
            else:
                failures.append(f"missing_text:{path}:{needle}")
    print(f"r57_12_r1_read_only_dashboard_oldstyle_audit_status={'PASS' if not failures else 'FAIL'}")
    print(f"overall_status={'PASS' if not failures else 'FAIL'}")
    print("version=0.45.7.57-r57.12-r1-dashboard-oldstyle-r2-audit")
    print(f"finding_count={pass_count + len(failures)}")
    print(f"pass_count={pass_count}")
    print(f"fail_count={len(failures)}")
    print(f"failures={failures}")
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
