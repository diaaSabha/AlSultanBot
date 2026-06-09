"""Audit the clean full rebuild project structure."""
from __future__ import annotations

import ast
import json
from dataclasses import dataclass
from pathlib import Path

EXCLUDED_AUDIT_PARTS = {
    ".venv",
    "venv",
    "__pycache__",
    ".pytest_cache",
    "site-packages",
    "dist-info",
    "build",
    "dist",
}

def _is_project_file(path):
    parts = {str(part).lower() for part in path.parts}
    return not bool(parts.intersection(EXCLUDED_AUDIT_PARTS))

from typing import List


@dataclass(frozen=True)
class Finding:
    status: str
    code: str
    detail: str


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="ignore") if path.exists() else ""


def run_audit() -> dict[str, object]:
    findings: List[Finding] = []

    required_files = [
        "app.py",
        "config/settings.json",
        "config/module_registry.json",
        "core/canonical_contracts.py",
        "core/governance.py",
        "data/csv_loader.py",
        "data/condition_labeler.py",
        "strategy/condition_gates.py",
        "exit/models.py",
        "risk/research_risk.py",
        "orchestrator/research_pipeline.py",
        "execution/noop_execution.py",
        "scanner/noop_scanner.py",
        "monitoring/diagnostics.py",
        "docs/ARCHITECTURE.md",
        "docs/CANONICAL_CONTRACTS.md",
        "docs/GOVERNANCE.md",
        "docs/MIGRATION_FROM_LEGACY.md",
    ]
    for rel in required_files:
        path = Path(rel)
        findings.append(Finding("PASS" if path.exists() else "FAIL", "REQUIRED_FILE", rel))

    settings = json.loads(Path("config/settings.json").read_text(encoding="utf-8", errors="ignore"))
    version_ok = settings["project"]["version"] == "0.45.4.2"
    findings.append(Finding("PASS" if version_ok else "FAIL", "VERSION_SYNC", settings["project"].get("version", "")))

    expected_conditions = {"CONFIRMED_RANGE", "TREND_CONTINUATION", "BREAKOUT_BUILDUP", "CHAOS_OR_UNCLEAR"}
    actual_conditions = set(settings["canonical"]["conditions"])
    findings.append(Finding("PASS" if actual_conditions == expected_conditions else "FAIL", "CANONICAL_CONDITIONS", str(sorted(actual_conditions))))

    fee_ok = float(settings["canonical"]["fee_round_trip_bps"]) == 20.0
    findings.append(Finding("PASS" if fee_ok else "FAIL", "CANONICAL_FEE_20_BPS", str(settings["canonical"].get("fee_round_trip_bps"))))

    for key, value in settings["governance"].items():
        if key in {"design_only", "research_diagnostic_only", "risk_engine_final_authority"}:
            findings.append(Finding("PASS" if value is True else "FAIL", "GOVERNANCE_TRUE::" + key, str(value)))
        elif isinstance(value, bool):
            findings.append(Finding("PASS" if value is False else "FAIL", "GOVERNANCE_FALSE::" + key, str(value)))

    forbidden_texts = [
        "SIDE" + "USDT",
        "BEAR" + "USDT",
        "primary_net" + " * " + "0.18",
        "primary_net" + " * " + "0.34",
        "primary_net" + " * " + "0.49",
        "source_mode: " + "REAL_BINANCE_PUBLIC_HISTORICAL_NETWORK",
        "market_regime=" + "\"UNKNOWN\"",
    ]
    code_files = [p for p in [p for p in Path(".").rglob("*.py") if _is_project_file(p)] if "__pycache__" not in str(p)]
    for pattern in forbidden_texts:
        offenders = [str(path) for path in code_files if pattern in _read(path)]
        findings.append(Finding("PASS" if not offenders else "FAIL", "NO_FORBIDDEN_TEXT::" + pattern, ",".join(offenders)))

    for path in code_files:
        try:
            ast.parse(_read(path))
            findings.append(Finding("PASS", "AST_PARSE", str(path)))
        except SyntaxError as exc:
            findings.append(Finding("FAIL", "AST_PARSE", f"{path}: {exc}"))

    assert_offenders = []
    for path in code_files:
        if str(path).startswith("tests"):
            continue
        try:
            tree = ast.parse(_read(path))
        except SyntaxError:
            continue
        if any(isinstance(node, ast.Assert) for node in ast.walk(tree)):
            assert_offenders.append(str(path))
    findings.append(Finding("PASS" if not assert_offenders else "FAIL", "NO_ASSERT_IN_PRODUCTION", ",".join(assert_offenders)))

    fail_count = sum(1 for item in findings if item.status == "FAIL")
    pass_count = sum(1 for item in findings if item.status == "PASS")
    return {
        "overall_status": "PASS" if fail_count == 0 else "FAIL",
        "pass_count": pass_count,
        "fail_count": fail_count,
        "findings": findings,
    }


def main() -> None:
    report = run_audit()
    print("ALSULTANBOT_CLEAN_FULL_PROJECT_AUDIT")
    print("overall_status=" + report["overall_status"])
    print("pass_count=" + str(report["pass_count"]))
    print("fail_count=" + str(report["fail_count"]))
    for finding in report["findings"]:
        print(f"[{finding.status}] {finding.code} :: {finding.detail}")


if __name__ == "__main__":
    main()
