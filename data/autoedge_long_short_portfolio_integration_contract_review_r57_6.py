"""r57.6 LONG/SHORT Portfolio Integration Contract Review.

This module freezes review-only integration rules for the existing two SHORT edges
plus the selected LONG hedge from r57.5. It creates contract artifacts only.
No network, no orders, no runtime activation.
"""
from __future__ import annotations

import argparse
import csv
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

VERSION = "0.45.7.57-r57.6"
STEP_NAME = "LONG/SHORT Portfolio Integration Contract Review"
DEFAULT_MEMORY_DIR = Path("memory") / "auto_edge_discovery_engine_r56"
SOURCE_R57_5_REPORT_JSON = "r57_5_long_short_shadow_portfolio_observation_report.json"

REPORT_JSON = "r57_6_long_short_portfolio_integration_contract_review_report.json"
INTEGRATION_CONTRACT_JSON = "r57_6_portfolio_integration_contract.json"
EDGE_RULES_CSV = "r57_6_edge_integration_rules.csv"
ALLOCATION_CONTRACT_CSV = "r57_6_allocation_contract.csv"
EXPOSURE_CAPS_CSV = "r57_6_exposure_caps.csv"
CONFLICT_RULES_CSV = "r57_6_conflict_handling_rules.csv"
KILL_SWITCH_RULES_CSV = "r57_6_kill_switch_rules.csv"
SOURCE_REVIEW_CSV = "r57_6_source_review.csv"
SAFETY_REVIEW_CSV = "r57_6_safety_review.csv"

SHORT_EDGE_1_ID = "EDGE_1_R55_VOLATILE_TRANSITION_FUNDING_EXTREME_SHORT"
SHORT_EDGE_1_MECHANISM = "LIQUIDATION_CASCADE"
SHORT_EDGE_2_ID = "EDGE_2_R56_ADX_ATR_FUNDING_HIGH_SHORT"
SHORT_EDGE_2_MECHANISM = "FUNDING_RATE_REVERSION"

PASS_DECISION = (
    "R57_6_LONG_SHORT_PORTFOLIO_INTEGRATION_CONTRACT_REVIEW_PASSED_"
    "READY_FOR_R57_7_CONTROLLED_PAPER_PORTFOLIO_START_REVIEW_NO_ACTIVATION"
)
HELD_DECISION = "R57_6_LONG_SHORT_PORTFOLIO_INTEGRATION_CONTRACT_REVIEW_HELD_NO_ACTIVATION"


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def to_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value != 0
    if isinstance(value, str):
        return value.strip().lower() in {"true", "1", "yes", "y", "pass", "passed"}
    return False


def to_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None:
            return default
        text = str(value).strip()
        if text == "":
            return default
        return float(text)
    except (TypeError, ValueError):
        return default


def ensure_dir(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)


def read_json(path: Path) -> Dict[str, Any]:
    with path.open("r", encoding="utf-8") as fh:
        data = json.load(fh)
    if not isinstance(data, dict):
        return {}
    return data


def write_json(path: Path, data: Dict[str, Any]) -> None:
    with path.open("w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, sort_keys=True, ensure_ascii=False)
        fh.write("\n")


def write_csv(path: Path, rows: Iterable[Dict[str, Any]], fieldnames: List[str]) -> None:
    with path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def load_source_report(memory_dir: Path) -> Tuple[bool, Dict[str, Any], Path]:
    path = memory_dir / SOURCE_R57_5_REPORT_JSON
    if not path.exists():
        return False, {}, path
    return True, read_json(path), path


def build_edge_rules(source: Dict[str, Any]) -> List[Dict[str, Any]]:
    long_edge_id = str(source.get("selected_candidate_id") or "R57_2_LONG_R57_2_MARKET_BREADTH_UPSIDE_Q90")
    long_mechanism = str(source.get("selected_mechanism") or "MARKET_WIDE_UPSIDE_BREADTH")
    return [
        {
            "edge_id": SHORT_EDGE_1_ID,
            "direction": "SHORT",
            "mechanism": SHORT_EDGE_1_MECHANISM,
            "role": "PRIMARY_SHORT_ALPHA",
            "runtime_status": "CONTRACT_ONLY_NOT_ACTIVE",
            "integration_action": "KEEP_AS_SHORT_EDGE_WITH_PORTFOLIO_CAPS",
            "requires_operator_start": True,
        },
        {
            "edge_id": SHORT_EDGE_2_ID,
            "direction": "SHORT",
            "mechanism": SHORT_EDGE_2_MECHANISM,
            "role": "PRIMARY_SHORT_ALPHA",
            "runtime_status": "CONTRACT_ONLY_NOT_ACTIVE",
            "integration_action": "KEEP_AS_SHORT_EDGE_WITH_PORTFOLIO_CAPS",
            "requires_operator_start": True,
        },
        {
            "edge_id": long_edge_id,
            "direction": "LONG",
            "mechanism": long_mechanism,
            "role": "COUNTER_EDGE_HEDGE_OVERLAY",
            "runtime_status": "CONTRACT_ONLY_NOT_ACTIVE",
            "integration_action": "ADD_AS_HEDGE_ONLY_AFTER_SEPARATE_START_REVIEW",
            "requires_operator_start": True,
        },
    ]


def build_allocation_contract(source: Dict[str, Any]) -> List[Dict[str, Any]]:
    # Contract-level risk budget split only; this module does not apply sizing.
    return [
        {
            "allocation_id": "SHORT_EDGE_1_RISK_BUDGET",
            "edge_id": SHORT_EDGE_1_ID,
            "direction": "SHORT",
            "risk_budget_percent": 40.0,
            "max_concurrent_positions": 1,
            "sizing_state": "FROZEN_CONTRACT_ONLY",
            "notes": "Primary short edge budget. No runtime sizing is changed here.",
        },
        {
            "allocation_id": "SHORT_EDGE_2_RISK_BUDGET",
            "edge_id": SHORT_EDGE_2_ID,
            "direction": "SHORT",
            "risk_budget_percent": 40.0,
            "max_concurrent_positions": 1,
            "sizing_state": "FROZEN_CONTRACT_ONLY",
            "notes": "Primary short edge budget. No runtime sizing is changed here.",
        },
        {
            "allocation_id": "LONG_HEDGE_OVERLAY_RISK_BUDGET",
            "edge_id": str(source.get("selected_candidate_id") or "R57_2_LONG_R57_2_MARKET_BREADTH_UPSIDE_Q90"),
            "direction": "LONG",
            "risk_budget_percent": 20.0,
            "max_concurrent_positions": 1,
            "sizing_state": "FROZEN_CONTRACT_ONLY",
            "notes": "Hedge overlay budget only. It is not an independent leverage/risk increase.",
        },
    ]


def build_exposure_caps(source: Dict[str, Any]) -> List[Dict[str, Any]]:
    source_short_dd = to_float(source.get("short_only_max_drawdown_r"), to_float(source.get("source_max_drawdown_r"), 0.0))
    source_hedged_dd = to_float(source.get("hedged_max_drawdown_r"), 0.0)
    observed_cap = round(max(source_hedged_dd * 1.20, source_hedged_dd + 2.0), 6) if source_hedged_dd else 0.0
    baseline_cap = round(source_short_dd * 0.85, 6) if source_short_dd else 0.0
    max_hedged_drawdown_cap_r = round(min(x for x in [observed_cap, baseline_cap] if x > 0), 6) if (observed_cap or baseline_cap) else 30.0
    return [
        {
            "cap_id": "GROSS_EDGE_RISK_BUDGET_CAP",
            "cap_type": "PORTFOLIO",
            "cap_value": 100.0,
            "unit": "PERCENT_OF_CONTRACT_RISK_BUDGET",
            "action_on_breach": "BLOCK_NEW_SIGNALS",
        },
        {
            "cap_id": "NET_SHORT_RISK_BUDGET_CAP",
            "cap_type": "DIRECTIONAL_EXPOSURE",
            "cap_value": 80.0,
            "unit": "PERCENT_OF_CONTRACT_RISK_BUDGET",
            "action_on_breach": "BLOCK_ADDITIONAL_SHORT_SIGNALS",
        },
        {
            "cap_id": "LONG_HEDGE_RISK_BUDGET_CAP",
            "cap_type": "DIRECTIONAL_EXPOSURE",
            "cap_value": 20.0,
            "unit": "PERCENT_OF_CONTRACT_RISK_BUDGET",
            "action_on_breach": "BLOCK_ADDITIONAL_LONG_HEDGE_SIGNALS",
        },
        {
            "cap_id": "MAX_TOTAL_OPEN_EDGES_CAP",
            "cap_type": "CONCURRENCY",
            "cap_value": 3,
            "unit": "EDGE_SLOTS",
            "action_on_breach": "BLOCK_NEW_SIGNALS",
        },
        {
            "cap_id": "MAX_HEDGED_DRAWDOWN_R_CONTRACT_CAP",
            "cap_type": "DRAWDOWN",
            "cap_value": max_hedged_drawdown_cap_r,
            "unit": "R",
            "action_on_breach": "TRIGGER_KILL_SWITCH_REVIEW_ONLY",
        },
        {
            "cap_id": "MIN_NET_R_PRESERVATION_CAP",
            "cap_type": "PERFORMANCE_PRESERVATION",
            "cap_value": 90.0,
            "unit": "PERCENT_OF_SHORT_ONLY_NET_R",
            "action_on_breach": "DISABLE_LONG_HEDGE_FOR_REVIEW_ONLY",
        },
    ]


def build_conflict_rules(source: Dict[str, Any]) -> List[Dict[str, Any]]:
    long_edge_id = str(source.get("selected_candidate_id") or "R57_2_LONG_R57_2_MARKET_BREADTH_UPSIDE_Q90")
    return [
        {
            "rule_id": "SAME_SYMBOL_OPPOSING_DIRECTION_BLOCK",
            "priority": 1,
            "condition": "SHORT and LONG signals appear on the same symbol in the same decision cycle",
            "action": "BLOCK_NEW_OPPOSING_SIGNAL_AND_KEEP_EXISTING_OBSERVATION_UNCHANGED",
        },
        {
            "rule_id": "PORTFOLIO_LEVEL_LONG_HEDGE_ALLOWED",
            "priority": 2,
            "condition": f"{long_edge_id} fires as market-wide breadth hedge while SHORT edges remain portfolio-level exposure",
            "action": "ALLOW_LONG_HEDGE_WITHIN_20_PERCENT_RISK_BUDGET_CAP_AFTER_SEPARATE_START_REVIEW",
        },
        {
            "rule_id": "SHORT_EDGE_CONFLICT_PRIORITY",
            "priority": 3,
            "condition": "Both SHORT edges fire on the same symbol in the same decision cycle",
            "action": "KEEP_HIGHER_CONFIDENCE_SHORT_EDGE_AND_BLOCK_DUPLICATE_SYMBOL_EXPOSURE",
        },
        {
            "rule_id": "LONG_HEDGE_NOT_INDEPENDENT_ALPHA",
            "priority": 4,
            "condition": "LONG hedge fires without active or recent short-delta risk context",
            "action": "KEEP_AS_SHADOW_OR_BLOCK_UNTIL_PORTFOLIO_CONTEXT_CONFIRMS_HEDGE_NEED",
        },
        {
            "rule_id": "NO_LEVERAGE_AMPLIFICATION_FROM_HEDGE",
            "priority": 5,
            "condition": "Adding LONG hedge would increase gross exposure beyond contract cap",
            "action": "BLOCK_LONG_HEDGE_OR_REDUCE_NEW_SHORT_ADMISSION_FOR_REVIEW_ONLY",
        },
        {
            "rule_id": "RISK_ENGINE_FINAL_AUTHORITY",
            "priority": 0,
            "condition": "Any conflict with Risk Engine decision",
            "action": "RISK_ENGINE_DECISION_OVERRIDES_PORTFOLIO_INTEGRATION_CONTRACT",
        },
    ]


def build_kill_switch_rules(source: Dict[str, Any]) -> List[Dict[str, Any]]:
    short_only_dd = to_float(source.get("short_only_max_drawdown_r"), to_float(source.get("source_max_drawdown_r"), 0.0))
    hedged_dd = to_float(source.get("hedged_max_drawdown_r"), 0.0)
    net_preservation = to_float(source.get("net_r_preservation_percent"), 0.0)
    drawdown_reduction = to_float(source.get("drawdown_reduction_percent"), 0.0)
    return [
        {
            "rule_id": "HEDGED_DRAWDOWN_WORSE_THAN_SHORT_ONLY",
            "trigger": "hedged_max_drawdown_r >= short_only_max_drawdown_r",
            "reference_value": short_only_dd,
            "action": "DISABLE_LONG_HEDGE_AND_HOLD_FOR_REVIEW",
        },
        {
            "rule_id": "DRAWDOWN_REDUCTION_BELOW_MINIMUM",
            "trigger": "drawdown_reduction_percent < 15.0",
            "reference_value": drawdown_reduction,
            "action": "HOLD_PORTFOLIO_INTEGRATION_AND_REQUIRE_REDESIGN",
        },
        {
            "rule_id": "NET_R_PRESERVATION_BELOW_MINIMUM",
            "trigger": "net_r_preservation_percent < 90.0",
            "reference_value": net_preservation,
            "action": "DISABLE_LONG_HEDGE_AND_HOLD_FOR_REVIEW",
        },
        {
            "rule_id": "HEDGE_OVERLAY_UNDERPERFORMS",
            "trigger": "long_overlay_net_r <= 0",
            "reference_value": to_float(source.get("long_overlay_net_r"), 0.0),
            "action": "DISABLE_LONG_HEDGE_AND_RETURN_TO_SHORT_ONLY_REVIEW",
        },
        {
            "rule_id": "NEGATIVE_WINDOW_CLUSTER",
            "trigger": "three consecutive shadow observation windows are negative",
            "reference_value": to_float(source.get("positive_shadow_window_share_percent"), 0.0),
            "action": "ARM_SHADOW_KILL_SWITCH_REVIEW_ONLY",
        },
        {
            "rule_id": "PRICE_INTEGRITY_OR_LEDGER_FAILURE",
            "trigger": "price source mismatch, same snapshot close, abnormal jump, or ledger duplication detected",
            "reference_value": 0,
            "action": "STOP_PORTFOLIO_RUNTIME_START_REVIEW",
        },
        {
            "rule_id": "OPERATOR_OR_RISK_ENGINE_STOP",
            "trigger": "manual stop or Risk Engine stop condition",
            "reference_value": 0,
            "action": "STOP_AND_HOLD_FOR_REVIEW",
        },
    ]


def build_source_review(source_loaded: bool, source_path: Path, source: Dict[str, Any]) -> List[Dict[str, Any]]:
    return [
        {"check": "source_r57_5_report_exists", "passed": source_loaded, "value": str(source_path)},
        {"check": "source_r57_5_passed", "passed": to_bool(source.get("r57_5_passed")), "value": source.get("r57_5_passed")},
        {"check": "source_shadow_observation_passed", "passed": to_bool(source.get("shadow_observation_passed")), "value": source.get("shadow_observation_passed")},
        {"check": "source_portfolio_hedge_replay_passed", "passed": to_bool(source.get("source_portfolio_hedge_replay_passed", source.get("portfolio_hedge_replay_passed", True))), "value": source.get("source_portfolio_hedge_replay_passed", source.get("portfolio_hedge_replay_passed", True))},
        {"check": "source_long_counter_edge_candidate_found", "passed": to_bool(source.get("source_long_counter_edge_candidate_found", True)), "value": source.get("source_long_counter_edge_candidate_found", True)},
        {"check": "source_short_delta_exposure_detected", "passed": to_bool(source.get("source_short_delta_exposure_detected")), "value": source.get("source_short_delta_exposure_detected")},
        {"check": "source_long_counter_edge_required", "passed": to_bool(source.get("source_long_counter_edge_required")), "value": source.get("source_long_counter_edge_required")},
    ]


def build_safety_review() -> List[Dict[str, Any]]:
    return [
        {"check": "paper_order_request_created", "passed": True, "value": False},
        {"check": "real_order_request_created", "passed": True, "value": False},
        {"check": "real_order_submitted", "passed": True, "value": False},
        {"check": "live_trading", "passed": True, "value": False},
        {"check": "network_used", "passed": True, "value": False},
        {"check": "runner_execution_started", "passed": True, "value": False},
        {"check": "runtime_activation_created", "passed": True, "value": False},
        {"check": "config_write_allowed", "passed": True, "value": False},
        {"check": "risk_engine_final_authority", "passed": True, "value": True},
    ]


def validate_contract(
    edge_rules: List[Dict[str, Any]],
    allocation_contract: List[Dict[str, Any]],
    exposure_caps: List[Dict[str, Any]],
    conflict_rules: List[Dict[str, Any]],
    kill_switch_rules: List[Dict[str, Any]],
) -> Dict[str, bool]:
    allocation_sum = sum(to_float(row.get("risk_budget_percent")) for row in allocation_contract)
    directions = {str(row.get("direction")) for row in edge_rules}
    edge_count_ok = len(edge_rules) == 3
    allocation_ok = len(allocation_contract) == 3 and abs(allocation_sum - 100.0) <= 1e-9
    exposure_ok = len(exposure_caps) >= 5
    conflict_ok = len(conflict_rules) >= 5 and any(row.get("rule_id") == "RISK_ENGINE_FINAL_AUTHORITY" for row in conflict_rules)
    kill_switch_ok = len(kill_switch_rules) >= 6
    long_short_ok = "LONG" in directions and "SHORT" in directions
    return {
        "edge_integration_rules_passed": edge_count_ok and long_short_ok,
        "allocation_contract_passed": allocation_ok,
        "exposure_caps_passed": exposure_ok,
        "conflict_handling_passed": conflict_ok,
        "kill_switch_contract_passed": kill_switch_ok,
    }


def run_review(
    project_root: Optional[Path] = None,
    memory_dir: Optional[Path] = None,
    overwrite: bool = False,
) -> Dict[str, Any]:
    root = project_root or Path.cwd()
    mem = memory_dir or (root / DEFAULT_MEMORY_DIR)
    ensure_dir(mem)

    source_loaded, source, source_path = load_source_report(mem)
    source_review = build_source_review(source_loaded, source_path, source)
    safety_review = build_safety_review()

    source_ready = all(to_bool(row["passed"]) for row in source_review)
    blockers: List[str] = []
    if not source_loaded:
        blockers.append("SOURCE_R57_5_REPORT_MISSING")
    if source_loaded and not to_bool(source.get("r57_5_passed")):
        blockers.append("SOURCE_R57_5_NOT_PASSED")
    if source_loaded and not to_bool(source.get("shadow_observation_passed")):
        blockers.append("SOURCE_SHADOW_OBSERVATION_NOT_PASSED")
    if source_loaded and not to_bool(source.get("source_short_delta_exposure_detected")):
        blockers.append("SOURCE_SHORT_DELTA_EXPOSURE_NOT_DETECTED")
    if source_loaded and not to_bool(source.get("source_long_counter_edge_required")):
        blockers.append("SOURCE_LONG_COUNTER_EDGE_NOT_REQUIRED")

    edge_rules: List[Dict[str, Any]] = []
    allocation_contract: List[Dict[str, Any]] = []
    exposure_caps: List[Dict[str, Any]] = []
    conflict_rules: List[Dict[str, Any]] = []
    kill_switch_rules: List[Dict[str, Any]] = []
    contract_validation = {
        "edge_integration_rules_passed": False,
        "allocation_contract_passed": False,
        "exposure_caps_passed": False,
        "conflict_handling_passed": False,
        "kill_switch_contract_passed": False,
    }

    if source_ready:
        edge_rules = build_edge_rules(source)
        allocation_contract = build_allocation_contract(source)
        exposure_caps = build_exposure_caps(source)
        conflict_rules = build_conflict_rules(source)
        kill_switch_rules = build_kill_switch_rules(source)
        contract_validation = validate_contract(
            edge_rules,
            allocation_contract,
            exposure_caps,
            conflict_rules,
            kill_switch_rules,
        )
        for key, passed in contract_validation.items():
            if not passed:
                blockers.append(key.upper().replace("_PASSED", "_FAILED"))

    safety_review_passed = all(to_bool(row["passed"]) for row in safety_review)
    if not safety_review_passed:
        blockers.append("SAFETY_REVIEW_FAILED")

    integration_contract_created = source_ready and all(contract_validation.values())
    portfolio_integration_contract_passed = integration_contract_created and safety_review_passed
    r57_6_passed = portfolio_integration_contract_passed and not blockers

    selected_candidate_id = str(source.get("selected_candidate_id") or "")
    selected_mechanism = str(source.get("selected_mechanism") or "")
    report: Dict[str, Any] = {
        "r57_6_status": "LONG_SHORT_PORTFOLIO_INTEGRATION_CONTRACT_REVIEW_COMPLETED",
        "r57_6_decision": PASS_DECISION if r57_6_passed else HELD_DECISION,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": utc_now_iso(),
        "source_r57_5_report_loaded": source_loaded,
        "source_r57_5_passed": to_bool(source.get("r57_5_passed")),
        "source_shadow_observation_passed": to_bool(source.get("shadow_observation_passed")),
        "source_portfolio_hedge_replay_passed": to_bool(source.get("source_portfolio_hedge_replay_passed", source.get("portfolio_hedge_replay_passed", True))) if source_loaded else False,
        "source_short_delta_exposure_detected": to_bool(source.get("source_short_delta_exposure_detected")),
        "source_long_counter_edge_required": to_bool(source.get("source_long_counter_edge_required")),
        "source_max_drawdown_r": to_float(source.get("source_max_drawdown_r"), to_float(source.get("short_only_max_drawdown_r"))),
        "selected_candidate_id": selected_candidate_id,
        "selected_mechanism": selected_mechanism,
        "selected_hedge_fit_score": to_float(source.get("selected_hedge_fit_score")),
        "selected_candidate_avg_net_r": to_float(source.get("selected_candidate_avg_net_r")),
        "short_only_net_r": to_float(source.get("short_only_net_r")),
        "long_overlay_net_r": to_float(source.get("long_overlay_net_r")),
        "hedged_net_r": to_float(source.get("hedged_net_r")),
        "short_only_max_drawdown_r": to_float(source.get("short_only_max_drawdown_r"), to_float(source.get("source_max_drawdown_r"))),
        "hedged_max_drawdown_r": to_float(source.get("hedged_max_drawdown_r")),
        "drawdown_reduction_percent": to_float(source.get("drawdown_reduction_percent")),
        "net_r_preservation_percent": to_float(source.get("net_r_preservation_percent")),
        "portfolio_edge_count": len(edge_rules),
        "short_edge_count": sum(1 for row in edge_rules if row.get("direction") == "SHORT"),
        "long_edge_count": sum(1 for row in edge_rules if row.get("direction") == "LONG"),
        "edge_integration_rule_count": len(edge_rules),
        "allocation_rule_count": len(allocation_contract),
        "exposure_cap_rule_count": len(exposure_caps),
        "conflict_rule_count": len(conflict_rules),
        "kill_switch_rule_count": len(kill_switch_rules),
        "gross_risk_budget_cap_percent": 100.0 if allocation_contract else 0.0,
        "long_hedge_risk_budget_percent": 20.0 if allocation_contract else 0.0,
        "short_total_risk_budget_percent": 80.0 if allocation_contract else 0.0,
        "risk_engine_final_authority": True,
        "integration_contract_created": integration_contract_created,
        "portfolio_integration_contract_passed": portfolio_integration_contract_passed,
        "edge_integration_rules_passed": contract_validation["edge_integration_rules_passed"],
        "allocation_contract_passed": contract_validation["allocation_contract_passed"],
        "exposure_caps_passed": contract_validation["exposure_caps_passed"],
        "conflict_handling_passed": contract_validation["conflict_handling_passed"],
        "kill_switch_contract_passed": contract_validation["kill_switch_contract_passed"],
        "safety_review_passed": safety_review_passed,
        "r57_6_passed": r57_6_passed,
        "next_step_allowed": "R57_7_CONTROLLED_PAPER_PORTFOLIO_START_REVIEW_NO_ACTIVATION" if r57_6_passed else None,
        "paper_order_request_created": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading": False,
        "network_used": False,
        "runner_execution_started": False,
        "runtime_activation_created": False,
        "config_write_allowed": False,
        "blocker_summary": blockers,
        "report_path": str(mem / REPORT_JSON),
    }

    if not overwrite and (mem / REPORT_JSON).exists():
        blockers.append("OUTPUT_EXISTS_USE_OVERWRITE")
        report["r57_6_passed"] = False
        report["r57_6_decision"] = HELD_DECISION
        report["blocker_summary"] = blockers
        write_json(mem / REPORT_JSON, report)
        return report

    write_csv(mem / SOURCE_REVIEW_CSV, source_review, ["check", "passed", "value"])
    write_csv(mem / SAFETY_REVIEW_CSV, safety_review, ["check", "passed", "value"])
    if source_ready:
        write_csv(mem / EDGE_RULES_CSV, edge_rules, ["edge_id", "direction", "mechanism", "role", "runtime_status", "integration_action", "requires_operator_start"])
        write_csv(mem / ALLOCATION_CONTRACT_CSV, allocation_contract, ["allocation_id", "edge_id", "direction", "risk_budget_percent", "max_concurrent_positions", "sizing_state", "notes"])
        write_csv(mem / EXPOSURE_CAPS_CSV, exposure_caps, ["cap_id", "cap_type", "cap_value", "unit", "action_on_breach"])
        write_csv(mem / CONFLICT_RULES_CSV, conflict_rules, ["rule_id", "priority", "condition", "action"])
        write_csv(mem / KILL_SWITCH_RULES_CSV, kill_switch_rules, ["rule_id", "trigger", "reference_value", "action"])
        contract = {
            "version": VERSION,
            "step_name": STEP_NAME,
            "created_utc": report["created_utc"],
            "selected_long_hedge": {
                "candidate_id": selected_candidate_id,
                "mechanism": selected_mechanism,
                "hedge_fit_score": report["selected_hedge_fit_score"],
            },
            "edge_rules": edge_rules,
            "allocation_contract": allocation_contract,
            "exposure_caps": exposure_caps,
            "conflict_rules": conflict_rules,
            "kill_switch_rules": kill_switch_rules,
            "activation_status": "NO_ACTIVATION_CONTRACT_ONLY",
            "risk_engine_final_authority": True,
        }
        write_json(mem / INTEGRATION_CONTRACT_JSON, contract)
    write_json(mem / REPORT_JSON, report)
    return report


def print_report(report: Dict[str, Any]) -> None:
    keys = [
        "r57_6_status",
        "r57_6_decision",
        "version",
        "source_r57_5_report_loaded",
        "source_r57_5_passed",
        "source_shadow_observation_passed",
        "source_portfolio_hedge_replay_passed",
        "source_short_delta_exposure_detected",
        "source_long_counter_edge_required",
        "selected_candidate_id",
        "selected_mechanism",
        "portfolio_edge_count",
        "short_edge_count",
        "long_edge_count",
        "edge_integration_rule_count",
        "allocation_rule_count",
        "exposure_cap_rule_count",
        "conflict_rule_count",
        "kill_switch_rule_count",
        "gross_risk_budget_cap_percent",
        "short_total_risk_budget_percent",
        "long_hedge_risk_budget_percent",
        "integration_contract_created",
        "portfolio_integration_contract_passed",
        "edge_integration_rules_passed",
        "allocation_contract_passed",
        "exposure_caps_passed",
        "conflict_handling_passed",
        "kill_switch_contract_passed",
        "safety_review_passed",
        "risk_engine_final_authority",
        "r57_6_passed",
        "next_step_allowed",
        "paper_order_request_created",
        "real_order_request_created",
        "real_order_submitted",
        "live_trading",
        "network_used",
        "runner_execution_started",
        "runtime_activation_created",
        "blocker_summary",
        "report_path",
    ]
    for key in keys:
        print(f"{key}={report.get(key)}")


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--memory-dir", default=str(DEFAULT_MEMORY_DIR))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args(argv)
    project_root = Path.cwd()
    memory_dir = Path(args.memory_dir)
    if not memory_dir.is_absolute():
        memory_dir = project_root / memory_dir
    report = run_review(project_root=project_root, memory_dir=memory_dir, overwrite=args.overwrite)
    print_report(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
