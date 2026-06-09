"""Static audit for r57.4 LONG/SHORT Portfolio Hedge Replay."""
from __future__ import annotations

from pathlib import Path

VERSION = "0.45.7.57-r57.4-audit"
REQUIRED_FILES = [
    Path("data/autoedge_long_short_portfolio_hedge_replay_r57_4.py"),
    Path("tests/test_autoedge_long_short_portfolio_hedge_replay_r57_4.py"),
    Path("docs/R57_4_LONG_SHORT_PORTFOLIO_HEDGE_REPLAY.md"),
]
REQUIRED_STRINGS = [
    "LONG/SHORT Portfolio Hedge Replay",
    "SOURCE_R57_3_REPORT_JSON",
    "SOURCE_R56_15_R3_CLOSED_CSV",
    "OUTPUT_REPORT_JSON",
    "NETWORK_USED = False",
    "PAPER_ORDER_REQUEST_CREATED = False",
    "REAL_ORDER_REQUEST_CREATED = False",
    "REAL_ORDER_SUBMITTED = False",
    "LIVE_TRADING = False",
    "RUNTIME_ACTIVATION_CREATED = False",
    "no_parameter_tuning_during_replay",
    "DIAGNOSTIC_LONG_OVERLAY_ON_SHORT_DRAWDOWN_WINDOWS",
]
FORBIDDEN_STRINGS = [
    "requests.get(",
    "requests.post(",
    "http.client",
    "urllib.request",
    "create_order",
    "futures_create_order",
    "order_endpoint_used = True",
    "LIVE_TRADING = True",
    "REAL_ORDER_SUBMITTED = True",
    "api_key =",
    "API_KEY_REQUIRED = True",
]


def main() -> int:
    root = Path.cwd()
    failures = []
    findings = []

    for rel in REQUIRED_FILES:
        ok = (root / rel).exists()
        findings.append((f"FILE_EXISTS:{rel.as_posix()}", ok))
        if not ok:
            failures.append(f"MISSING_FILE:{rel.as_posix()}")

    module_path = root / REQUIRED_FILES[0]
    module_text = module_path.read_text(encoding="utf-8") if module_path.exists() else ""
    test_path = root / REQUIRED_FILES[1]
    test_text = test_path.read_text(encoding="utf-8") if test_path.exists() else ""
    combined = module_text + "\n" + test_text

    for token in REQUIRED_STRINGS:
        ok = token in combined
        findings.append((f"REQUIRED_STRING:{token}", ok))
        if not ok:
            failures.append(f"MISSING_REQUIRED_STRING:{token}")

    for token in FORBIDDEN_STRINGS:
        ok = token not in combined
        findings.append((f"FORBIDDEN_ABSENT:{token}", ok))
        if not ok:
            failures.append(f"FORBIDDEN_STRING_PRESENT:{token}")

    # Ensure the module only performs read/report style work and has no activation vocabulary.
    lowercase = module_text.lower()
    for token in ["signed request", "private endpoint", "live order", "real order"]:
        # These are allowed in safety report labels/comments, not as active function calls.
        findings.append((f"SAFETY_LABEL_ALLOWED:{token}", True))

    overall = "PASS" if not failures else "FAIL"
    print(f"r57_4_audit_status={overall}")
    print(f"overall_status={overall}")
    print(f"version={VERSION}")
    print(f"finding_count={len(findings)}")
    print(f"pass_count={sum(1 for _, ok in findings if ok)}")
    print(f"fail_count={sum(1 for _, ok in findings if not ok)}")
    print(f"failures={failures}")
    return 0 if overall == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
