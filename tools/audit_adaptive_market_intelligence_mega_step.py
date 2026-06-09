"""Audit CleanFull 45.4.0 adaptive market intelligence mega-step."""
from __future__ import annotations

import ast
import json
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Finding:
    status: str
    code: str
    detail: str


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8") if path.exists() else ""


def run_audit() -> dict[str, object]:
    findings: list[Finding] = []
    required_files = [
        "config/adaptive_market_intelligence_mega_step.json",
        "research/adaptive_market_intelligence_mega_step.py",
        "tools/audit_adaptive_market_intelligence_mega_step.py",
        "tests/test_adaptive_market_intelligence_mega_step.py",
        "docs/ADAPTIVE_MARKET_INTELLIGENCE_MEGA_STEP.md",
    ]
    for rel in required_files:
        findings.append(Finding("PASS" if Path(rel).exists() else "FAIL", "REQUIRED_FILE", rel))

    settings = json.loads(Path("config/settings.json").read_text(encoding="utf-8"))
    findings.append(Finding("PASS" if settings["project"]["version"] == "0.45.4.2" else "FAIL", "VERSION_SYNC", settings["project"].get("version", "")))

    config = json.loads(Path("config/adaptive_market_intelligence_mega_step.json").read_text(encoding="utf-8"))
    expected_layers = [
        "canonical_dataset",
        "market_state_engine",
        "strategy_family_library",
        "adaptive_selector",
        "online_health_monitor",
        "risk_leverage_governor",
        "recalibration_loop",
        "governance",
    ]
    for layer in expected_layers:
        findings.append(Finding("PASS" if layer in config else "FAIL", "ADAPTIVE_LAYER_CONFIG::" + layer, layer))

    families = set(config["strategy_family_library"]["families"])
    required_families = {
        "MOMENTUM_BREAKOUT_CONTINUATION",
        "BTC_RELATIVE_STRENGTH_ROTATION",
        "RANGE_MEAN_REVERSION",
        "VOLATILITY_COMPRESSION_BREAKOUT",
        "LIQUIDITY_SWEEP_REVERSAL",
        "DEFENSIVE_NO_TRADE",
    }
    findings.append(Finding("PASS" if required_families.issubset(families) else "FAIL", "STRATEGY_FAMILY_LIBRARY_COMPLETE", str(sorted(families))))

    dataset = config["canonical_dataset"]
    expected_root_ok = "LOCAL-STEP45-1-R2-BINANCE-PUBLIC-HISTORICAL-3Y-EXPANSION" in dataset["expected_root"]
    findings.append(Finding("PASS" if expected_root_ok else "FAIL", "CANONICAL_LOCAL_R2_ROOT", dataset["expected_root"]))
    findings.append(Finding("PASS" if len(dataset["expected_symbols"]) == 9 and len(dataset["expected_timeframes"]) == 3 else "FAIL", "EXPECTED_27_FILES", str(dataset)))
    findings.append(Finding("PASS" if "UNIT" in dataset["forbidden_path_tokens"] else "FAIL", "UNIT_FORBIDDEN", str(dataset["forbidden_path_tokens"])))

    governance = config["governance"]
    false_keys = [
        "api_key_required",
        "private_endpoint_used",
        "signed_request_used",
        "network_used",
        "strategy_runtime_enabled",
        "paper_trading_enabled",
        "real_order_request_created",
        "live_trading_enabled",
    ]
    for key in false_keys:
        findings.append(Finding("PASS" if governance.get(key) is False else "FAIL", "GOVERNANCE_FALSE::" + key, str(governance.get(key))))
    findings.append(Finding("PASS" if governance.get("risk_engine_final_authority") is True else "FAIL", "RISK_ENGINE_FINAL_AUTHORITY", str(governance.get("risk_engine_final_authority"))))

    module_text = _read(Path("research/adaptive_market_intelligence_mega_step.py"))
    required_terms = [
        "resolve_canonical_dataset",
        "build_market_states",
        "generate_strategy_events",
        "build_adaptive_selector",
        "build_online_health",
        "build_risk_governor",
        "build_recalibration_loop",
        "same_bar_resolution",
        "CONSERVATIVE_STOP_FIRST",
    ]
    for term in required_terms:
        findings.append(Finding("PASS" if term in module_text else "FAIL", "MODULE_TERM::" + term, term))

    forbidden_runtime_terms = [
        "create_order",
        "submit_order",
        "paper_broker",
        "live_trading_enabled=True",
        "strategy_router_activated=True",
    ]
    for term in forbidden_runtime_terms:
        findings.append(Finding("PASS" if term not in module_text else "FAIL", "NO_RUNTIME_TERM::" + term, term))

    code_files = [path for path in Path(".").rglob("*.py") if "__pycache__" not in str(path)]
    for path in code_files:
        try:
            ast.parse(_read(path))
            findings.append(Finding("PASS", "AST_PARSE", str(path)))
        except SyntaxError as exc:
            findings.append(Finding("FAIL", "AST_PARSE", f"{path}: {exc}"))

    assert_offenders: list[str] = []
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
    return {"overall_status": "PASS" if fail_count == 0 else "FAIL", "pass_count": pass_count, "fail_count": fail_count, "findings": findings}


def main() -> None:
    report = run_audit()
    print("ALSULTANBOT_ADAPTIVE_MARKET_INTELLIGENCE_MEGA_STEP_AUDIT")
    print("overall_status=" + report["overall_status"])
    print("pass_count=" + str(report["pass_count"]))
    print("fail_count=" + str(report["fail_count"]))
    for finding in report["findings"]:
        print(f"[{finding.status}] {finding.code} :: {finding.detail}")


if __name__ == "__main__":
    main()
