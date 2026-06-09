"""Static audit for CleanFull v0.45.6.11-r7 Institutional Composite Score Engine."""
from __future__ import annotations

import ast
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REQUIRED_FILES = [
    "research/institutional_composite_score_constants.py",
    "research/institutional_composite_score_engine.py",
    "tools/audit_institutional_composite_score_engine.py",
    "tests/test_institutional_composite_score_engine_static.py",
    "docs/INSTITUTIONAL_COMPOSITE_SCORE_ENGINE.md",
    "requirements-institutional-composite-score-engine.txt",
    "RUN_CLEANFULL_v0.45.6.11-r7.ps1",
]
REQUIRED_TOKENS = [
    "INSTITUTIONAL_COMPOSITE_SCORE_ENGINE_MOMENTUM_VOLUME_LIQUIDITY_VOLATILITY_INERTIA_DYNAMIC_WEIGHTING_REGIME_CONDITIONED_SIGMOID_REAL_DATA_ONLY",
    "class CompositeScoreEngine",
    "def _calculate_zscore",
    "def get_dynamic_weights",
    "def generate_score",
    "Momentum",
    "Volume/Liquidity",
    "Volatility",
    "Inertia",
    "100.0 / (1.0 + math.exp(-clipped))",
    "DYNAMIC_WEIGHT_MATRIX",
    "rolling_percentile_thresholds_used",
    "MONTE_CARLO_NOISE_STD",
]
FORBIDDEN_TOKENS = [
    "send_order(",
    "create_order(",
    "api_key_required = True",
    "live_trading_enabled = True",
    "real_order_request_created = True",
]


def run_audit() -> dict:
    findings = []
    for rel in REQUIRED_FILES:
        p = ROOT / rel
        ok = p.exists()
        findings.append({"status": "PASS" if ok else "FAIL", "check": "REQUIRED_FILE", "detail": rel})
        if ok and p.suffix == ".py":
            try:
                ast.parse(p.read_text(encoding="utf-8"))
                findings.append({"status": "PASS", "check": "AST_PARSE", "detail": rel})
            except SyntaxError as exc:
                findings.append({"status": "FAIL", "check": "AST_PARSE", "detail": f"{rel}: {exc}"})
    engine_text = ""
    for rel in ["research/institutional_composite_score_constants.py", "research/institutional_composite_score_engine.py"]:
        p = ROOT / rel
        if p.exists():
            engine_text += "\n" + p.read_text(encoding="utf-8")
    for token in REQUIRED_TOKENS:
        findings.append({"status": "PASS" if token in engine_text else "FAIL", "check": "REQUIRED_TOKEN", "detail": token})
    for token in FORBIDDEN_TOKENS:
        findings.append({"status": "PASS" if token not in engine_text else "FAIL", "check": "FORBIDDEN_TOKEN_ABSENT", "detail": token})
    fail_count = sum(1 for f in findings if f["status"] != "PASS")
    return {"overall_status": "PASS" if fail_count == 0 else "FAIL", "pass_count": len(findings) - fail_count, "fail_count": fail_count, "findings": findings}


if __name__ == "__main__":
    report = run_audit()
    print(json.dumps(report, indent=2))
