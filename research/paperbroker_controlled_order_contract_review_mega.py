from __future__ import annotations

import argparse
import csv
import json
import math
import hashlib
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean, median, pstdev
from typing import Any, Dict, List, Optional


VERSION = "0.45.6.61-r13.26-mega"
STEP_NAME = "PaperBroker Controlled Paper Order Contract Review + Safety Envelope + No-Execution Freeze"

DEFAULT_OBSERVATION_DIR = Path("memory/controlled_paperbroker_shadow_observation_mega")
DEFAULT_OUTPUT_DIR = Path("memory/paperbroker_controlled_order_contract_review_mega")

STATUS_COMPLETED = "PAPERBROKER_CONTROLLED_ORDER_CONTRACT_REVIEW_MEGA_COMPLETED"
DECISION_READY = "PAPERBROKER_CONTROLLED_ORDER_CONTRACT_REVIEW_MEGA_READY_FOR_PAPER_ORDER_DRY_CONSTRUCTION_NO_SUBMIT"
DECISION_HELD = "PAPERBROKER_CONTROLLED_ORDER_CONTRACT_REVIEW_MEGA_HELD_FOR_OBSERVATION_REPAIR"

NO_EXECUTION_FLAGS = {
    "real_data_only": True,
    "virtual_trader_only": True,
    "contract_review_only": True,
    "paper_execution_enabled": False,
    "paperbroker_shadow_execution_enabled": False,
    "paperbroker_controlled_paper_order_enabled": False,
    "paper_order_candidate_created": False,
    "paper_order_request_created": False,
    "paper_order_fill_created": False,
    "market_close_order_created": False,
    "real_order_request_created": False,
    "real_order_submitted": False,
    "live_trading_enabled": False,
    "api_key_required": False,
    "api_key_input_allowed": False,
    "private_endpoint_used": False,
    "private_endpoints_allowed": False,
    "signed_request_used": False,
    "signed_requests_allowed": False,
    "order_endpoint_used": False,
    "network_used": False,
    "leverage_activation_allowed": False,
    "paperbroker_activation_allowed": False,
    "runtime_publish_allowed": False,
    "config_write_allowed": False,
}

DEFAULT_CONFIG = {
    "minimum_observation_count": 500,
    "minimum_symbol_count": 6,
    "minimum_timeframe_count": 3,
    "minimum_state_count": 3,
    "minimum_positive_observation_share_percent": 50.0,
    "minimum_exit_quality_pass_share_percent": 55.0,
    "minimum_stability_pass_share_percent": 60.0,
    "minimum_readback_match_percent": 100.0,
    "maximum_reconciliation_diff_count": 0,
    "maximum_order_violation_count": 0,
    "minimum_contract_field_count": 28,
    "minimum_safety_rule_count": 16,
    "max_single_trade_risk_percent": 0.25,
    "max_daily_risk_percent": 1.00,
    "max_symbol_exposure_percent": 8.00,
    "max_total_exposure_percent": 20.00,
    "max_open_shadow_orders": 5,
    "min_observation_outcome_score": 0.0,
}


@dataclass(frozen=True)
class ControlledPaperOrderContractField:
    field_name: str
    field_type: str
    required: bool
    frozen: bool
    source: str
    validation_rule: str
    execution_permission: str


@dataclass(frozen=True)
class ControlledPaperOrderSafetyRule:
    rule_name: str
    rule_value: str
    severity: str
    frozen: bool
    detail: str


@dataclass(frozen=True)
class EligibleObservationRecord:
    eligibility_id: str
    observation_id: str
    shadow_dry_run_id: str
    symbol: str
    timeframe: str
    market_state: str
    rule_family: str
    observation_outcome_score: float
    virtual_r_multiple: float
    exit_quality_passed: bool
    stability_passed: bool
    eligible_for_order_dry_construction: bool
    eligibility_reason: str
    paper_order_candidate_created: bool
    paper_order_request_created: bool
    paper_order_fill_created: bool
    real_order_request_created: bool


@dataclass(frozen=True)
class ContractReviewGate:
    gate_name: str
    passed: bool
    observed_value: float
    required_value: float
    severity: str
    detail: str


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None:
            return default
        out = float(value)
        if math.isnan(out) or math.isinf(out):
            return default
        return out
    except Exception:
        return default


def _safe_int(value: Any, default: int = 0) -> int:
    try:
        return int(float(value))
    except Exception:
        return default


def _safe_str(value: Any, default: str = "UNKNOWN") -> str:
    if value is None:
        return default
    out = str(value).strip()
    return out if out else default


def _safe_bool(value: Any, default: bool = False) -> bool:
    text = str(value).strip().lower()
    if text in {"true", "1", "yes", "ready", "passed", "pass", "approved"}:
        return True
    if text in {"false", "0", "no", "blocked", "failed", "fail", "rejected"}:
        return False
    return default


def _read_csv(path: Path) -> List[Dict[str, Any]]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8", newline="", errors="ignore") as handle:
        return list(csv.DictReader(handle))


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _write_csv(path: Path, rows: List[Dict[str, Any]]) -> None:
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def _write_json(path: Path, data: Dict[str, Any]) -> None:
    path.write_text(json.dumps(data, indent=2, sort_keys=True), encoding="utf-8")


def build_contract_fields() -> List[ControlledPaperOrderContractField]:
    specs = [
        ("paper_order_candidate_id", "string", "generated_next_step", "non_empty", "NO_SUBMIT"),
        ("source_observation_id", "string", "controlled_shadow_observation_records.csv", "must_exist", "NO_SUBMIT"),
        ("source_shadow_dry_run_id", "string", "controlled_shadow_observation_records.csv", "must_exist", "NO_SUBMIT"),
        ("symbol", "string", "controlled_shadow_observation_records.csv", "allowed_symbol", "NO_SUBMIT"),
        ("timeframe", "string", "controlled_shadow_observation_records.csv", "allowed_timeframe", "NO_SUBMIT"),
        ("market_state", "string", "controlled_shadow_observation_records.csv", "allowed_state", "NO_SUBMIT"),
        ("rule_family", "string", "controlled_shadow_observation_records.csv", "allowed_rule_family", "NO_SUBMIT"),
        ("side", "string", "derived_next_step", "BUY_OR_SELL_REVIEW_ONLY", "NO_SUBMIT"),
        ("order_type", "string", "contract", "LIMIT_OR_MARKET_SIM_ONLY", "NO_SUBMIT"),
        ("quantity", "float", "risk_sizing_next_step", "positive_and_capped", "NO_SUBMIT"),
        ("notional_usd", "float", "risk_sizing_next_step", "within_safety_envelope", "NO_SUBMIT"),
        ("entry_price_proxy", "float", "paper_price_proxy_next_step", "positive", "NO_SUBMIT"),
        ("stop_loss_proxy", "float", "risk_sizing_next_step", "loss_capped", "NO_SUBMIT"),
        ("take_profit_proxy", "float", "exit_plan_next_step", "reward_defined", "NO_SUBMIT"),
        ("max_single_trade_risk_percent", "float", "safety_envelope", "lte_cap", "LOCKED"),
        ("max_daily_risk_percent", "float", "safety_envelope", "lte_cap", "LOCKED"),
        ("max_symbol_exposure_percent", "float", "safety_envelope", "lte_cap", "LOCKED"),
        ("max_total_exposure_percent", "float", "safety_envelope", "lte_cap", "LOCKED"),
        ("risk_engine_approval_required", "bool", "safety_envelope", "must_be_true", "LOCKED"),
        ("capital_allocator_approval_required", "bool", "safety_envelope", "must_be_true", "LOCKED"),
        ("exit_plan_required", "bool", "safety_envelope", "must_be_true", "LOCKED"),
        ("drawdown_kill_switch_required", "bool", "safety_envelope", "must_be_true", "LOCKED"),
        ("loss_streak_throttle_required", "bool", "safety_envelope", "must_be_true", "LOCKED"),
        ("paper_order_request_created", "bool", "constant_false_this_step", "must_be_false", "FORBIDDEN"),
        ("paper_order_submitted", "bool", "constant_false_this_step", "must_be_false", "FORBIDDEN"),
        ("paper_order_fill_created", "bool", "constant_false_this_step", "must_be_false", "FORBIDDEN"),
        ("real_order_request_created", "bool", "constant_false_this_step", "must_be_false", "FORBIDDEN"),
        ("runtime_publish_allowed", "bool", "constant_false_this_step", "must_be_false", "FORBIDDEN"),
        ("config_write_allowed", "bool", "constant_false_this_step", "must_be_false", "FORBIDDEN"),
        ("risk_final_authority", "bool", "constant_true", "must_be_true", "LOCKED"),
    ]
    return [
        ControlledPaperOrderContractField(
            field_name=name,
            field_type=typ,
            required=True,
            frozen=True,
            source=source,
            validation_rule=rule,
            execution_permission=permission,
        )
        for name, typ, source, rule, permission in specs
    ]


def build_safety_rules(config: Dict[str, float]) -> List[ControlledPaperOrderSafetyRule]:
    rules = [
        ("MAX_SINGLE_TRADE_RISK_PERCENT", str(config["max_single_trade_risk_percent"]), "CRITICAL", "Single order risk must not exceed cap."),
        ("MAX_DAILY_RISK_PERCENT", str(config["max_daily_risk_percent"]), "CRITICAL", "Daily aggregate paper risk must not exceed cap."),
        ("MAX_SYMBOL_EXPOSURE_PERCENT", str(config["max_symbol_exposure_percent"]), "CRITICAL", "Symbol exposure must be capped."),
        ("MAX_TOTAL_EXPOSURE_PERCENT", str(config["max_total_exposure_percent"]), "CRITICAL", "Total exposure must be capped."),
        ("MAX_OPEN_SHADOW_ORDERS", str(int(config["max_open_shadow_orders"])), "CRITICAL", "Open paper order count must be capped."),
        ("RISK_ENGINE_FINAL_AUTHORITY", "True", "CRITICAL", "Risk engine remains final authority."),
        ("CAPITAL_ALLOCATOR_REQUIRED", "True", "CRITICAL", "Capital allocator approval is mandatory."),
        ("EXIT_PLAN_REQUIRED_BEFORE_ORDER", "True", "CRITICAL", "Every dry order needs an exit plan."),
        ("STOP_LOSS_REQUIRED", "True", "CRITICAL", "Every dry order needs stop loss proxy."),
        ("TAKE_PROFIT_OR_TRAILING_REQUIRED", "True", "HIGH", "Reward/exit path must be defined."),
        ("DRAWDOWN_KILL_SWITCH_REQUIRED", "True", "CRITICAL", "Drawdown kill switch required."),
        ("LOSS_STREAK_THROTTLE_REQUIRED", "True", "HIGH", "Loss streak throttle required."),
        ("NO_MARKET_CLOSE_ORDER_THIS_STEP", "True", "CRITICAL", "No close order creation in contract review."),
        ("NO_PAPER_ORDER_REQUEST_THIS_STEP", "True", "CRITICAL", "No order request creation in contract review."),
        ("NO_PAPER_FILL_THIS_STEP", "True", "CRITICAL", "No fill creation in contract review."),
        ("NO_REAL_ORDER_THIS_STEP", "True", "CRITICAL", "No real order creation."),
        ("NO_RUNTIME_PUBLISH_THIS_STEP", "True", "CRITICAL", "No runtime publish."),
        ("NO_CONFIG_WRITE_THIS_STEP", "True", "CRITICAL", "No config write."),
    ]
    return [ControlledPaperOrderSafetyRule(name, value, severity, True, detail) for name, value, severity, detail in rules]


def load_observation_records(observation_dir: Path) -> List[Dict[str, Any]]:
    rows = _read_csv(observation_dir / "controlled_shadow_observation_records.csv")
    rows.sort(key=lambda row: (
        -_safe_float(row.get("observation_outcome_score"), 0.0),
        -_safe_float(row.get("virtual_r_multiple"), 0.0),
        _safe_str(row.get("symbol")),
        _safe_str(row.get("timeframe")),
        _safe_str(row.get("market_state")),
    ))
    return rows


def build_eligibility_records(rows: List[Dict[str, Any]], config: Dict[str, float]) -> List[EligibleObservationRecord]:
    out: List[EligibleObservationRecord] = []
    for idx, row in enumerate(rows, start=1):
        score = _safe_float(row.get("observation_outcome_score"), 0.0)
        exit_ok = _safe_bool(row.get("exit_quality_passed"), False)
        stable = _safe_bool(row.get("stability_passed"), False)
        no_order_clean = (
            not _safe_bool(row.get("paper_order_request_created"), False)
            and not _safe_bool(row.get("paper_order_fill_created"), False)
            and not _safe_bool(row.get("real_order_request_created"), False)
        )
        eligible = score >= config["min_observation_outcome_score"] and exit_ok and stable and no_order_clean
        reason = "ELIGIBLE_FOR_NEXT_DRY_CONSTRUCTION_REVIEW" if eligible else "HELD_BY_OBSERVATION_OR_SAFETY_FILTER"
        out.append(EligibleObservationRecord(
            eligibility_id=f"ORDER-CONTRACT-ELIG-R13-26-{idx:07d}",
            observation_id=_safe_str(row.get("observation_id"), f"OBS-{idx:07d}"),
            shadow_dry_run_id=_safe_str(row.get("shadow_dry_run_id")),
            symbol=_safe_str(row.get("symbol")),
            timeframe=_safe_str(row.get("timeframe")),
            market_state=_safe_str(row.get("market_state")),
            rule_family=_safe_str(row.get("rule_family")),
            observation_outcome_score=round(score, 10),
            virtual_r_multiple=round(_safe_float(row.get("virtual_r_multiple"), 0.0), 10),
            exit_quality_passed=exit_ok,
            stability_passed=stable,
            eligible_for_order_dry_construction=eligible,
            eligibility_reason=reason,
            paper_order_candidate_created=False,
            paper_order_request_created=False,
            paper_order_fill_created=False,
            real_order_request_created=False,
        ))
    return out


def _counts(records: List[EligibleObservationRecord], attr: str) -> Dict[str, int]:
    out: Dict[str, int] = {}
    for row in records:
        value = getattr(row, attr)
        out[value] = out.get(value, 0) + 1
    return out


def build_gates(
    observation_report: Dict[str, Any],
    observations: List[Dict[str, Any]],
    eligibility: List[EligibleObservationRecord],
    contract_fields: List[ControlledPaperOrderContractField],
    safety_rules: List[ControlledPaperOrderSafetyRule],
    config: Dict[str, float],
) -> List[ContractReviewGate]:
    eligible_count = sum(1 for row in eligibility if row.eligible_for_order_dry_construction)
    eligible_share = eligible_count / max(len(eligibility), 1) * 100.0
    order_violation_count = sum(1 for row in eligibility if row.paper_order_candidate_created or row.paper_order_request_created or row.paper_order_fill_created or row.real_order_request_created)
    return [
        ContractReviewGate("SOURCE_OBSERVATION_APPROVED", _safe_str(observation_report.get("controlled_paperbroker_shadow_observation_mega_decision")) == "CONTROLLED_PAPERBROKER_SHADOW_OBSERVATION_MEGA_READY_FOR_PAPERBROKER_CONTROLLED_PAPER_ORDER_CONTRACT_REVIEW", 1.0 if _safe_str(observation_report.get("controlled_paperbroker_shadow_observation_mega_decision")) == "CONTROLLED_PAPERBROKER_SHADOW_OBSERVATION_MEGA_READY_FOR_PAPERBROKER_CONTROLLED_PAPER_ORDER_CONTRACT_REVIEW" else 0.0, 1.0, "CRITICAL", "Source observation must be approved."),
        ContractReviewGate("OBSERVATION_COUNT", len(observations) >= config["minimum_observation_count"], float(len(observations)), float(config["minimum_observation_count"]), "CRITICAL", "Observation count must be enough."),
        ContractReviewGate("SYMBOL_COUNT", _safe_int(observation_report.get("candidate_symbol_count")) >= config["minimum_symbol_count"], float(_safe_int(observation_report.get("candidate_symbol_count"))), float(config["minimum_symbol_count"]), "HIGH", "Symbols must remain diversified."),
        ContractReviewGate("TIMEFRAME_COUNT", _safe_int(observation_report.get("candidate_timeframe_count")) >= config["minimum_timeframe_count"], float(_safe_int(observation_report.get("candidate_timeframe_count"))), float(config["minimum_timeframe_count"]), "HIGH", "Timeframes must remain diversified."),
        ContractReviewGate("STATE_COUNT", _safe_int(observation_report.get("candidate_state_count")) >= config["minimum_state_count"], float(_safe_int(observation_report.get("candidate_state_count"))), float(config["minimum_state_count"]), "HIGH", "States must remain diversified."),
        ContractReviewGate("POSITIVE_OBSERVATION_SHARE", _safe_float(observation_report.get("positive_observation_share_percent")) >= config["minimum_positive_observation_share_percent"], _safe_float(observation_report.get("positive_observation_share_percent")), float(config["minimum_positive_observation_share_percent"]), "HIGH", "Positive observation share must be sufficient."),
        ContractReviewGate("EXIT_QUALITY_PASS_SHARE", _safe_float(observation_report.get("exit_quality_pass_share_percent")) >= config["minimum_exit_quality_pass_share_percent"], _safe_float(observation_report.get("exit_quality_pass_share_percent")), float(config["minimum_exit_quality_pass_share_percent"]), "HIGH", "Exit quality pass share must be sufficient."),
        ContractReviewGate("STABILITY_PASS_SHARE", _safe_float(observation_report.get("stability_pass_share_percent")) >= config["minimum_stability_pass_share_percent"], _safe_float(observation_report.get("stability_pass_share_percent")), float(config["minimum_stability_pass_share_percent"]), "HIGH", "Stability pass share must be sufficient."),
        ContractReviewGate("OBSERVATION_READBACK_MATCH", _safe_float(observation_report.get("observation_readback_match_percent")) >= config["minimum_readback_match_percent"], _safe_float(observation_report.get("observation_readback_match_percent")), float(config["minimum_readback_match_percent"]), "CRITICAL", "Observation readback must match."),
        ContractReviewGate("OBSERVATION_RECONCILIATION_DIFF", _safe_int(observation_report.get("observation_reconciliation_diff_count")) <= config["maximum_reconciliation_diff_count"], float(_safe_int(observation_report.get("observation_reconciliation_diff_count"))), float(config["maximum_reconciliation_diff_count"]), "CRITICAL", "Observation reconciliation diff must be zero."),
        ContractReviewGate("SOURCE_ORDER_VIOLATION_COUNT", _safe_int(observation_report.get("order_violation_count")) <= config["maximum_order_violation_count"], float(_safe_int(observation_report.get("order_violation_count"))), float(config["maximum_order_violation_count"]), "CRITICAL", "Source must have zero order violations."),
        ContractReviewGate("CONTRACT_FIELD_COUNT", len(contract_fields) >= config["minimum_contract_field_count"], float(len(contract_fields)), float(config["minimum_contract_field_count"]), "CRITICAL", "Contract must include enough fields."),
        ContractReviewGate("SAFETY_RULE_COUNT", len(safety_rules) >= config["minimum_safety_rule_count"], float(len(safety_rules)), float(config["minimum_safety_rule_count"]), "CRITICAL", "Safety envelope must include enough rules."),
        ContractReviewGate("ELIGIBLE_OBSERVATION_COUNT", eligible_count > 0, float(eligible_count), 1.0, "HIGH", "At least one observation must be eligible for next dry construction review."),
        ContractReviewGate("ELIGIBLE_OBSERVATION_SHARE", eligible_share >= 25.0, round(eligible_share, 10), 25.0, "HIGH", "Eligible observation share must not be too thin."),
        ContractReviewGate("NO_ORDER_OBJECTS_CREATED", order_violation_count == 0, float(order_violation_count), 0.0, "CRITICAL", "This step must not create order objects."),
        ContractReviewGate("NO_RUNTIME_PUBLISH", not _safe_bool(observation_report.get("runtime_publish_allowed"), False), 1.0, 1.0, "CRITICAL", "Runtime publish must remain disabled."),
        ContractReviewGate("NO_CONFIG_WRITE", not _safe_bool(observation_report.get("config_write_allowed"), False), 1.0, 1.0, "CRITICAL", "Config write must remain disabled."),
    ]


def run_paperbroker_controlled_order_contract_review_mega(
    observation_dir: Path | str = DEFAULT_OBSERVATION_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
    config: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    observation_dir = Path(observation_dir)
    output_dir = Path(output_dir)
    if output_dir.exists() and overwrite:
        for child in output_dir.iterdir():
            if child.is_file():
                child.unlink()
    output_dir.mkdir(parents=True, exist_ok=True)

    cfg = dict(DEFAULT_CONFIG)
    if config:
        for key, value in config.items():
            if key in cfg:
                cfg[key] = _safe_float(value, cfg[key])

    observation_report = _read_json(observation_dir / "controlled_paperbroker_shadow_observation_mega_report.json")
    observation_rows = load_observation_records(observation_dir)
    contract_fields = build_contract_fields()
    safety_rules = build_safety_rules(cfg)
    eligibility = build_eligibility_records(observation_rows, cfg)
    gates = build_gates(observation_report, observation_rows, eligibility, contract_fields, safety_rules, cfg)

    _write_csv(output_dir / "paper_order_contract_fields.csv", [asdict(row) for row in contract_fields])
    _write_csv(output_dir / "paper_order_safety_envelope_rules.csv", [asdict(row) for row in safety_rules])
    _write_csv(output_dir / "paper_order_eligible_observation_set.csv", [asdict(row) for row in eligibility])
    _write_csv(output_dir / "paper_order_contract_review_gates.csv", [asdict(row) for row in gates])

    eligible_count = sum(1 for row in eligibility if row.eligible_for_order_dry_construction)
    scores = [row.observation_outcome_score for row in eligibility]
    critical_fail_count = sum(1 for gate in gates if not gate.passed and gate.severity == "CRITICAL")
    high_fail_count = sum(1 for gate in gates if not gate.passed and gate.severity == "HIGH")
    order_violation_count = sum(1 for row in eligibility if row.paper_order_candidate_created or row.paper_order_request_created or row.paper_order_fill_created or row.real_order_request_created)

    blockers: List[str] = []
    if critical_fail_count > 0:
        blockers.append("CRITICAL_CONTRACT_REVIEW_GATE_FAILURES_PRESENT")
    if high_fail_count > 0:
        blockers.append("HIGH_CONTRACT_REVIEW_GATE_FAILURES_PRESENT")
    if not observation_report:
        blockers.append("SOURCE_OBSERVATION_REPORT_MISSING")
    if not observation_rows:
        blockers.append("SOURCE_OBSERVATION_RECORDS_MISSING")

    passed = not blockers
    report = {
        "paperbroker_controlled_order_contract_review_mega_status": STATUS_COMPLETED,
        "paperbroker_controlled_order_contract_review_mega_decision": DECISION_READY if passed else DECISION_HELD,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "source_observation_report_loaded": bool(observation_report),
        "source_observation_decision": observation_report.get("controlled_paperbroker_shadow_observation_mega_decision"),
        "source_observation_count": len(observation_rows),
        "candidate_symbol_count": _safe_int(observation_report.get("candidate_symbol_count")),
        "candidate_timeframe_count": _safe_int(observation_report.get("candidate_timeframe_count")),
        "candidate_state_count": _safe_int(observation_report.get("candidate_state_count")),
        "source_positive_observation_share_percent": _safe_float(observation_report.get("positive_observation_share_percent")),
        "source_exit_quality_pass_share_percent": _safe_float(observation_report.get("exit_quality_pass_share_percent")),
        "source_stability_pass_share_percent": _safe_float(observation_report.get("stability_pass_share_percent")),
        "contract_field_count": len(contract_fields),
        "safety_rule_count": len(safety_rules),
        "eligible_observation_count": eligible_count,
        "eligible_observation_share_percent": round(eligible_count / max(len(eligibility), 1) * 100.0, 10),
        "avg_eligible_observation_score": round(mean([row.observation_outcome_score for row in eligibility if row.eligible_for_order_dry_construction]), 10) if eligible_count else 0.0,
        "avg_observation_score": round(mean(scores), 10) if scores else 0.0,
        "median_observation_score": round(median(scores), 10) if scores else 0.0,
        "observation_score_std": round(pstdev(scores), 10) if len(scores) > 1 else 0.0,
        "max_single_trade_risk_percent": cfg["max_single_trade_risk_percent"],
        "max_daily_risk_percent": cfg["max_daily_risk_percent"],
        "max_symbol_exposure_percent": cfg["max_symbol_exposure_percent"],
        "max_total_exposure_percent": cfg["max_total_exposure_percent"],
        "max_open_shadow_orders": int(cfg["max_open_shadow_orders"]),
        "contract_frozen": True,
        "safety_envelope_frozen": True,
        "no_execution_freeze_applied": True,
        "paper_order_contract_review_passed": passed,
        "critical_gate_fail_count": critical_fail_count,
        "high_gate_fail_count": high_fail_count,
        "order_violation_count": order_violation_count,
        **NO_EXECUTION_FLAGS,
        "no_execution_preserved": True,
        "risk_final_authority": True,
        "next_paper_order_dry_construction_no_submit_allowed": passed,
        "next_paper_order_submit_allowed": False,
        "next_paper_order_fill_allowed": False,
        "next_real_order_allowed": False,
        "blocker_summary": sorted(set(blockers)),
    }

    _write_json(output_dir / "paperbroker_controlled_order_contract_review_mega_report.json", report)

    if progress:
        for key in [
            "paperbroker_controlled_order_contract_review_mega_status",
            "paperbroker_controlled_order_contract_review_mega_decision",
            "version",
            "source_observation_decision",
            "source_observation_count",
            "candidate_symbol_count",
            "candidate_timeframe_count",
            "candidate_state_count",
            "contract_field_count",
            "safety_rule_count",
            "eligible_observation_count",
            "eligible_observation_share_percent",
            "avg_eligible_observation_score",
            "max_single_trade_risk_percent",
            "max_daily_risk_percent",
            "max_symbol_exposure_percent",
            "max_total_exposure_percent",
            "max_open_shadow_orders",
            "contract_frozen",
            "safety_envelope_frozen",
            "no_execution_freeze_applied",
            "paper_order_contract_review_passed",
            "critical_gate_fail_count",
            "high_gate_fail_count",
            "order_violation_count",
            "paper_order_candidate_created",
            "paper_order_request_created",
            "paper_order_fill_created",
            "real_order_request_created",
            "real_order_submitted",
            "live_trading_enabled",
            "runtime_publish_allowed",
            "config_write_allowed",
            "risk_final_authority",
            "next_paper_order_dry_construction_no_submit_allowed",
            "next_paper_order_submit_allowed",
            "next_paper_order_fill_allowed",
            "next_real_order_allowed",
            "blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")

    return report


def run_default_paperbroker_controlled_order_contract_review_mega(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_paperbroker_controlled_order_contract_review_mega(output_dir=output_dir, overwrite=overwrite, progress=progress)


def main() -> None:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--observation-dir", default=str(DEFAULT_OBSERVATION_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()

    run_paperbroker_controlled_order_contract_review_mega(
        observation_dir=Path(args.observation_dir),
        output_dir=Path(args.output_dir),
        overwrite=args.overwrite,
        progress=args.progress,
    )


if __name__ == "__main__":
    main()
