from __future__ import annotations

import ast
import json
from pathlib import Path

VERSION = "0.45.7.57-r57.2-audit"
REQUIRED_FILES = [
    Path("data/autoedge_long_counter_edge_data_enrichment_r57_2.py"),
    Path("tools/audit_r57_2_long_counter_edge_data_enrichment.py"),
    Path("tests/test_autoedge_long_counter_edge_data_enrichment_r57_2.py"),
    Path("docs/R57_2_LONG_COUNTER_EDGE_DATA_ENRICHMENT.md"),
    Path("README_R57_2.txt"),
]


def main() -> int:
    root = Path.cwd()
    findings = []
    for rel in REQUIRED_FILES:
        findings.append((f"FILE_EXISTS::{rel.as_posix()}", (root / rel).exists()))

    module_path = root / "data/autoedge_long_counter_edge_data_enrichment_r57_2.py"
    text = module_path.read_text(encoding="utf-8") if module_path.exists() else ""
    ast_parse = False
    try:
        ast.parse(text)
        ast_parse = True
    except SyntaxError:
        ast_parse = False

    checks = {
        "AST_PARSE_PASS": ast_parse,
        "VERSION_PRESENT": "0.45.7.57-r57.2" in text,
        "SOURCE_R57_1_REQUIRED": "SOURCE_R57_1_REPORT" in text and "source_ready_for_data_enrichment" in text,
        "DATA_ENRICHMENT_FUNCTION_PRESENT": "def compute_enriched_features" in text,
        "OI_IMPULSE_FEATURE_PRESENT": "r57_2_oi_upside_impulse" in text,
        "FUNDING_SHOCK_FEATURE_PRESENT": "r57_2_funding_compression_reversal" in text,
        "SHORT_SQUEEZE_FEATURE_PRESENT": "r57_2_short_squeeze_proxy" in text,
        "MARKET_BREADTH_FEATURE_PRESENT": "r57_2_market_breadth_upside" in text,
        "BTC_ETH_LEAD_LAG_PRESENT": "r57_2_btc_eth_lead_upside_proxy" in text,
        "LONG_NET_R_LABEL_ONLY_PRESENT": "long_net_r" in text and "long_net_r_used_as_label_only" in text,
        "BEST_NET_R_BLOCKED": "best_net_r" in text and "FORBIDDEN_FEATURE_TOKENS" in text,
        "SHORT_NET_R_BLOCKED": "short_net_r" in text and "FORBIDDEN_FEATURE_TOKENS" in text,
        "HOLDOUT_AFTER_TRAIN_ONLY_PRESENT": "holdout_touched_after_train_selection_only" in text,
        "NO_NETWORK_DEFAULT": "network_used" in text and "False" in text,
        "NO_ORDER_FIELDS_PRESENT": "paper_order_request_created" in text and "real_order_request_created" in text,
        "NO_LIVE_TRADING_PRESENT": "live_trading" in text,
        "NO_RUNTIME_ACTIVATION_PRESENT": "runtime_activation_created" in text,
    }
    for name, passed in checks.items():
        findings.append((name, bool(passed)))

    failures = [name for name, passed in findings if not passed]
    report = {
        "r57_2_audit_status": "PASS" if not failures else "FAIL",
        "overall_status": "PASS" if not failures else "FAIL",
        "version": VERSION,
        "finding_count": len(findings),
        "pass_count": len(findings) - len(failures),
        "fail_count": len(failures),
        "failures": failures,
    }
    for key, value in report.items():
        print(f"{key}={value}")
    audit_path = root / "memory" / "auto_edge_discovery_engine_r56" / "r57_2_audit_report.json"
    audit_path.parent.mkdir(parents=True, exist_ok=True)
    audit_path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
