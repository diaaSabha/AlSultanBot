"""Audit for r58.1-r2b Dashboard Compatibility Hotfix."""
from __future__ import annotations

import ast
import json
from pathlib import Path
from typing import Dict, List

TARGETS = [
    Path("data/dashboard_compatibility_mirror_r58_1_r2b.py"),
    Path("dashboard/r58_1_r2_public_paper_dashboard.py"),
]

REQUIRED_SNIPPETS = [
    "no_runner_logic_change",
    "no_strategy_logic_change",
    "network_used_by_hotfix",
    "private_endpoint_used",
    "order_endpoint_used",
    "real_order_submitted",
    "r58_1_r2b_passed",
    "r58_1_dashboard_latest",
    "r58_1_realtime_24h_public_paper_runner_ttl5",
]

FORBIDDEN_SNIPPETS = [
    "urlopen(",
    "requests.",
    "create_order",
    "BINANCE_API_KEY",
    "BINANCE_SECRET",
]


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def finding(name: str, passed: bool, detail: str = "") -> Dict[str, object]:
    return {"name": name, "passed": bool(passed), "detail": detail}


def main() -> int:
    findings: List[Dict[str, object]] = []

    for target in TARGETS:
        findings.append(finding(f"file_exists:{target}", target.exists(), str(target)))
        if target.exists():
            text = read(target)
            try:
                ast.parse(text)
                syntax_ok = True
            except SyntaxError as exc:
                syntax_ok = False
                findings.append(finding(f"syntax_detail:{target}", False, str(exc)))
            findings.append(finding(f"python_syntax_ok:{target}", syntax_ok, str(target)))

    mirror_text = read(TARGETS[0]) if TARGETS[0].exists() else ""
    all_text = "\n".join(read(t) for t in TARGETS if t.exists())

    for snippet in REQUIRED_SNIPPETS:
        findings.append(finding(f"required_snippet_present:{snippet}", snippet in all_text, snippet))

    for snippet in FORBIDDEN_SNIPPETS:
        findings.append(finding(f"forbidden_snippet_absent:{snippet}", snippet not in all_text, snippet))

    findings.extend([
        finding("dashboard_hotfix_is_file_only", "shutil.copy2" in mirror_text and "write_csv_rows" in mirror_text),
        finding("legacy_backup_supported", "backup_directory" in mirror_text and "_dashboard_compat_backups" in mirror_text),
        finding("source_missing_held", "MISSING_R58_1_R2_SOURCE_OUTPUTS" in mirror_text),
        finding("latest_dir_written", "dashboard_compatibility_status.json" in mirror_text),
        finding("html_snapshot_supported", "dashboard_snapshot.html" in mirror_text),
        finding("no_network_flag_false", '"network_used_by_hotfix": False' in mirror_text),
        finding("no_live_trading_flag_false", '"live_trading": False' in mirror_text),
        finding("no_order_flags_false", '"real_order_submitted": False' in mirror_text and '"order_endpoint_used": False' in mirror_text),
    ])

    pass_count = sum(1 for f in findings if f["passed"])
    fail_count = len(findings) - pass_count
    status = "PASS" if fail_count == 0 else "FAIL"
    report = {
        "audit_status": status,
        "version": "0.45.7.58-r58.1-r2b-audit",
        "finding_count": len(findings),
        "pass_count": pass_count,
        "fail_count": fail_count,
        "failures": [f for f in findings if not f["passed"]],
    }
    print(f"r58_1_r2b_dashboard_compatibility_hotfix_audit_status={status}")
    print(f"finding_count={report['finding_count']}")
    print(f"pass_count={pass_count}")
    print(f"fail_count={fail_count}")
    print("failures=" + json.dumps(report["failures"], ensure_ascii=False))
    return 0 if status == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
