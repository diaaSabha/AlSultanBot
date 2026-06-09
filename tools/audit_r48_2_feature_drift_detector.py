from __future__ import annotations

import ast
from pathlib import Path

REQUIRED_FILES = [
    "research/feature_drift_detector.py",
    "research/market_brain_contracts.py",
    "data/feature_drift_detector_r48_smoke.py",
    "tests/test_feature_drift_detector.py",
    "tools/audit_r48_2_feature_drift_detector.py",
    "docs/R48_2_FEATURE_DRIFT_DETECTOR.md",
]
REQUIRED_TOKENS = [
    "kl_divergence",
    "population_stability_index",
    "jensen_shannon_divergence",
    "ReferenceDistribution",
    "FeatureDriftDetail",
    "DriftSnapshot",
    "REFERENCE_WINDOW_BARS",
    "CURRENT_WINDOW_BARS",
    "REFERENCE_UPDATE_RULES",
    "can_update_reference",
    "drift_snapshot_from_result",
    "MONITORED_FEATURES",
    "current_regime_by_symbol",
    "symbol_decision_scope",
    "CURRENT_REGIME_ONLY",
]
FORBIDDEN_IMPORT_ROOTS = {"requests", "httpx", "urllib", "websocket", "ccxt", "binance", "xgboost", "sklearn"}
FORBIDDEN_RUNTIME_TOKENS = [
    "create_order",
    "submit_order",
    "send_order",
    "market_order",
    "LIMIT_BUY",
    "LIMIT_SELL",
]


def _pass(label: str) -> str:
    return f"[PASS] {label}"


def _fail(label: str, detail: str) -> str:
    return f"[FAIL] {label} :: {detail}"


def main() -> int:
    root = Path(".")
    messages: list[str] = []
    failures: list[str] = []
    for rel in REQUIRED_FILES:
        if (root / rel).exists():
            messages.append(_pass(f"REQUIRED_FILE::{rel}"))
        else:
            msg = _fail("REQUIRED_FILE", rel)
            failures.append(msg)
            messages.append(msg)
    module_path = root / "research" / "feature_drift_detector.py"
    text = module_path.read_text(encoding="utf-8") if module_path.exists() else ""
    for token in REQUIRED_TOKENS:
        if token in text or token in (root / "research" / "market_brain_contracts.py").read_text(encoding="utf-8"):
            messages.append(_pass(f"REQUIRED_TOKEN::{token}"))
        else:
            msg = _fail("REQUIRED_TOKEN", token)
            failures.append(msg)
            messages.append(msg)
    if "assert " not in text:
        messages.append(_pass("NO_ASSERT_IN_R48_2_PRODUCTION"))
    else:
        msg = _fail("NO_ASSERT_IN_R48_2_PRODUCTION", "assert found")
        failures.append(msg)
        messages.append(msg)
    for rel in REQUIRED_FILES:
        if not rel.endswith(".py") or not (root / rel).exists():
            continue
        py_text = (root / rel).read_text(encoding="utf-8")
        try:
            tree = ast.parse(py_text)
            messages.append(_pass(f"AST_PARSE::{rel}"))
        except SyntaxError as exc:
            msg = _fail("AST_PARSE", f"{rel}: {exc}")
            failures.append(msg)
            messages.append(msg)
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    root_name = alias.name.split(".")[0]
                    if root_name in FORBIDDEN_IMPORT_ROOTS:
                        msg = _fail("FORBIDDEN_IMPORT", f"{rel}:{alias.name}")
                        failures.append(msg)
                        messages.append(msg)
            elif isinstance(node, ast.ImportFrom) and node.module:
                root_name = node.module.split(".")[0]
                if root_name in FORBIDDEN_IMPORT_ROOTS:
                    msg = _fail("FORBIDDEN_IMPORT", f"{rel}:{node.module}")
                    failures.append(msg)
                    messages.append(msg)
    for token in FORBIDDEN_RUNTIME_TOKENS:
        if token in text:
            msg = _fail("FORBIDDEN_RUNTIME_TOKEN", token)
            failures.append(msg)
            messages.append(msg)
        else:
            messages.append(_pass(f"NO_RUNTIME_TOKEN::{token}"))
    print("R48_2_FEATURE_DRIFT_DETECTOR_AUDIT")
    print(f"r48_2_audit_status={'PASS' if not failures else 'FAIL'}")
    print(f"r48_2_audit_pass_count={len(messages)-len(failures)}")
    print(f"r48_2_audit_fail_count={len(failures)}")
    print(f"r48_2_audit_failures={failures}")
    for message in messages:
        print(message)
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
