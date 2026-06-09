"""Static audit for r57.0 AutoEdge LONG Counter-Edge Discovery."""
from __future__ import annotations

from pathlib import Path

VERSION = "0.45.7.57-r57.0-audit"
FILES = [
    Path("data/autoedge_long_counter_edge_discovery_r57_0.py"),
    Path("tests/test_autoedge_long_counter_edge_discovery_r57_0.py"),
    Path("docs/R57_0_AUTOEDGE_LONG_COUNTER_EDGE_DISCOVERY.md"),
]
REQUIRED_SNIPPETS = [
    "direction_scope\": \"LONG_ONLY\"",
    "best_net_r_used_for_direction_selection\": False",
    "holdout_touched_for_selection\": False",
    "paper_order_request_created\": False",
    "real_order_request_created\": False",
    "live_trading\": False",
    "short_edge_runtime_modified\": False",
    "existing_short_edges_modified\": False",
    "SOURCE_R56_16_REPORT",
    "LONG_FUNDING_EXTREME_SHORT",
    "LONG_OVERSOLD_RSI_REVERSAL",
    "LONG_LIQUIDATION_CASCADE_LONG",
    "LONG_BULL_SPIKE_CONFIRMATION",
]
BANNED_SNIPPETS = [
    "requests.",
    "urllib.request",
    "http.client",
    "create_order",
    "submit_order",
    "signedRequest",
    "apiSecret",
    "api_secret",
    "BINANCE_PRIVATE",
]


def main() -> int:
    findings = []
    for path in FILES:
        findings.append((f"FILE_EXISTS:{path}", path.exists()))

    module_path = FILES[0]
    text = module_path.read_text(encoding="utf-8") if module_path.exists() else ""
    for snippet in REQUIRED_SNIPPETS:
        findings.append((f"REQUIRED_SNIPPET:{snippet}", snippet in text))
    for snippet in BANNED_SNIPPETS:
        findings.append((f"BANNED_SNIPPET_ABSENT:{snippet}", snippet not in text))

    findings.append(("NO_NETWORK_IMPORTS", "requests" not in text and "urllib.request" not in text and "http.client" not in text))
    findings.append(("NO_RUNTIME_START_OR_STOP", "Stop-Process" not in text and "subprocess" not in text and "os.system" not in text))
    findings.append(("NO_BEST_NET_R_DIRECTION_USE", "BEST_NET_R_DIRECTION_LEAKAGE_REJECTED" in text and '"best_net_r_used_for_direction_selection"' in text))

    failures = [name for name, passed in findings if not passed]
    status = "PASS" if not failures else "FAIL"
    print(f"r57_0_audit_status={status}")
    print(f"overall_status={status}")
    print(f"version={VERSION}")
    print(f"finding_count={len(findings)}")
    print(f"pass_count={len(findings) - len(failures)}")
    print(f"fail_count={len(failures)}")
    print(f"failures={failures}")
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
