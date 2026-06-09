from __future__ import annotations
import ast
from pathlib import Path

VERSION = "0.45.7.57-r57.15-r1-audit"
TARGET = Path("data/dynamic_regime_hedge_replay_review_v2_r57_15.py")
TEST = Path("tests/test_dynamic_regime_hedge_replay_review_v2_r57_15.py")
DASH = Path("dashboard/r57_12_r1_read_only_dashboard.py")

REQUIRED_STRINGS = [
    "EXTREME_BULL",
    "STRONG_BULL",
    "WEAK_BULL",
    "m_btc_session_pct",
    "session_momentum_score",
    "m_btc_short_pct",
    "breadth_score",
    "funding_available",
    "activation_allowed",
    "real_order_request_created",
    "live_trading",
    "No network",
]


def main() -> int:
    findings = []
    if not TARGET.exists():
        findings.append(("TARGET_MODULE_EXISTS", False, str(TARGET)))
        text = ""
    else:
        text = TARGET.read_text(encoding="utf-8")
        findings.append(("TARGET_MODULE_EXISTS", True, str(TARGET)))
        try:
            ast.parse(text)
            findings.append(("TARGET_MODULE_AST_PARSE", True, ""))
        except SyntaxError as exc:
            findings.append(("TARGET_MODULE_AST_PARSE", False, str(exc)))
    findings.append(("TARGET_TEST_EXISTS", TEST.exists(), str(TEST)))
    for token in REQUIRED_STRINGS:
        findings.append((f"REQUIRED_TOKEN_PRESENT:{token}", token in text, ""))
    forbidden_tokens = ["signed_request_used = True", "real_order_submitted = True", "live_trading = True", "requests.get", "urllib.request"]
    for token in forbidden_tokens:
        findings.append((f"FORBIDDEN_TOKEN_ABSENT:{token}", token not in text, ""))
    # Dashboard compatibility should not be allowed to break future full suite.
    dash_text = DASH.read_text(encoding="utf-8") if DASH.exists() else ""
    for token in ["build_snapshot", "STATUS_FILE", "write_once", "render_html"]:
        findings.append((f"DASHBOARD_COMPAT_TOKEN_PRESENT:{token}", token in dash_text or not DASH.exists(), ""))
    passed = [f for f in findings if f[1]]
    failed = [f for f in findings if not f[1]]
    print("r57_15_dynamic_regime_hedge_replay_review_v2_audit_status=" + ("PASS" if not failed else "FAIL"))
    print("overall_status=" + ("PASS" if not failed else "FAIL"))
    print(f"version={VERSION}")
    print(f"finding_count={len(findings)}")
    print(f"pass_count={len(passed)}")
    print(f"fail_count={len(failed)}")
    print("failures=" + repr([x[0] for x in failed]))
    return 0 if not failed else 1

if __name__ == "__main__":
    raise SystemExit(main())
