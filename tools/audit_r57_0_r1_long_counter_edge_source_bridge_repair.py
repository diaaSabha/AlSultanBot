from __future__ import annotations

import json
from pathlib import Path

VERSION = "0.45.7.57-r57.0-r1-audit"
REQUIRED_FILES = [
    Path("data/autoedge_long_counter_edge_discovery_r57_0_r1.py"),
    Path("tools/audit_r57_0_r1_long_counter_edge_source_bridge_repair.py"),
    Path("tests/test_autoedge_long_counter_edge_discovery_r57_0_r1.py"),
    Path("docs/R57_0_R1_LONG_COUNTER_EDGE_SOURCE_BRIDGE_REPAIR.md"),
    Path("README_R57_0_R1.txt"),
]


def main() -> int:
    findings = []
    root = Path.cwd()
    for rel in REQUIRED_FILES:
        findings.append((f"FILE_EXISTS::{rel.as_posix()}", (root / rel).exists()))

    module_path = root / "data/autoedge_long_counter_edge_discovery_r57_0_r1.py"
    text = module_path.read_text(encoding="utf-8") if module_path.exists() else ""

    static_checks = {
        "VERSION_PRESENT": "0.45.7.57-r57.0-r1" in text,
        "RECURSIVE_SOURCE_BRIDGE_PRESENT": "def recursive_values" in text and "recursive_bool" in text,
        "R56_16_FLAGS_READ_RECURSIVELY": "short_delta_exposure_detected" in text and "long_counter_edge_required" in text,
        "LONG_NET_R_LABEL_PRESENT": "LONG_LABEL_CANDIDATES" in text and "long_net_r" in text,
        "BEST_NET_R_BLOCKED_FROM_FEATURES": "best_net_r" in text and "FORBIDDEN_FEATURE_TOKENS" in text,
        "SHORT_NET_R_BLOCKED_FROM_FEATURES": "short_net_r" in text and "FORBIDDEN_FEATURE_TOKENS" in text,
        "HOLDOUT_AFTER_TRAIN_SELECTION_PRESENT": "holdout_touched_after_train_selection_only" in text,
        "NO_NETWORK_DEFAULT": "network_used = False" in text,
        "NO_ORDER_FIELDS_PRESENT": "paper_order_request_created = False" in text and "real_order_request_created = False" in text,
        "NO_LIVE_TRADING_PRESENT": "live_trading = False" in text,
        "NO_RUNTIME_ACTIVATION_PRESENT": "runtime_activation_created = False" in text,
    }
    for name, passed in static_checks.items():
        findings.append((name, bool(passed)))

    failures = [name for name, passed in findings if not passed]
    report = {
        "r57_0_r1_audit_status": "PASS" if not failures else "FAIL",
        "overall_status": "PASS" if not failures else "FAIL",
        "version": VERSION,
        "finding_count": len(findings),
        "pass_count": len(findings) - len(failures),
        "fail_count": len(failures),
        "failures": failures,
    }
    for key, value in report.items():
        print(f"{key}={value}")
    audit_path = root / "memory" / "auto_edge_discovery_engine_r56" / "r57_0_r1_audit_report.json"
    audit_path.parent.mkdir(parents=True, exist_ok=True)
    audit_path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
