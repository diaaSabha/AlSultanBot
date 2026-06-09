from __future__ import annotations

import ast
import json
from pathlib import Path

VERSION = "0.45.7.57-r57.14-audit"
MODULE = Path("data/dynamic_regime_symbol_matched_hedge_repair_r57_14.py")
TEST = Path("tests/test_dynamic_regime_symbol_matched_hedge_repair_r57_14.py")
DASH = Path("dashboard/r57_12_r1_read_only_dashboard.py")
DOC = Path("docs/R57_14_DYNAMIC_REGIME_SYMBOL_MATCHED_HEDGE_REPAIR.md")

FORBIDDEN = [
    "api_key", "secret_key", "private_endpoint", "signed_request", "order_endpoint",
    "create_order", "submit_order", "live_trading=True", "requests.post", "withdraw",
]
REQUIRED_SNIPPETS = [
    "def classify_regime", "M_btc", "funding_divergence", "breadth_percent",
    "REGIME_MULTIPLIERS", "SYMBOL_BUDGET_MODEL", "MAX_SESSION_LOSS_R",
    "MAX_CYCLE_LOSS_R", "CONSECUTIVE_LOSS_COOLDOWN_TRIGGER",
    "symbol_matched_coverage", "activation_allowed", "real_order_request_created",
]


def check_python_ast(path: Path) -> bool:
    ast.parse(path.read_text(encoding="utf-8"))
    return True


def main() -> int:
    findings = []
    def add(name: str, passed: bool, detail: str = "") -> None:
        findings.append({"name": name, "passed": bool(passed), "detail": detail})

    add("MODULE_EXISTS", MODULE.exists(), str(MODULE))
    add("TEST_EXISTS", TEST.exists(), str(TEST))
    add("DASHBOARD_COMPAT_EXISTS", DASH.exists(), str(DASH))
    add("DOC_EXISTS", DOC.exists(), str(DOC))
    if MODULE.exists():
        text = MODULE.read_text(encoding="utf-8")
        add("MODULE_AST_VALID", check_python_ast(MODULE))
        for snippet in REQUIRED_SNIPPETS:
            add(f"REQUIRED_SNIPPET::{snippet}", snippet in text)
        lowered = text.lower()
        for token in FORBIDDEN:
            add(f"FORBIDDEN_ABSENT::{token}", token.lower() not in lowered)
        add("NO_NETWORK_FETCH_IN_R57_14", "requests.get" not in lowered and "urllib" not in lowered)
        add("NO_RUNTIME_ACTIVATION", '"activation_allowed": False' in text and '"runtime_change_allowed": False' in text)
        add("NO_REAL_ORDER_FLAGS", '"real_order_request_created": False' in text and '"real_order_submitted": False' in text)
    if DASH.exists():
        dtext = DASH.read_text(encoding="utf-8")
        add("DASHBOARD_BUILD_SNAPSHOT_COMPAT", "def build_snapshot" in dtext)
        add("DASHBOARD_RENDER_HTML_COMPAT", "def render_html" in dtext)
        add("DASHBOARD_WRITE_ONCE_COMPAT", "def write_once" in dtext)

    failed = [f for f in findings if not f["passed"]]
    result = {
        "r57_14_dynamic_regime_symbol_matched_hedge_repair_audit_status": "PASS" if not failed else "FAIL",
        "overall_status": "PASS" if not failed else "FAIL",
        "version": VERSION,
        "finding_count": len(findings),
        "pass_count": len(findings) - len(failed),
        "fail_count": len(failed),
        "failures": failed,
    }
    for k, v in result.items():
        if k != "failures":
            print(f"{k}={v}")
    print("failures=" + json.dumps(result["failures"], ensure_ascii=False))
    return 0 if not failed else 1

if __name__ == "__main__":
    raise SystemExit(main())
