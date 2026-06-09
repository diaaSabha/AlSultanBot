"""Static audit for r48.0 Market Brain Kernel Skeleton + Source-of-Truth."""
from __future__ import annotations

import ast
import json
from dataclasses import dataclass
from pathlib import Path
from typing import List


@dataclass(frozen=True)
class Finding:
    status: str
    code: str
    detail: str


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="ignore") if path.exists() else ""


def _has_import(path: Path, forbidden_name: str) -> bool:
    try:
        tree = ast.parse(_read(path))
    except SyntaxError:
        return False
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.split(".")[0] == forbidden_name:
                    return True
        if isinstance(node, ast.ImportFrom):
            if (node.module or "").split(".")[0] == forbidden_name:
                return True
    return False


def run_audit() -> dict[str, object]:
    findings: List[Finding] = []
    required = [
        "research/market_brain_constants.py",
        "research/market_brain_contracts.py",
        "research/market_brain_kernel.py",
        "data/market_brain_kernel_r48_smoke.py",
        "tests/test_market_brain_kernel_static.py",
        "config/market_brain_source_of_truth.json",
        "docs/R48_0_MARKET_BRAIN_KERNEL_SOURCE_OF_TRUTH.md",
    ]
    for rel in required:
        findings.append(Finding("PASS" if Path(rel).exists() else "FAIL", "REQUIRED_FILE", rel))

    py_files = [Path(rel) for rel in required if rel.endswith(".py") and Path(rel).exists()]
    for path in py_files:
        try:
            ast.parse(_read(path))
            findings.append(Finding("PASS", "AST_PARSE", str(path)))
        except SyntaxError as exc:
            findings.append(Finding("FAIL", "AST_PARSE", f"{path}: {exc}"))

    forbidden_imports = ["xgboost", "sklearn", "hmmlearn", "requests", "httpx", "websocket", "ccxt"]
    for forbidden in forbidden_imports:
        offenders = [str(path) for path in py_files if _has_import(path, forbidden)]
        findings.append(Finding("PASS" if not offenders else "FAIL", "NO_FORBIDDEN_FOUNDATION_IMPORT::" + forbidden, ",".join(offenders)))

    text_kernel = _read(Path("research/market_brain_kernel.py"))
    text_contracts = _read(Path("research/market_brain_contracts.py"))
    findings.append(Finding("PASS" if "MarketBrainKernel" in text_kernel else "FAIL", "MARKET_BRAIN_KERNEL_CLASS", "MarketBrainKernel"))
    for token in ["BrainInput", "BrainOutput", "RegimeSnapshot", "DriftSnapshot", "EntryIntelligenceSnapshot", "ShadowLearningSnapshot"]:
        findings.append(Finding("PASS" if token in text_contracts else "FAIL", "CONTRACT_PRESENT::" + token, token))

    manifest_path = Path("config/market_brain_source_of_truth.json")
    try:
        manifest = json.loads(_read(manifest_path))
        findings.append(Finding("PASS" if manifest.get("foundation_only") is True else "FAIL", "MANIFEST_FOUNDATION_ONLY", str(manifest.get("foundation_only"))))
        findings.append(Finding("PASS" if manifest.get("allowed_timeframes") == ["15m", "1h", "4h"] else "FAIL", "MANIFEST_TIMEFRAMES", str(manifest.get("allowed_timeframes"))))
        findings.append(Finding("PASS" if manifest.get("not_allowed_now", {}).get("xgboost") is True else "FAIL", "MANIFEST_XGBOOST_NOT_ALLOWED_NOW", str(manifest.get("not_allowed_now", {}).get("xgboost"))))
        findings.append(Finding("PASS" if manifest.get("not_allowed_now", {}).get("sizing") is True else "FAIL", "MANIFEST_SIZING_NOT_ALLOWED_NOW", str(manifest.get("not_allowed_now", {}).get("sizing"))))
    except json.JSONDecodeError as exc:
        findings.append(Finding("FAIL", "MANIFEST_JSON_PARSE", str(exc)))

    assert_offenders = []
    for path in py_files:
        if str(path).startswith("tests"):
            continue
        try:
            tree = ast.parse(_read(path))
        except SyntaxError:
            continue
        if any(isinstance(node, ast.Assert) for node in ast.walk(tree)):
            assert_offenders.append(str(path))
    findings.append(Finding("PASS" if not assert_offenders else "FAIL", "NO_ASSERT_IN_R48_PRODUCTION", ",".join(assert_offenders)))

    dangerous_tokens = ["create_order", "cancel_order", "order_endpoint", "signed_request", "api_key_loaded", "live_trading_enabled=True"]
    combined = "\n".join(_read(path) for path in py_files)
    for token in dangerous_tokens:
        findings.append(Finding("PASS" if token not in combined else "FAIL", "NO_DANGEROUS_TOKEN::" + token, token))

    fail_count = sum(1 for item in findings if item.status == "FAIL")
    pass_count = sum(1 for item in findings if item.status == "PASS")
    return {
        "r48_0_audit_status": "PASS" if fail_count == 0 else "FAIL",
        "r48_0_audit_pass_count": pass_count,
        "r48_0_audit_fail_count": fail_count,
        "r48_0_audit_failures": [item.__dict__ for item in findings if item.status == "FAIL"],
        "findings": [item.__dict__ for item in findings],
    }


def main() -> None:
    report = run_audit()
    for key in ("r48_0_audit_status", "r48_0_audit_pass_count", "r48_0_audit_fail_count"):
        print(f"{key}={report[key]}")
    print(f"r48_0_audit_failures={report['r48_0_audit_failures']}")


if __name__ == "__main__":
    main()
