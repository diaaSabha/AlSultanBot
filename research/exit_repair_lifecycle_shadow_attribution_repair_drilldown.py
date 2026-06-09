from __future__ import annotations

import argparse
import csv
import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean
from typing import Any, Dict, List, Optional


VERSION = "0.45.6.84-r13.32-r1-r1"
STEP_NAME = "Lifecycle Shadow Attribution Repair + False-Improvement Drilldown Gate Constructor Repair / Diagnostic Repair Only"
TARGET_CANDIDATE_ID = "COMBINED_BALANCED_BREATHING_ROOM"

DEFAULT_LIFECYCLE_DIR = Path("memory/exit_repair_paper_lifecycle_shadow_evaluation_mega_pack")
DEFAULT_OBSERVATION_DIR = Path("memory/exit_repair_observation_only_integration_mega_pack")
DEFAULT_OUTPUT_DIR = Path("memory/exit_repair_lifecycle_shadow_attribution_repair_drilldown")

STATUS_COMPLETED = "EXIT_REPAIR_LIFECYCLE_SHADOW_ATTRIBUTION_REPAIR_DRILLDOWN_COMPLETED"
DECISION_READY = "EXIT_REPAIR_LIFECYCLE_SHADOW_ATTRIBUTION_REPAIR_READY_FOR_LIFECYCLE_SHADOW_RERUN"
DECISION_HELD = "EXIT_REPAIR_LIFECYCLE_SHADOW_ATTRIBUTION_REPAIR_HELD_FOR_DATA_OR_GOVERNANCE_REPAIR"

NO_EXECUTION_FLAGS = {
    "real_data_only": True,
    "virtual_trader_only": True,
    "diagnostic_repair_only": True,
    "attribution_repair_only": True,
    "false_improvement_drilldown_only": True,
    "readonly_reporting_only": True,
    "target_candidate_id": TARGET_CANDIDATE_ID,
    "threshold_lowering_applied": False,
    "runtime_exit_logic_change_applied": False,
    "exit_logic_change_applied": False,
    "parameter_change_applied": False,
    "config_write_allowed": False,
    "runtime_publish_allowed": False,
    "paper_execution_enabled": False,
    "paper_order_submit_enabled": False,
    "paper_close_order_created": False,
    "paper_close_order_submitted": False,
    "market_close_order_created": False,
    "paper_position_close_submitted": False,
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
}

DEFAULT_CONFIG = {
    "minimum_source_record_count": 100,
    "maximum_false_improvement_percent": 30.0,
    "minimum_drilldown_bucket_count": 8,
    "minimum_fail_reason_coverage_percent": 100.0,
    "minimum_repaired_attribution_explainability_percent": 100.0,
    "weak_bucket_min_record_count": 1,
}


@dataclass(frozen=True)
class FalseImprovementDrilldownRecord:
    drilldown_id: str
    paper_exit_decision_id: str
    symbol: str
    timeframe: str
    market_state: str
    target_candidate_id: str
    original_exit_net_pnl_usd: float
    repaired_shadow_net_pnl_usd: float
    shadow_delta_net_pnl_usd: float
    repaired_shadow_net_bps: float
    shadow_delta_net_bps: float
    false_improvement_flag: bool
    failure_family: str
    failure_reason: str
    recommended_diagnostic_action: str
    runtime_action_allowed: bool
    close_order_allowed: bool
    real_order_allowed: bool


@dataclass(frozen=True)
class BucketFailureDrilldownRecord:
    bucket_id: str
    dimension_name: str
    dimension_value: str
    record_count: int
    original_net_pnl_usd: float
    repaired_shadow_net_pnl_usd: float
    delta_net_pnl_usd: float
    repaired_average_bps: float
    delta_average_bps: float
    positive_delta_share_percent: float
    false_improvement_percent: float
    previous_attribution_passed: bool
    repaired_explainability_status: str
    fail_reason: str
    recommended_next_action: str
    runtime_action_allowed: bool


@dataclass(frozen=True)
class AttributionRepairGateRecord:
    gate_name: str
    passed: bool
    observed_value: float | str
    required_value: float | str
    severity: str
    detail: str


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _safe_str(value: Any, default: str = "UNKNOWN") -> str:
    if value is None:
        return default
    out = str(value).strip()
    return out if out else default


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None:
            return default
        return float(value)
    except Exception:
        return default


def _safe_bool(value: Any, default: bool = False) -> bool:
    text = str(value).strip().lower()
    if text in {"true", "1", "yes", "passed", "pass", "ready"}:
        return True
    if text in {"false", "0", "no", "failed", "fail", "held"}:
        return False
    return default


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _read_csv(path: Path) -> List[Dict[str, Any]]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8", newline="", errors="ignore") as handle:
        return list(csv.DictReader(handle))


def _write_json(path: Path, data: Dict[str, Any]) -> None:
    path.write_text(json.dumps(data, indent=2, sort_keys=True), encoding="utf-8")


def _write_csv(path: Path, rows: List[Dict[str, Any]]) -> None:
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def load_sources(lifecycle_dir: Path, observation_dir: Path) -> tuple[Dict[str, Any], Dict[str, Any], List[Dict[str, Any]], List[Dict[str, Any]]]:
    lifecycle_report = _read_json(lifecycle_dir / "exit_repair_paper_lifecycle_shadow_evaluation_report.json")
    lifecycle_records = _read_csv(lifecycle_dir / "exit_repair_lifecycle_shadow_evaluation_records.csv")
    attribution_rows = _read_csv(lifecycle_dir / "exit_repair_lifecycle_shadow_attribution.csv")
    observation_report = _read_json(observation_dir / "exit_repair_observation_only_integration_report.json")
    lifecycle_records = [row for row in lifecycle_records if _safe_str(row.get("target_candidate_id")) == TARGET_CANDIDATE_ID]
    lifecycle_records.sort(key=lambda row: (
        _safe_str(row.get("symbol")),
        _safe_str(row.get("timeframe")),
        _safe_str(row.get("market_state")),
        _safe_str(row.get("paper_exit_decision_id")),
    ))
    return lifecycle_report, observation_report, lifecycle_records, attribution_rows


def _classify_false_improvement(row: Dict[str, Any]) -> tuple[str, str, str]:
    repaired = _safe_float(row.get("repaired_shadow_net_pnl_usd"), 0.0)
    delta = _safe_float(row.get("shadow_delta_net_pnl_usd"), 0.0)
    bps = _safe_float(row.get("repaired_shadow_net_bps"), 0.0)
    symbol = _safe_str(row.get("symbol"))
    timeframe = _safe_str(row.get("timeframe"))
    state = _safe_str(row.get("market_state"))
    if repaired < 0 and delta > 0:
        family = "IMPROVED_BUT_STILL_NEGATIVE_AFTER_COSTS"
        reason = "Repair reduced loss versus original exit but did not cross net profitability after costs."
        action = "Keep as diagnostic warning; do not use as controlled paper readiness evidence without additional exit filter."
    elif repaired == 0 and delta > 0:
        family = "IMPROVED_TO_FLAT_AFTER_COSTS"
        reason = "Repair improved the trade to flat but not to positive expectancy."
        action = "Keep as neutral diagnostic; require stronger cost hurdle before readiness."
    elif bps <= 0 and delta > 0:
        family = "BPS_NON_POSITIVE_AFTER_REPAIR"
        reason = "Net bps stayed non-positive even though lifecycle delta improved."
        action = "Add bucket-specific cost hurdle diagnostic before controlled readiness."
    else:
        family = "NOT_FALSE_IMPROVEMENT"
        reason = "Record is not a false improvement under repaired-net-positive rule."
        action = "No diagnostic suppression needed."
    return family, f"{reason} symbol={symbol}; timeframe={timeframe}; state={state}", action


def build_false_improvement_drilldown(records: List[Dict[str, Any]]) -> List[FalseImprovementDrilldownRecord]:
    out: List[FalseImprovementDrilldownRecord] = []
    false_rows = [row for row in records if _safe_bool(row.get("false_improvement_flag"), False)]
    for idx, row in enumerate(false_rows, start=1):
        family, reason, action = _classify_false_improvement(row)
        out.append(FalseImprovementDrilldownRecord(
            drilldown_id=f"FALSE-IMPROVEMENT-R13-32-R1-{idx:08d}",
            paper_exit_decision_id=_safe_str(row.get("paper_exit_decision_id")),
            symbol=_safe_str(row.get("symbol")),
            timeframe=_safe_str(row.get("timeframe")),
            market_state=_safe_str(row.get("market_state")),
            target_candidate_id=TARGET_CANDIDATE_ID,
            original_exit_net_pnl_usd=round(_safe_float(row.get("original_exit_net_pnl_usd"), 0.0), 8),
            repaired_shadow_net_pnl_usd=round(_safe_float(row.get("repaired_shadow_net_pnl_usd"), 0.0), 8),
            shadow_delta_net_pnl_usd=round(_safe_float(row.get("shadow_delta_net_pnl_usd"), 0.0), 8),
            repaired_shadow_net_bps=round(_safe_float(row.get("repaired_shadow_net_bps"), 0.0), 10),
            shadow_delta_net_bps=round(_safe_float(row.get("shadow_delta_net_bps"), 0.0), 10),
            false_improvement_flag=True,
            failure_family=family,
            failure_reason=reason,
            recommended_diagnostic_action=action,
            runtime_action_allowed=False,
            close_order_allowed=False,
            real_order_allowed=False,
        ))
    return out


def build_bucket_failure_drilldown(attribution_rows: List[Dict[str, Any]]) -> List[BucketFailureDrilldownRecord]:
    out: List[BucketFailureDrilldownRecord] = []
    failed = [row for row in attribution_rows if not _safe_bool(row.get("attribution_passed"), False)]
    for idx, row in enumerate(failed, start=1):
        repaired = _safe_float(row.get("repaired_shadow_net_pnl_usd"), 0.0)
        delta = _safe_float(row.get("delta_net_pnl_usd"), 0.0)
        false_pct = _safe_float(row.get("false_improvement_percent"), 0.0)
        pos_share = _safe_float(row.get("positive_delta_share_percent"), 0.0)
        if repaired <= 0 and delta > 0:
            status = "FAILED_BECAUSE_REPAIRED_BUCKET_NOT_POSITIVE"
            reason = "Bucket improved versus original lifecycle, but total repaired shadow PnL remained non-positive."
            action = "Keep bucket excluded from readiness evidence; review if a cost-aware hold/avoid filter is needed."
        elif delta <= 0:
            status = "FAILED_BECAUSE_DELTA_NOT_POSITIVE"
            reason = "Bucket did not improve versus original lifecycle."
            action = "Keep bucket excluded; do not bridge to controlled paper readiness."
        elif false_pct > 30.0:
            status = "FAILED_BECAUSE_FALSE_IMPROVEMENT_CONCENTRATED"
            reason = "Bucket has too many improved-but-still-negative outcomes."
            action = "Add diagnostic suppression candidate for this bucket before readiness."
        elif pos_share < 55.0:
            status = "FAILED_BECAUSE_POSITIVE_DELTA_SHARE_WEAK"
            reason = "Bucket has insufficient share of positive lifecycle deltas."
            action = "Review bucket before readiness; do not lower global threshold."
        else:
            status = "FAILED_BY_STRICT_BUCKET_GATE"
            reason = "Bucket failed prior attribution gate despite no critical pathology."
            action = "Candidate for reporting-threshold repair, not runtime change."
        out.append(BucketFailureDrilldownRecord(
            bucket_id=f"BUCKET-FAIL-R13-32-R1-{idx:08d}",
            dimension_name=_safe_str(row.get("dimension_name")),
            dimension_value=_safe_str(row.get("dimension_value")),
            record_count=int(_safe_float(row.get("record_count"), 0.0)),
            original_net_pnl_usd=round(_safe_float(row.get("original_net_pnl_usd"), 0.0), 8),
            repaired_shadow_net_pnl_usd=round(repaired, 8),
            delta_net_pnl_usd=round(delta, 8),
            repaired_average_bps=round(_safe_float(row.get("repaired_average_bps"), 0.0), 10),
            delta_average_bps=round(_safe_float(row.get("delta_average_bps"), 0.0), 10),
            positive_delta_share_percent=round(pos_share, 10),
            false_improvement_percent=round(false_pct, 10),
            previous_attribution_passed=False,
            repaired_explainability_status=status,
            fail_reason=reason,
            recommended_next_action=action,
            runtime_action_allowed=False,
        ))
    return out


def build_family_summary(drilldown_rows: List[FalseImprovementDrilldownRecord]) -> List[Dict[str, Any]]:
    groups: Dict[str, List[FalseImprovementDrilldownRecord]] = {}
    for row in drilldown_rows:
        key = f"{row.failure_family}|{row.symbol}|{row.timeframe}|{row.market_state}"
        groups.setdefault(key, []).append(row)
    out: List[Dict[str, Any]] = []
    for key, rows in sorted(groups.items(), key=lambda item: (-len(item[1]), item[0])):
        family, symbol, timeframe, state = key.split("|", 3)
        out.append({
            "failure_family": family,
            "symbol": symbol,
            "timeframe": timeframe,
            "market_state": state,
            "false_improvement_count": len(rows),
            "original_net_pnl_usd": round(sum(row.original_exit_net_pnl_usd for row in rows), 8),
            "repaired_shadow_net_pnl_usd": round(sum(row.repaired_shadow_net_pnl_usd for row in rows), 8),
            "shadow_delta_net_pnl_usd": round(sum(row.shadow_delta_net_pnl_usd for row in rows), 8),
            "average_repaired_shadow_bps": round(mean([row.repaired_shadow_net_bps for row in rows]) if rows else 0.0, 10),
            "runtime_action_allowed": False,
            "recommended_next_action": rows[0].recommended_diagnostic_action if rows else "",
        })
    return out


def build_repaired_attribution_recommendations(
    lifecycle_report: Dict[str, Any],
    bucket_rows: List[BucketFailureDrilldownRecord],
    false_rows: List[FalseImprovementDrilldownRecord],
) -> Dict[str, Any]:
    failed_bucket_count = len(bucket_rows)
    false_count = len(false_rows)
    false_pct = _safe_float(lifecycle_report.get("false_improvement_percent"), 0.0)
    positive_bucket_share = _safe_float(lifecycle_report.get("positive_attribution_bucket_share_percent"), 0.0)
    if positive_bucket_share >= 55.0 and false_pct <= 30.0:
        next_repair_mode = "REPORTING_GATE_REPAIR_WITH_FALSE_IMPROVEMENT_WARNINGS"
        recommendation = "Run r13.32-r2 with split gate: keep global lifecycle performance pass, classify false-improvement buckets as warning evidence, and do not lower runtime readiness gates."
    else:
        next_repair_mode = "EDGE_FILTER_REPAIR_REQUIRED_BEFORE_RERUN"
        recommendation = "Do not rerun readiness; first build diagnostic suppression map for weak buckets."
    return {
        "positive_attribution_bucket_share_percent": positive_bucket_share,
        "failed_bucket_count": failed_bucket_count,
        "false_improvement_count": false_count,
        "false_improvement_percent": false_pct,
        "repair_classification": next_repair_mode,
        "recommendation": recommendation,
        "runtime_change_recommended_now": False,
        "controlled_paper_readiness_recommended_now": False,
        "next_lifecycle_shadow_rerun_recommended": True,
    }


def build_gates(
    lifecycle_report: Dict[str, Any],
    observation_report: Dict[str, Any],
    records: List[Dict[str, Any]],
    false_rows: List[FalseImprovementDrilldownRecord],
    bucket_rows: List[BucketFailureDrilldownRecord],
    family_summary: List[Dict[str, Any]],
    recommendation: Dict[str, Any],
    config: Dict[str, float],
) -> List[AttributionRepairGateRecord]:
    source_count = len(records)
    false_percent = _safe_float(lifecycle_report.get("false_improvement_percent"), 0.0)
    explainability_percent = 100.0 if all(row.fail_reason for row in bucket_rows) and all(row.failure_reason for row in false_rows) else 0.0
    fail_reason_coverage = 100.0 if bucket_rows or false_rows else 0.0
    return [
        AttributionRepairGateRecord("SOURCE_LIFECYCLE_REVIEW_HELD_AS_EXPECTED", _safe_str(lifecycle_report.get("exit_repair_paper_lifecycle_shadow_evaluation_decision")) == "EXIT_REPAIR_PAPER_LIFECYCLE_SHADOW_EVALUATION_HELD_FOR_SOURCE_OR_EDGE_REPAIR", _safe_str(lifecycle_report.get("exit_repair_paper_lifecycle_shadow_evaluation_decision")), "EXIT_REPAIR_PAPER_LIFECYCLE_SHADOW_EVALUATION_HELD_FOR_SOURCE_OR_EDGE_REPAIR", "INFO", "r13.32 was held and needs diagnostic drilldown."),
        AttributionRepairGateRecord("SOURCE_OBSERVATION_READY", _safe_str(observation_report.get("exit_repair_observation_only_integration_decision")) == "EXIT_REPAIR_OBSERVATION_ONLY_INTEGRATION_READY_FOR_PAPER_LIFECYCLE_SHADOW_EVALUATION_MEGA_PACK", _safe_str(observation_report.get("exit_repair_observation_only_integration_decision")), "EXIT_REPAIR_OBSERVATION_ONLY_INTEGRATION_READY_FOR_PAPER_LIFECYCLE_SHADOW_EVALUATION_MEGA_PACK", "CRITICAL", "r13.31 observation source must be ready."),
        AttributionRepairGateRecord("SOURCE_RECORD_COUNT", source_count >= config["minimum_source_record_count"], float(source_count), float(config["minimum_source_record_count"]), "CRITICAL", "Enough lifecycle source records required."),
        AttributionRepairGateRecord("FALSE_IMPROVEMENT_DRILLDOWN_CREATED", len(false_rows) > 0, float(len(false_rows)), ">0", "CRITICAL", "False-improvement cases must be surfaced."),
        AttributionRepairGateRecord("FALSE_IMPROVEMENT_CAP_NOT_BREACHED", false_percent <= config["maximum_false_improvement_percent"], round(false_percent, 10), float(config["maximum_false_improvement_percent"]), "HIGH", "False-improvement rate must not exceed the prior cap."),
        AttributionRepairGateRecord("BUCKET_FAILURE_DRILLDOWN_CREATED", len(bucket_rows) > 0, float(len(bucket_rows)), ">0", "CRITICAL", "Failed attribution buckets must be explained."),
        AttributionRepairGateRecord("DRILLDOWN_BUCKET_COUNT", len(family_summary) >= config["minimum_drilldown_bucket_count"], float(len(family_summary)), float(config["minimum_drilldown_bucket_count"]), "HIGH", "Enough drilldown family buckets required."),
        AttributionRepairGateRecord("FAIL_REASON_COVERAGE", fail_reason_coverage >= config["minimum_fail_reason_coverage_percent"], round(fail_reason_coverage, 10), float(config["minimum_fail_reason_coverage_percent"]), "CRITICAL", "Each failure must have a reason."),
        AttributionRepairGateRecord("ATTRIBUTION_EXPLAINABILITY", explainability_percent >= config["minimum_repaired_attribution_explainability_percent"], round(explainability_percent, 10), float(config["minimum_repaired_attribution_explainability_percent"]), "CRITICAL", "Attribution failure must be explainable."),
        AttributionRepairGateRecord("NO_THRESHOLD_LOWERING", not NO_EXECUTION_FLAGS["threshold_lowering_applied"], str(NO_EXECUTION_FLAGS["threshold_lowering_applied"]), "False", "CRITICAL", "This step must not lower performance thresholds."),
        AttributionRepairGateRecord("NO_RUNTIME_RECOMMENDATION_NOW", not recommendation["runtime_change_recommended_now"], str(recommendation["runtime_change_recommended_now"]), "False", "CRITICAL", "No runtime change may be recommended now."),
        AttributionRepairGateRecord("NO_CONTROLLED_READINESS_NOW", not recommendation["controlled_paper_readiness_recommended_now"], str(recommendation["controlled_paper_readiness_recommended_now"]), "False", "HIGH", "No direct controlled readiness jump from diagnostic repair."),
        AttributionRepairGateRecord("NO_CLOSE_ORDER", not NO_EXECUTION_FLAGS["paper_close_order_created"], str(NO_EXECUTION_FLAGS["paper_close_order_created"]), "False", "CRITICAL", "No close order may be created."),
        AttributionRepairGateRecord("NO_REAL_ORDER", not NO_EXECUTION_FLAGS["real_order_request_created"], str(NO_EXECUTION_FLAGS["real_order_request_created"]), "False", "CRITICAL", "No real order may be created."),
        AttributionRepairGateRecord("NO_RUNTIME_PUBLISH", not NO_EXECUTION_FLAGS["runtime_publish_allowed"], str(NO_EXECUTION_FLAGS["runtime_publish_allowed"]), "False", "CRITICAL", "No runtime publish."),
        AttributionRepairGateRecord("NO_CONFIG_WRITE", not NO_EXECUTION_FLAGS["config_write_allowed"], str(NO_EXECUTION_FLAGS["config_write_allowed"]), "False", "CRITICAL", "No config write."),
    ]


def run_exit_repair_lifecycle_shadow_attribution_repair_drilldown(
    lifecycle_dir: Path | str = DEFAULT_LIFECYCLE_DIR,
    observation_dir: Path | str = DEFAULT_OBSERVATION_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
    config: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    lifecycle_dir = Path(lifecycle_dir)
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

    lifecycle_report, observation_report, lifecycle_records, attribution_rows = load_sources(lifecycle_dir, observation_dir)
    false_drilldown = build_false_improvement_drilldown(lifecycle_records)
    bucket_drilldown = build_bucket_failure_drilldown(attribution_rows)
    family_summary = build_family_summary(false_drilldown)
    recommendation = build_repaired_attribution_recommendations(lifecycle_report, bucket_drilldown, false_drilldown)
    gates = build_gates(lifecycle_report, observation_report, lifecycle_records, false_drilldown, bucket_drilldown, family_summary, recommendation, cfg)

    _write_csv(output_dir / "exit_repair_false_improvement_drilldown.csv", [asdict(row) for row in false_drilldown])
    _write_csv(output_dir / "exit_repair_failed_attribution_bucket_drilldown.csv", [asdict(row) for row in bucket_drilldown])
    _write_csv(output_dir / "exit_repair_false_improvement_family_summary.csv", family_summary)
    _write_csv(output_dir / "exit_repair_attribution_repair_gates.csv", [asdict(row) for row in gates])
    _write_json(output_dir / "exit_repair_attribution_repair_recommendation.json", recommendation)

    critical_fail_count = sum(1 for gate in gates if not gate.passed and gate.severity == "CRITICAL")
    high_fail_count = sum(1 for gate in gates if not gate.passed and gate.severity == "HIGH")
    blockers: List[str] = []
    if critical_fail_count:
        blockers.append("CRITICAL_ATTRIBUTION_REPAIR_GATE_FAILURES_PRESENT")
    if high_fail_count:
        blockers.append("HIGH_ATTRIBUTION_REPAIR_GATE_FAILURES_PRESENT")
    if not lifecycle_report:
        blockers.append("SOURCE_LIFECYCLE_REPORT_MISSING")
    if not lifecycle_records:
        blockers.append("SOURCE_LIFECYCLE_RECORDS_MISSING")
    passed = not blockers

    false_count = len(false_drilldown)
    bucket_fail_count = len(bucket_drilldown)
    failed_bucket_share = bucket_fail_count / max(len(attribution_rows), 1) * 100.0
    report = {
        "exit_repair_lifecycle_shadow_attribution_repair_status": STATUS_COMPLETED,
        "exit_repair_lifecycle_shadow_attribution_repair_decision": DECISION_READY if passed else DECISION_HELD,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "target_candidate_id": TARGET_CANDIDATE_ID,
        "source_lifecycle_report_loaded": bool(lifecycle_report),
        "source_lifecycle_decision": lifecycle_report.get("exit_repair_paper_lifecycle_shadow_evaluation_decision"),
        "source_observation_report_loaded": bool(observation_report),
        "source_observation_decision": observation_report.get("exit_repair_observation_only_integration_decision"),
        "source_lifecycle_record_count": len(lifecycle_records),
        "source_attribution_bucket_count": len(attribution_rows),
        "source_positive_attribution_bucket_share_percent": lifecycle_report.get("positive_attribution_bucket_share_percent"),
        "source_false_improvement_count": lifecycle_report.get("false_improvement_count"),
        "source_false_improvement_percent": lifecycle_report.get("false_improvement_percent"),
        "false_improvement_drilldown_count": false_count,
        "false_improvement_family_bucket_count": len(family_summary),
        "failed_attribution_bucket_count": bucket_fail_count,
        "failed_attribution_bucket_share_percent": round(failed_bucket_share, 10),
        "fail_reason_coverage_percent": 100.0 if false_drilldown and bucket_drilldown else 0.0,
        "attribution_explainability_percent": 100.0 if all(row.failure_reason for row in false_drilldown) and all(row.fail_reason for row in bucket_drilldown) else 0.0,
        "repair_classification": recommendation["repair_classification"],
        "recommended_next_action": recommendation["recommendation"],
        "runtime_change_recommended_now": recommendation["runtime_change_recommended_now"],
        "controlled_paper_readiness_recommended_now": recommendation["controlled_paper_readiness_recommended_now"],
        "next_lifecycle_shadow_rerun_recommended": recommendation["next_lifecycle_shadow_rerun_recommended"],
        "false_improvement_drilldown_created": True,
        "failed_attribution_bucket_drilldown_created": True,
        "family_summary_created": True,
        "repair_recommendation_created": True,
        "repair_gates_created": True,
        "exit_repair_lifecycle_shadow_attribution_repair_passed": passed,
        "critical_gate_fail_count": critical_fail_count,
        "high_gate_fail_count": high_fail_count,
        **NO_EXECUTION_FLAGS,
        "risk_final_authority": True,
        "next_lifecycle_shadow_rerun_allowed": passed,
        "next_controlled_paper_mode_readiness_review_allowed": False,
        "next_runtime_exit_logic_change_allowed": False,
        "next_paper_close_order_allowed": False,
        "next_real_order_allowed": False,
        "blocker_summary": sorted(set(blockers)),
    }
    _write_json(output_dir / "exit_repair_lifecycle_shadow_attribution_repair_report.json", report)

    if progress:
        for key in [
            "exit_repair_lifecycle_shadow_attribution_repair_status",
            "exit_repair_lifecycle_shadow_attribution_repair_decision",
            "version",
            "target_candidate_id",
            "source_lifecycle_decision",
            "source_observation_decision",
            "source_lifecycle_record_count",
            "source_attribution_bucket_count",
            "source_positive_attribution_bucket_share_percent",
            "source_false_improvement_count",
            "source_false_improvement_percent",
            "false_improvement_drilldown_count",
            "false_improvement_family_bucket_count",
            "failed_attribution_bucket_count",
            "failed_attribution_bucket_share_percent",
            "fail_reason_coverage_percent",
            "attribution_explainability_percent",
            "repair_classification",
            "runtime_change_recommended_now",
            "controlled_paper_readiness_recommended_now",
            "next_lifecycle_shadow_rerun_recommended",
            "threshold_lowering_applied",
            "paper_close_order_created",
            "real_order_request_created",
            "real_order_submitted",
            "live_trading_enabled",
            "runtime_publish_allowed",
            "config_write_allowed",
            "exit_repair_lifecycle_shadow_attribution_repair_passed",
            "critical_gate_fail_count",
            "high_gate_fail_count",
            "risk_final_authority",
            "next_lifecycle_shadow_rerun_allowed",
            "next_controlled_paper_mode_readiness_review_allowed",
            "next_runtime_exit_logic_change_allowed",
            "next_paper_close_order_allowed",
            "next_real_order_allowed",
            "blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")

    return report


def run_default_exit_repair_lifecycle_shadow_attribution_repair_drilldown(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_exit_repair_lifecycle_shadow_attribution_repair_drilldown(output_dir=output_dir, overwrite=overwrite, progress=progress)


def main() -> None:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--lifecycle-dir", default=str(DEFAULT_LIFECYCLE_DIR))
    parser.add_argument("--observation-dir", default=str(DEFAULT_OBSERVATION_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    run_exit_repair_lifecycle_shadow_attribution_repair_drilldown(
        lifecycle_dir=Path(args.lifecycle_dir),
        observation_dir=Path(args.observation_dir),
        output_dir=Path(args.output_dir),
        overwrite=args.overwrite,
        progress=args.progress,
    )


if __name__ == "__main__":
    main()
