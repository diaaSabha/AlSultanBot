from __future__ import annotations

import json
from pathlib import Path

VERSION = "0.45.7.57-r57.1-audit"
REQUIRED_FILES = [
    Path("data/autoedge_long_counter_edge_feature_expansion_r57_1.py"),
    Path("tools/audit_r57_1_long_counter_edge_feature_expansion.py"),
    Path("tests/test_autoedge_long_counter_edge_feature_expansion_r57_1.py"),
    Path("docs/R57_1_LONG_COUNTER_EDGE_FEATURE_EXPANSION.md"),
    Path("README_R57_1.txt"),
]


def main() -> int:
    root = Path.cwd()
    findings = []
    for rel in REQUIRED_FILES:
        findings.append((f"FILE_EXISTS::{rel.as_posix()}", (root / rel).exists()))

    module_path = root / "data/autoedge_long_counter_edge_feature_expansion_r57_1.py"
    text = module_path.read_text(encoding="utf-8") if module_path.exists() else ""
    checks = {
        "VERSION_PRESENT": "0.45.7.57-r57.1" in text,
        "SOURCE_R57_0_R1_REQUIRED": "SOURCE_R57_0_R1_REPORT" in text and "source_ready_for_feature_expansion" in text,
        "FEATURE_EXPANSION_FUNCTION_PRESENT": "def expand_long_counter_features" in text,
        "BULL_SPIKE_FEATURE_PRESENT": "r57_1_bull_spike_velocity" in text,
        "SHORT_SQUEEZE_FEATURE_PRESENT": "r57_1_short_squeeze_rebound_pressure" in text,
        "FUNDING_COMPRESSION_FEATURE_PRESENT": "r57_1_funding_compression_reversal" in text,
        "LONG_NET_R_LABEL_ONLY_PRESENT": "long_net_r" in text and "long_net_r_used_as_label_only" in text,
        "BEST_NET_R_BLOCKED": "best_net_r" in text and "FORBIDDEN_FEATURE_TOKENS" in text,
        "SHORT_NET_R_BLOCKED": "short_net_r" in text and "FORBIDDEN_FEATURE_TOKENS" in text,
        "HOLDOUT_AFTER_TRAIN_ONLY_PRESENT": "holdout_touched_after_train_selection_only" in text,
        "NO_NETWORK_DEFAULT": "network_used = False" in text,
        "NO_ORDER_FIELDS_PRESENT": "paper_order_request_created = False" in text and "real_order_request_created = False" in text,
        "NO_LIVE_TRADING_PRESENT": "live_trading = False" in text,
        "NO_RUNTIME_ACTIVATION_PRESENT": "runtime_activation_created = False" in text,
    }
    for name, passed in checks.items():
        findings.append((name, bool(passed)))

    failures = [name for name, passed in findings if not passed]
    report = {
        "r57_1_audit_status": "PASS" if not failures else "FAIL",
        "overall_status": "PASS" if not failures else "FAIL",
        "version": VERSION,
        "finding_count": len(findings),
        "pass_count": len(findings) - len(failures),
        "fail_count": len(failures),
        "failures": failures,
    }
    for key, value in report.items():
        print(f"{key}={value}")
    audit_path = root / "memory" / "auto_edge_discovery_engine_r56" / "r57_1_audit_report.json"
    audit_path.parent.mkdir(parents=True, exist_ok=True)
    audit_path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
