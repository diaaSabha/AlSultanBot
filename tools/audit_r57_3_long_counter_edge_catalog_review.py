"""Static audit for r57.3 LONG Counter-Edge Catalog Review."""
from __future__ import annotations

import ast
from pathlib import Path

VERSION = "0.45.7.57-r57.3-audit"
REQUIRED_FILES = [
    Path("data/autoedge_long_counter_edge_catalog_review_r57_3.py"),
    Path("tests/test_autoedge_long_counter_edge_catalog_review_r57_3.py"),
    Path("docs/R57_3_LONG_COUNTER_EDGE_CATALOG_REVIEW.md"),
]
FORBIDDEN_TEXT = [
    "send_order",
    "create_order",
    "order_endpoint",
    "signed_request=True",
    "api_key = input",
    "live_trading=True",
    "requests.post",
    "requests.delete",
]
REQUIRED_TEXT = [
    "SOURCE_REPORT_NAME",
    "r57_2_long_counter_edge_data_enrichment_report.json",
    "r57_2_long_enriched_candidates_train.csv",
    "r57_2_long_enriched_candidates_holdout.csv",
    "LONG_COUNTER_EDGE_CATALOG_REVIEW",
    "R57_4_LONG_SHORT_PORTFOLIO_HEDGE_REPLAY_NO_ACTIVATION",
    "paper_order_request_created",
    "real_order_request_created",
    "live_trading",
    "network_used",
    "FORBIDDEN_SEARCH_TOKENS",
]


def main() -> int:
    findings = []
    for file_path in REQUIRED_FILES:
        findings.append((f"FILE_EXISTS:{file_path}", file_path.exists()))
    module_path = REQUIRED_FILES[0]
    text = module_path.read_text(encoding="utf-8") if module_path.exists() else ""
    try:
        ast.parse(text)
        findings.append(("PYTHON_AST_PARSE", True))
    except SyntaxError:
        findings.append(("PYTHON_AST_PARSE", False))
    for token in REQUIRED_TEXT:
        findings.append((f"REQUIRED_TEXT:{token}", token in text))
    lowered = text.lower()
    for token in FORBIDDEN_TEXT:
        findings.append((f"FORBIDDEN_TEXT_ABSENT:{token}", token.lower() not in lowered))
    findings.append(("NO_NETWORK_IMPORTS", "import requests" not in lowered and "from requests" not in lowered))
    findings.append(("NO_SUBPROCESS_RUNTIME", "subprocess" not in lowered))
    findings.append(("NO_SOCKET_USAGE", "socket" not in lowered))

    pass_count = sum(1 for _, ok in findings if ok)
    failures = [name for name, ok in findings if not ok]
    status = "PASS" if not failures else "FAIL"
    print(f"r57_3_audit_status={status}")
    print(f"overall_status={status}")
    print(f"version={VERSION}")
    print(f"finding_count={len(findings)}")
    print(f"pass_count={pass_count}")
    print(f"fail_count={len(failures)}")
    print(f"failures={failures}")
    return 0 if status == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
