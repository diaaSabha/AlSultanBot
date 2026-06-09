"""Static audit for Mega Step r47.0 Candidate Shadow Replay Validation."""

from __future__ import annotations

import ast
import json
from pathlib import Path
from typing import Dict, List, Tuple

ROOT = Path(__file__).resolve().parents[1]
REQUIRED_FILES = [
    "data/candidate_shadow_replay_validation.py",
    "tests/test_candidate_shadow_replay_validation.py",
    "docs/CANDIDATE_SHADOW_REPLAY_VALIDATION.md",
]
FORBIDDEN_SNIPPETS = [
    "/api/v3/order",
    "/fapi/v1/order",
    "create_order(",
    "new_order(",
    "place_order(",
    "submit_order(",
    "client.order",
    "client.futures_create_order",
    "signed_request(",
    "hmac.new(",
    "api_secret",
    "BINANCE_SECRET",
    "BINANCE_API_KEY",
    "os.environ.get(\"BINANCE",
    "os.getenv(\"BINANCE",
    "requests.post(",
    "requests.delete(",
]
REQUIRED_LITERALS = {
    "STEP_ID": "r47.0",
    "VERSION": "0.45.7.47-r47.0",
    "PAPER_RUNTIME_ONLY": True,
    "SHADOW_VALIDATION_ONLY": True,
    "DIAGNOSTIC_ONLY": True,
    "CANDIDATE_POLICY_RUNTIME_ACTIVATED": False,
    "CAPITAL_RUNTIME_CHANGE_ALLOWED": False,
    "RISK_PERCENT_INCREASE_APPLIED": False,
    "KELLY_PARAMETER_PUBLISHED": False,
    "HALF_KELLY_RUNTIME_ACTIVATED": False,
    "SHADOW_REPLAY_RUNTIME_ACTIVATED": False,
    "REAL_CREDENTIALS_LOADED": False,
    "API_KEY_REQUIRED": False,
    "PRIVATE_ENDPOINT_USED": False,
    "SIGNED_REQUEST_USED": False,
    "ORDER_ENDPOINT_USED": False,
    "REAL_ORDER_REQUEST_CREATED": False,
    "REAL_ORDER_SUBMITTED": False,
    "LIVE_TRADING_ENABLED": False,
    "RUNTIME_PUBLISH_ALLOWED": False,
    "CONFIG_WRITE_ALLOWED": False,
    "RISK_FINAL_AUTHORITY": True,
}


def _parse_literal_assignments(path: Path) -> Dict[str, object]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    assignments: Dict[str, object] = {}
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name):
                    try:
                        assignments[target.id] = ast.literal_eval(node.value)
                    except Exception:
                        pass
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            try:
                assignments[node.target.id] = ast.literal_eval(node.value)
            except Exception:
                pass
    return assignments


def run_audit() -> Dict[str, object]:
    results: List[Tuple[str, bool, str]] = []

    for rel in REQUIRED_FILES:
        path = ROOT / rel
        results.append((f"required_file:{rel}", path.exists(), str(path)))

    module_path = ROOT / "data/candidate_shadow_replay_validation.py"
    text = module_path.read_text(encoding="utf-8") if module_path.exists() else ""
    for snippet in FORBIDDEN_SNIPPETS:
        results.append((f"forbidden_snippet_absent:{snippet}", snippet not in text, snippet))

    if module_path.exists():
        try:
            ast.parse(text)
            results.append(("module_ast_parse", True, "ok"))
        except SyntaxError as exc:
            results.append(("module_ast_parse", False, str(exc)))
        assignments = _parse_literal_assignments(module_path)
        for name, expected in REQUIRED_LITERALS.items():
            results.append((f"literal:{name}", assignments.get(name) == expected, f"expected={expected!r} actual={assignments.get(name)!r}"))

        required_report_keys = [
            "candidate_shadow_replay_validation_passed",
            "next_dynamic_sizing_runtime_activation_allowed",
            "next_candidate_runtime_activation_allowed",
            "next_capital_runtime_change_allowed",
            "next_risk_percent_increase_allowed",
            "next_half_kelly_runtime_activation_allowed",
            "next_real_order_allowed",
            "next_live_trading_allowed",
        ]
        for key in required_report_keys:
            results.append((f"report_key_present:{key}", key in text, key))

    pass_count = sum(1 for _, ok, _ in results if ok)
    fail_count = len(results) - pass_count
    report = {
        "audit_step": "r47.0",
        "audit_name": "Candidate Shadow Replay Validation Static Audit",
        "overall_status": "PASS" if fail_count == 0 else "FAIL",
        "pass_count": pass_count,
        "fail_count": fail_count,
        "checks": [
            {"name": name, "passed": ok, "detail": detail}
            for name, ok, detail in results
        ],
    }
    return report


def main() -> int:
    report = run_audit()
    print(f"r47_0_audit_status={report['overall_status']}")
    print(f"r47_0_audit_pass_count={report['pass_count']}")
    print(f"r47_0_audit_fail_count={report['fail_count']}")
    if report["fail_count"]:
        for check in report["checks"]:
            if not check["passed"]:
                print(f"AUDIT_FAIL {check['name']} detail={check['detail']}")
    out = ROOT / "memory" / "candidate_shadow_replay_validation_audit"
    out.mkdir(parents=True, exist_ok=True)
    with (out / "r47_0_static_audit_report.json").open("w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, sort_keys=True)
    return 0 if report["fail_count"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
