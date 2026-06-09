
"""Audit CleanFull v0.45.4.2 professional triple barrier labeler smoke."""
from __future__ import annotations

import ast
import json
from dataclasses import dataclass
from pathlib import Path
from typing import List
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from research.professional_triple_barrier_labeler import run_professional_triple_barrier_labeler_smoke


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
        "docs/PROFESSIONAL_TRIPLE_BARRIER_LABELER_SMOKE.md",
        "config/professional_triple_barrier_labeler_smoke.json",
        "research/professional_triple_barrier_labeler.py",
        "tests/test_professional_triple_barrier_labeler.py",
    ]
    for rel in required_files:
        findings.append(Finding("PASS" if Path(rel).exists() else "FAIL", "REQUIRED_FILE", rel))

    settings = json.loads(Path("config/settings.json").read_text(encoding="utf-8", errors="ignore"))
    findings.append(Finding("PASS" if settings["project"]["version"] == "0.45.4.2" else "FAIL", "VERSION_SYNC", settings["project"].get("version", "")))

    cfg = json.loads(Path("config/professional_triple_barrier_labeler_smoke.json").read_text(encoding="utf-8", errors="ignore"))
    findings.append(Finding("PASS" if cfg["version"] == "0.45.4.2" else "FAIL", "CONFIG_VERSION_SYNC", str(cfg.get("version"))))
    findings.append(Finding("PASS" if cfg["labeling_policy"]["entry_price_policy"] == "NEXT_BAR_OPEN_AFTER_SIGNAL_CLOSE" else "FAIL", "NEXT_BAR_OPEN_ENTRY", str(cfg["labeling_policy"].get("entry_price_policy"))))
    findings.append(Finding("PASS" if cfg["labeling_policy"]["ambiguous_touch_policy"] == "CONSERVATIVE_STOP_FIRST_AND_FLAG_FOR_REVIEW" else "FAIL", "AMBIGUOUS_STOP_FIRST", str(cfg["labeling_policy"].get("ambiguous_touch_policy"))))
    findings.append(Finding("PASS" if float(cfg["cost_hurdle_policy"]["round_trip_cost_bps"]) >= 20.0 else "FAIL", "ROUND_TRIP_COST_20_BPS", str(cfg["cost_hurdle_policy"].get("round_trip_cost_bps"))))
    findings.append(Finding("PASS" if float(cfg["cost_hurdle_policy"]["required_net_bps"]) >= 25.0 else "FAIL", "REQUIRED_NET_25_BPS", str(cfg["cost_hurdle_policy"].get("required_net_bps"))))
    findings.append(Finding("PASS" if cfg["labeling_policy"]["allow_strategy_trigger_runtime"] is False else "FAIL", "NO_STRATEGY_TRIGGER_RUNTIME", str(cfg["labeling_policy"].get("allow_strategy_trigger_runtime"))))

    for key, value in cfg["governance"].items():
        if key == "risk_engine_final_authority":
            findings.append(Finding("PASS" if value is True else "FAIL", "GOVERNANCE_TRUE::" + key, str(value)))
        elif isinstance(value, bool):
            findings.append(Finding("PASS" if value is False else "FAIL", "GOVERNANCE_FALSE::" + key, str(value)))

    source = _read(Path("research/professional_triple_barrier_labeler.py"))
    required_phrases = [
        "CONSERVATIVE_STOP_FIRST",
        "NEXT_BAR_OPEN_AFTER_SIGNAL_CLOSE",
        "UNIFORM_RESEARCH_EVENT_GRID_NOT_STRATEGY_TRIGGER",
        "round_trip_cost_bps",
        "required_net_bps",
        "AMBIGUOUS_STOP_FIRST",
    ]
    for phrase in required_phrases:
        findings.append(Finding("PASS" if phrase in source else "FAIL", "MODULE_PHRASE::" + phrase, phrase))

    forbidden_phrases = ["submit_order", "create_order", "signed request", "api_key_required = True"]
    for phrase in forbidden_phrases:
        findings.append(Finding("PASS" if phrase not in source else "FAIL", "NO_FORBIDDEN_PHRASE::" + phrase, phrase))

    py_files = [p for p in Path(".").rglob("*.py") if "__pycache__" not in str(p)]
    for path in py_files:
        try:
            ast.parse(_read(path))
            findings.append(Finding("PASS", "AST_PARSE", str(path)))
        except SyntaxError as exc:
            findings.append(Finding("FAIL", "AST_PARSE", f"{path}: {exc}"))

    fail_count = sum(1 for item in findings if item.status == "FAIL")
    pass_count = sum(1 for item in findings if item.status == "PASS")
    return {"overall_status": "PASS" if fail_count == 0 else "FAIL", "pass_count": pass_count, "fail_count": fail_count, "findings": findings}


def main() -> None:
    report = run_audit()
    print("ALSULTANBOT_CLEANFULL_4534_PROFESSIONAL_TRIPLE_BARRIER_LABELER_AUDIT")
    print("overall_status=" + str(report["overall_status"]))
    print("pass_count=" + str(report["pass_count"]))
    print("fail_count=" + str(report["fail_count"]))
    for finding in report["findings"]:
        print(f"[{finding.status}] {finding.code} :: {finding.detail}")


if __name__ == "__main__":
    main()
