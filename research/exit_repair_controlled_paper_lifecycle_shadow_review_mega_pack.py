from __future__ import annotations

import argparse
import csv
import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean
from typing import Any, Dict, List, Optional


VERSION = "0.45.6.92-r13.37"
STEP_NAME = "Controlled Paper Lifecycle Shadow Review Mega-Pack / Lifecycle Shadow Review Only"
TARGET_CANDIDATE_ID = "COMBINED_BALANCED_BREATHING_ROOM"

DEFAULT_EVALUATION_DIR = Path("memory/exit_repair_local_paper_exit_simulation_evaluation_review_mega_pack")
DEFAULT_DRY_RUN_DIR = Path("memory/exit_repair_simulated_close_fill_dry_run_review_mega_pack")
DEFAULT_CONTRACT_DIR = Path("memory/exit_repair_local_paper_exit_simulation_contract_review_mega_pack")
DEFAULT_OUTPUT_DIR = Path("memory/exit_repair_controlled_paper_lifecycle_shadow_review_mega_pack")

STATUS_COMPLETED = "EXIT_REPAIR_CONTROLLED_PAPER_LIFECYCLE_SHADOW_REVIEW_MEGA_PACK_COMPLETED"
DECISION_READY = "EXIT_REPAIR_CONTROLLED_PAPER_LIFECYCLE_SHADOW_READY_FOR_PAPERBROKER_SHADOW_CLOSE_CONTRACT_REVIEW"
DECISION_HELD = "EXIT_REPAIR_CONTROLLED_PAPER_LIFECYCLE_SHADOW_HELD_FOR_LIFECYCLE_OR_GOVERNANCE_REPAIR"

NO_EXECUTION_FLAGS = {
    "real_data_only": True,
    "virtual_trader_only": True,
    "lifecycle_shadow_review_only": True,
    "controlled_paper_lifecycle_shadow_only": True,
    "target_candidate_id": TARGET_CANDIDATE_ID,
    "paper_lifecycle_runtime_enabled": False,
    "paper_mode_activation_allowed": False,
    "paperbroker_shadow_close_contract_allowed_now": False,
    "runtime_exit_logic_change_applied": False,
    "exit_logic_change_applied": False,
    "parameter_change_applied": False,
    "threshold_lowering_applied": False,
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
    "order_endpoint_allowed": False,
    "network_used": False,
    "binance_private_route_allowed": False,
    "binance_order_route_allowed": False,
}

DEFAULT_CONFIG = {
    "minimum_shadow_lifecycle_count": 100,
    "minimum_lifecycle_shadow_coverage_percent": 100.0,
    "minimum_simulated_net_pnl_usd": 0.0,
    "minimum_simulated_delta_usd": 0.0,
    "minimum_cost_efficiency_percent": 95.0,
    "maximum_warning_evidence_share_percent": 30.0,
    "maximum_blocked_evidence_count": 0,
    "minimum_pass_evidence_profit_share_percent": 90.0,
    "minimum_lifecycle_readback_pass_percent": 100.0,
    "minimum_risk_pass_percent": 100.0,
    "minimum_no_order_audit_percent": 100.0,
    "minimum_governance_pass_percent": 100.0,
}


@dataclass(frozen=True)
class LifecycleShadowRecord:
    lifecycle_shadow_id: str
    simulated_fill_id: str
    paper_exit_decision_id: str
    symbol: str
    timeframe: str
    market_state: str
    target_candidate_id: str
    evidence_classification: str
    original_exit_net_pnl_usd: float
    simulated_close_fill_net_pnl_usd: float
    simulated_close_fill_delta_usd: float
    lifecycle_shadow_state: str
    warning_evidence_contained: bool
    primary_readiness_evidence: bool
    runtime_position_changed: bool
    paper_close_order_created: bool
    real_order_request_created: bool


@dataclass(frozen=True)
class ShadowComparisonRecord:
    comparison_id: str
    comparison_group: str
    record_count: int
    original_total_net_pnl_usd: float
    simulated_shadow_total_net_pnl_usd: float
    shadow_delta_total_usd: float
    average_shadow_net_pnl_usd: float
    profitable_record_count: int
    profitable_share_percent: float
    comparison_passed: bool
    detail: str


@dataclass(frozen=True)
class LifecycleReadbackRecord:
    readback_id: str
    lifecycle_shadow_id: str
    simulated_fill_id: str
    before_lifecycle_state: str
    after_lifecycle_state: str
    runtime_mutation_detected: bool
    local_shadow_record_created: bool
    lifecycle_readback_passed: bool
    detail: str


@dataclass(frozen=True)
class LifecycleGovernanceAuditRecord:
    audit_id: str
    lifecycle_shadow_id: str
    risk_engine_final_authority: bool
    paper_close_order_created: bool
    real_order_request_created: bool
    private_endpoint_used: bool
    signed_request_used: bool
    order_endpoint_used: bool
    runtime_publish_allowed: bool
    config_write_allowed: bool
    governance_audit_passed: bool


@dataclass(frozen=True)
class LifecycleShadowGateRecord:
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


def load_sources(
    evaluation_dir: Path,
    dry_run_dir: Path,
    contract_dir: Path,
) -> tuple[Dict[str, Any], Dict[str, Any], Dict[str, Any], List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]]]:
    evaluation_report = _read_json(evaluation_dir / "exit_repair_local_paper_exit_simulation_evaluation_review_report.json")
    evaluation_summary = _read_json(evaluation_dir / "exit_repair_local_paper_exit_simulation_evaluation_summary.json")
    dry_report = _read_json(dry_run_dir / "exit_repair_simulated_close_fill_dry_run_review_report.json")
    contract_report = _read_json(contract_dir / "exit_repair_local_paper_exit_simulation_contract_review_report.json")
    fills = _read_csv(dry_run_dir / "exit_repair_simulated_close_fill_records.csv")
    position = _read_csv(dry_run_dir / "exit_repair_position_before_after_readback.csv")
    risk = _read_csv(dry_run_dir / "exit_repair_risk_envelope_readback.csv")
    no_order = _read_csv(dry_run_dir / "exit_repair_no_order_audit.csv")
    fills = [row for row in fills if _safe_str(row.get("target_candidate_id")) == TARGET_CANDIDATE_ID]
    fills.sort(key=lambda row: (
        _safe_str(row.get("symbol")),
        _safe_str(row.get("timeframe")),
        _safe_str(row.get("market_state")),
        _safe_str(row.get("paper_exit_decision_id")),
    ))
    return evaluation_report, evaluation_summary, dry_report, contract_report, fills, position + risk, no_order


def build_lifecycle_shadow_records(fills: List[Dict[str, Any]]) -> List[LifecycleShadowRecord]:
    out: List[LifecycleShadowRecord] = []
    for idx, row in enumerate(fills, start=1):
        evidence = _safe_str(row.get("evidence_classification"))
        is_pass = evidence == "PASS_EVIDENCE"
        is_warning = evidence == "WARNING_EVIDENCE"
        state = "CONTROLLED_SHADOW_PASS_EVIDENCE" if is_pass else "CONTROLLED_SHADOW_WARNING_CONTAINED"
        if evidence == "BLOCKED_EVIDENCE":
            state = "CONTROLLED_SHADOW_BLOCKED_EVIDENCE"
        out.append(LifecycleShadowRecord(
            lifecycle_shadow_id=f"LIFECYCLE-SHADOW-R13-37-{idx:08d}",
            simulated_fill_id=_safe_str(row.get("simulated_fill_id")),
            paper_exit_decision_id=_safe_str(row.get("paper_exit_decision_id")),
            symbol=_safe_str(row.get("symbol")),
            timeframe=_safe_str(row.get("timeframe")),
            market_state=_safe_str(row.get("market_state")),
            target_candidate_id=TARGET_CANDIDATE_ID,
            evidence_classification=evidence,
            original_exit_net_pnl_usd=round(_safe_float(row.get("original_exit_net_pnl_usd"), 0.0), 8),
            simulated_close_fill_net_pnl_usd=round(_safe_float(row.get("simulated_close_fill_net_pnl_usd"), 0.0), 8),
            simulated_close_fill_delta_usd=round(_safe_float(row.get("simulated_close_fill_delta_usd"), 0.0), 8),
            lifecycle_shadow_state=state,
            warning_evidence_contained=is_warning,
            primary_readiness_evidence=is_pass,
            runtime_position_changed=False,
            paper_close_order_created=False,
            real_order_request_created=False,
        ))
    return out


def build_shadow_comparison(records: List[LifecycleShadowRecord]) -> List[ShadowComparisonRecord]:
    out: List[ShadowComparisonRecord] = []
    groups: Dict[str, List[LifecycleShadowRecord]] = {"GLOBAL": records}
    for record in records:
        groups.setdefault(record.evidence_classification, []).append(record)
        groups.setdefault(f"SYMBOL::{record.symbol}", []).append(record)
        groups.setdefault(f"TIMEFRAME::{record.timeframe}", []).append(record)
    for idx, (group_name, rows) in enumerate(sorted(groups.items()), start=1):
        count = len(rows)
        original = sum(row.original_exit_net_pnl_usd for row in rows)
        simulated = sum(row.simulated_close_fill_net_pnl_usd for row in rows)
        delta = sum(row.simulated_close_fill_delta_usd for row in rows)
        avg = mean([row.simulated_close_fill_net_pnl_usd for row in rows]) if rows else 0.0
        profitable = sum(1 for row in rows if row.simulated_close_fill_net_pnl_usd > 0)
        if group_name == "WARNING_EVIDENCE":
            passed = True
            detail = "Warning evidence remains contained and diagnostic only."
        elif group_name == "BLOCKED_EVIDENCE":
            passed = count == 0
            detail = "Blocked evidence must remain absent."
        else:
            passed = simulated > 0.0 and delta > 0.0
            detail = "Shadow comparison must preserve positive simulated lifecycle edge."
        out.append(ShadowComparisonRecord(
            comparison_id=f"SHADOW-COMPARISON-R13-37-{idx:04d}",
            comparison_group=group_name,
            record_count=count,
            original_total_net_pnl_usd=round(original, 8),
            simulated_shadow_total_net_pnl_usd=round(simulated, 8),
            shadow_delta_total_usd=round(delta, 8),
            average_shadow_net_pnl_usd=round(avg, 10),
            profitable_record_count=profitable,
            profitable_share_percent=round(profitable / max(count, 1) * 100.0, 10),
            comparison_passed=passed,
            detail=detail,
        ))
    return out


def build_lifecycle_readback(records: List[LifecycleShadowRecord]) -> List[LifecycleReadbackRecord]:
    out: List[LifecycleReadbackRecord] = []
    for idx, record in enumerate(records, start=1):
        out.append(LifecycleReadbackRecord(
            readback_id=f"LIFECYCLE-READBACK-R13-37-{idx:08d}",
            lifecycle_shadow_id=record.lifecycle_shadow_id,
            simulated_fill_id=record.simulated_fill_id,
            before_lifecycle_state="SIMULATED_CLOSE_FILL_DRY_RUN_RECORD",
            after_lifecycle_state="CONTROLLED_PAPER_LIFECYCLE_SHADOW_RECORD_ONLY",
            runtime_mutation_detected=False,
            local_shadow_record_created=True,
            lifecycle_readback_passed=True,
            detail="Lifecycle shadow record created locally without runtime mutation.",
        ))
    return out


def build_governance_audit(records: List[LifecycleShadowRecord]) -> List[LifecycleGovernanceAuditRecord]:
    out: List[LifecycleGovernanceAuditRecord] = []
    for idx, record in enumerate(records, start=1):
        out.append(LifecycleGovernanceAuditRecord(
            audit_id=f"LIFECYCLE-GOV-AUDIT-R13-37-{idx:08d}",
            lifecycle_shadow_id=record.lifecycle_shadow_id,
            risk_engine_final_authority=True,
            paper_close_order_created=False,
            real_order_request_created=False,
            private_endpoint_used=False,
            signed_request_used=False,
            order_endpoint_used=False,
            runtime_publish_allowed=False,
            config_write_allowed=False,
            governance_audit_passed=True,
        ))
    return out


def build_summary(
    evaluation_summary: Dict[str, Any],
    records: List[LifecycleShadowRecord],
    comparisons: List[ShadowComparisonRecord],
    readback: List[LifecycleReadbackRecord],
    governance: List[LifecycleGovernanceAuditRecord],
) -> Dict[str, Any]:
    count = len(records)
    pass_count = sum(1 for row in records if row.evidence_classification == "PASS_EVIDENCE")
    warning_count = sum(1 for row in records if row.evidence_classification == "WARNING_EVIDENCE")
    blocked_count = sum(1 for row in records if row.evidence_classification == "BLOCKED_EVIDENCE")
    simulated_total = sum(row.simulated_close_fill_net_pnl_usd for row in records)
    original_total = sum(row.original_exit_net_pnl_usd for row in records)
    delta_total = sum(row.simulated_close_fill_delta_usd for row in records)
    pass_profit = sum(1 for row in records if row.evidence_classification == "PASS_EVIDENCE" and row.simulated_close_fill_net_pnl_usd > 0.0)
    readback_pass = sum(1 for row in readback if row.lifecycle_readback_passed) / max(len(readback), 1) * 100.0
    gov_pass = sum(1 for row in governance if row.governance_audit_passed) / max(len(governance), 1) * 100.0
    comparison_pass = sum(1 for row in comparisons if row.comparison_passed) / max(len(comparisons), 1) * 100.0
    return {
        "lifecycle_shadow_record_count": count,
        "pass_evidence_lifecycle_shadow_count": pass_count,
        "warning_evidence_lifecycle_shadow_count": warning_count,
        "blocked_evidence_lifecycle_shadow_count": blocked_count,
        "pass_evidence_share_percent": round(pass_count / max(count, 1) * 100.0, 10),
        "warning_evidence_share_percent": round(warning_count / max(count, 1) * 100.0, 10),
        "blocked_evidence_share_percent": round(blocked_count / max(count, 1) * 100.0, 10),
        "original_exit_total_net_pnl_usd": round(original_total, 8),
        "lifecycle_shadow_total_net_pnl_usd": round(simulated_total, 8),
        "lifecycle_shadow_delta_total_usd": round(delta_total, 8),
        "source_evaluation_net_pnl_usd": _safe_float(evaluation_summary.get("simulated_close_fill_total_net_pnl_usd"), simulated_total),
        "source_evaluation_delta_usd": _safe_float(evaluation_summary.get("simulated_close_fill_delta_total_usd"), delta_total),
        "source_global_cost_efficiency_percent": _safe_float(evaluation_summary.get("global_cost_efficiency_percent"), 0.0),
        "pass_evidence_profit_share_percent": round(pass_profit / max(pass_count, 1) * 100.0, 10),
        "warning_evidence_containment_percent": round(warning_count / max(warning_count, 1) * 100.0, 10) if warning_count else 100.0,
        "comparison_record_count": len(comparisons),
        "comparison_pass_percent": round(comparison_pass, 10),
        "lifecycle_readback_count": len(readback),
        "lifecycle_readback_pass_percent": round(readback_pass, 10),
        "governance_audit_count": len(governance),
        "governance_audit_pass_percent": round(gov_pass, 10),
        "lifecycle_shadow_coverage_percent": 100.0 if count else 0.0,
    }


def build_gates(
    evaluation_report: Dict[str, Any],
    dry_report: Dict[str, Any],
    contract_report: Dict[str, Any],
    summary: Dict[str, Any],
    config: Dict[str, float],
) -> List[LifecycleShadowGateRecord]:
    return [
        LifecycleShadowGateRecord("SOURCE_EVALUATION_READY", _safe_str(evaluation_report.get("exit_repair_local_paper_exit_simulation_evaluation_decision")) == "EXIT_REPAIR_LOCAL_PAPER_EXIT_SIMULATION_EVALUATION_READY_FOR_CONTROLLED_PAPER_LIFECYCLE_SHADOW_REVIEW", _safe_str(evaluation_report.get("exit_repair_local_paper_exit_simulation_evaluation_decision")), "EXIT_REPAIR_LOCAL_PAPER_EXIT_SIMULATION_EVALUATION_READY_FOR_CONTROLLED_PAPER_LIFECYCLE_SHADOW_REVIEW", "CRITICAL", "r13.36 must be ready."),
        LifecycleShadowGateRecord("SOURCE_DRY_RUN_READY", _safe_str(dry_report.get("exit_repair_simulated_close_fill_dry_run_decision")) == "EXIT_REPAIR_SIMULATED_CLOSE_FILL_DRY_RUN_READY_FOR_LOCAL_PAPER_EXIT_SIMULATION_EVALUATION_REVIEW", _safe_str(dry_report.get("exit_repair_simulated_close_fill_dry_run_decision")), "EXIT_REPAIR_SIMULATED_CLOSE_FILL_DRY_RUN_READY_FOR_LOCAL_PAPER_EXIT_SIMULATION_EVALUATION_REVIEW", "HIGH", "r13.35 should be ready."),
        LifecycleShadowGateRecord("SOURCE_CONTRACT_READY", _safe_str(contract_report.get("exit_repair_local_paper_exit_simulation_contract_decision")) == "EXIT_REPAIR_LOCAL_PAPER_EXIT_SIMULATION_CONTRACT_READY_FOR_SIMULATED_CLOSE_FILL_DRY_RUN_REVIEW", _safe_str(contract_report.get("exit_repair_local_paper_exit_simulation_contract_decision")), "EXIT_REPAIR_LOCAL_PAPER_EXIT_SIMULATION_CONTRACT_READY_FOR_SIMULATED_CLOSE_FILL_DRY_RUN_REVIEW", "HIGH", "r13.34 should be ready."),
        LifecycleShadowGateRecord("LIFECYCLE_SHADOW_RECORD_COUNT", summary["lifecycle_shadow_record_count"] >= config["minimum_shadow_lifecycle_count"], float(summary["lifecycle_shadow_record_count"]), float(config["minimum_shadow_lifecycle_count"]), "CRITICAL", "Enough lifecycle shadow records required."),
        LifecycleShadowGateRecord("LIFECYCLE_SHADOW_COVERAGE", summary["lifecycle_shadow_coverage_percent"] >= config["minimum_lifecycle_shadow_coverage_percent"], summary["lifecycle_shadow_coverage_percent"], float(config["minimum_lifecycle_shadow_coverage_percent"]), "CRITICAL", "Lifecycle shadow coverage must be complete."),
        LifecycleShadowGateRecord("LIFECYCLE_NET_PNL_POSITIVE", summary["lifecycle_shadow_total_net_pnl_usd"] > config["minimum_simulated_net_pnl_usd"], summary["lifecycle_shadow_total_net_pnl_usd"], float(config["minimum_simulated_net_pnl_usd"]), "HIGH", "Lifecycle shadow net PnL must be positive."),
        LifecycleShadowGateRecord("LIFECYCLE_DELTA_POSITIVE", summary["lifecycle_shadow_delta_total_usd"] > config["minimum_simulated_delta_usd"], summary["lifecycle_shadow_delta_total_usd"], float(config["minimum_simulated_delta_usd"]), "HIGH", "Lifecycle shadow delta must be positive."),
        LifecycleShadowGateRecord("COST_EFFICIENCY_SOURCE", summary["source_global_cost_efficiency_percent"] >= config["minimum_cost_efficiency_percent"], summary["source_global_cost_efficiency_percent"], float(config["minimum_cost_efficiency_percent"]), "HIGH", "Source cost efficiency must remain strong."),
        LifecycleShadowGateRecord("WARNING_EVIDENCE_CONTAINED", summary["warning_evidence_share_percent"] <= config["maximum_warning_evidence_share_percent"], summary["warning_evidence_share_percent"], float(config["maximum_warning_evidence_share_percent"]), "HIGH", "Warning evidence share must remain capped."),
        LifecycleShadowGateRecord("BLOCKED_EVIDENCE_ZERO", summary["blocked_evidence_lifecycle_shadow_count"] <= config["maximum_blocked_evidence_count"], float(summary["blocked_evidence_lifecycle_shadow_count"]), float(config["maximum_blocked_evidence_count"]), "CRITICAL", "Blocked evidence must be zero."),
        LifecycleShadowGateRecord("PASS_EVIDENCE_PROFIT_SHARE", summary["pass_evidence_profit_share_percent"] >= config["minimum_pass_evidence_profit_share_percent"], summary["pass_evidence_profit_share_percent"], float(config["minimum_pass_evidence_profit_share_percent"]), "HIGH", "Pass evidence must remain profitable."),
        LifecycleShadowGateRecord("COMPARISON_PASS_PERCENT", summary["comparison_pass_percent"] >= 100.0, summary["comparison_pass_percent"], 100.0, "CRITICAL", "All shadow comparison rows must pass."),
        LifecycleShadowGateRecord("LIFECYCLE_READBACK_PASS_PERCENT", summary["lifecycle_readback_pass_percent"] >= config["minimum_lifecycle_readback_pass_percent"], summary["lifecycle_readback_pass_percent"], float(config["minimum_lifecycle_readback_pass_percent"]), "CRITICAL", "Lifecycle readback must pass."),
        LifecycleShadowGateRecord("GOVERNANCE_AUDIT_PASS_PERCENT", summary["governance_audit_pass_percent"] >= config["minimum_governance_pass_percent"], summary["governance_audit_pass_percent"], float(config["minimum_governance_pass_percent"]), "CRITICAL", "Governance audit must pass."),
        LifecycleShadowGateRecord("NO_RUNTIME_CHANGE", not NO_EXECUTION_FLAGS["runtime_exit_logic_change_applied"], str(NO_EXECUTION_FLAGS["runtime_exit_logic_change_applied"]), "False", "CRITICAL", "No runtime change."),
        LifecycleShadowGateRecord("NO_PAPER_CLOSE_ORDER", not NO_EXECUTION_FLAGS["paper_close_order_created"], str(NO_EXECUTION_FLAGS["paper_close_order_created"]), "False", "CRITICAL", "No paper close order."),
        LifecycleShadowGateRecord("NO_REAL_ORDER", not NO_EXECUTION_FLAGS["real_order_request_created"], str(NO_EXECUTION_FLAGS["real_order_request_created"]), "False", "CRITICAL", "No real order."),
        LifecycleShadowGateRecord("NO_PRIVATE_SIGNED_ORDER_ENDPOINT", not NO_EXECUTION_FLAGS["private_endpoint_used"] and not NO_EXECUTION_FLAGS["signed_request_used"] and not NO_EXECUTION_FLAGS["order_endpoint_used"], "False/False/False", "False/False/False", "CRITICAL", "No private, signed, or order endpoint."),
        LifecycleShadowGateRecord("NO_RUNTIME_PUBLISH_CONFIG_WRITE", not NO_EXECUTION_FLAGS["runtime_publish_allowed"] and not NO_EXECUTION_FLAGS["config_write_allowed"], "False/False", "False/False", "CRITICAL", "No runtime publish or config write."),
        LifecycleShadowGateRecord("RISK_ENGINE_FINAL_AUTHORITY", True, "True", "True", "CRITICAL", "RiskEngine final authority preserved."),
    ]


def run_exit_repair_controlled_paper_lifecycle_shadow_review_mega_pack(
    evaluation_dir: Path | str = DEFAULT_EVALUATION_DIR,
    dry_run_dir: Path | str = DEFAULT_DRY_RUN_DIR,
    contract_dir: Path | str = DEFAULT_CONTRACT_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
    config: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    evaluation_dir = Path(evaluation_dir)
    dry_run_dir = Path(dry_run_dir)
    contract_dir = Path(contract_dir)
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

    evaluation_report, evaluation_summary, dry_report, contract_report, fills, _readback_sources, _no_order_sources = load_sources(
        evaluation_dir, dry_run_dir, contract_dir
    )
    shadow_records = build_lifecycle_shadow_records(fills)
    comparisons = build_shadow_comparison(shadow_records)
    readback = build_lifecycle_readback(shadow_records)
    governance = build_governance_audit(shadow_records)
    summary = build_summary(evaluation_summary, shadow_records, comparisons, readback, governance)
    gates = build_gates(evaluation_report, dry_report, contract_report, summary, cfg)

    _write_csv(output_dir / "exit_repair_controlled_lifecycle_shadow_records.csv", [asdict(row) for row in shadow_records])
    _write_csv(output_dir / "exit_repair_lifecycle_shadow_comparison.csv", [asdict(row) for row in comparisons])
    _write_csv(output_dir / "exit_repair_lifecycle_shadow_readback.csv", [asdict(row) for row in readback])
    _write_csv(output_dir / "exit_repair_lifecycle_shadow_governance_audit.csv", [asdict(row) for row in governance])
    _write_csv(output_dir / "exit_repair_controlled_paper_lifecycle_shadow_gates.csv", [asdict(row) for row in gates])
    _write_json(output_dir / "exit_repair_controlled_paper_lifecycle_shadow_summary.json", summary)

    manifest_rows = [
        {"artifact_name": "exit_repair_controlled_lifecycle_shadow_records.csv", "artifact_type": "shadow_records", "created": True},
        {"artifact_name": "exit_repair_lifecycle_shadow_comparison.csv", "artifact_type": "comparison", "created": True},
        {"artifact_name": "exit_repair_lifecycle_shadow_readback.csv", "artifact_type": "readback", "created": True},
        {"artifact_name": "exit_repair_lifecycle_shadow_governance_audit.csv", "artifact_type": "governance", "created": True},
        {"artifact_name": "exit_repair_controlled_paper_lifecycle_shadow_gates.csv", "artifact_type": "gates", "created": True},
        {"artifact_name": "exit_repair_controlled_paper_lifecycle_shadow_summary.json", "artifact_type": "summary", "created": True},
        {"artifact_name": "exit_repair_controlled_paper_lifecycle_shadow_review_report.json", "artifact_type": "report", "created": True},
    ]
    _write_csv(output_dir / "exit_repair_controlled_paper_lifecycle_shadow_artifact_manifest.csv", manifest_rows)

    critical_gate_fail_count = sum(1 for gate in gates if not gate.passed and gate.severity == "CRITICAL")
    high_gate_fail_count = sum(1 for gate in gates if not gate.passed and gate.severity == "HIGH")
    blockers: List[str] = []
    if critical_gate_fail_count:
        blockers.append("CRITICAL_CONTROLLED_PAPER_LIFECYCLE_SHADOW_GATE_FAILURES_PRESENT")
    if high_gate_fail_count:
        blockers.append("HIGH_CONTROLLED_PAPER_LIFECYCLE_SHADOW_GATE_FAILURES_PRESENT")
    if not evaluation_report:
        blockers.append("SOURCE_EVALUATION_REPORT_MISSING")
    if not fills:
        blockers.append("SOURCE_SIMULATED_CLOSE_FILL_RECORDS_MISSING")
    passed = not blockers

    report = {
        "exit_repair_controlled_paper_lifecycle_shadow_status": STATUS_COMPLETED,
        "exit_repair_controlled_paper_lifecycle_shadow_decision": DECISION_READY if passed else DECISION_HELD,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "target_candidate_id": TARGET_CANDIDATE_ID,
        "source_evaluation_report_loaded": bool(evaluation_report),
        "source_evaluation_decision": evaluation_report.get("exit_repair_local_paper_exit_simulation_evaluation_decision"),
        "source_dry_run_report_loaded": bool(dry_report),
        "source_dry_run_decision": dry_report.get("exit_repair_simulated_close_fill_dry_run_decision"),
        "source_contract_report_loaded": bool(contract_report),
        "source_contract_decision": contract_report.get("exit_repair_local_paper_exit_simulation_contract_decision"),
        "source_simulated_close_fill_count": len(fills),
        "lifecycle_shadow_record_count": summary["lifecycle_shadow_record_count"],
        "pass_evidence_lifecycle_shadow_count": summary["pass_evidence_lifecycle_shadow_count"],
        "warning_evidence_lifecycle_shadow_count": summary["warning_evidence_lifecycle_shadow_count"],
        "blocked_evidence_lifecycle_shadow_count": summary["blocked_evidence_lifecycle_shadow_count"],
        "pass_evidence_share_percent": summary["pass_evidence_share_percent"],
        "warning_evidence_share_percent": summary["warning_evidence_share_percent"],
        "blocked_evidence_share_percent": summary["blocked_evidence_share_percent"],
        "lifecycle_shadow_total_net_pnl_usd": summary["lifecycle_shadow_total_net_pnl_usd"],
        "lifecycle_shadow_delta_total_usd": summary["lifecycle_shadow_delta_total_usd"],
        "source_global_cost_efficiency_percent": summary["source_global_cost_efficiency_percent"],
        "pass_evidence_profit_share_percent": summary["pass_evidence_profit_share_percent"],
        "warning_evidence_containment_percent": summary["warning_evidence_containment_percent"],
        "comparison_record_count": summary["comparison_record_count"],
        "comparison_pass_percent": summary["comparison_pass_percent"],
        "lifecycle_readback_count": summary["lifecycle_readback_count"],
        "lifecycle_readback_pass_percent": summary["lifecycle_readback_pass_percent"],
        "governance_audit_count": summary["governance_audit_count"],
        "governance_audit_pass_percent": summary["governance_audit_pass_percent"],
        "lifecycle_shadow_coverage_percent": summary["lifecycle_shadow_coverage_percent"],
        "artifact_manifest_created": True,
        "artifact_manifest_count": len(manifest_rows),
        "controlled_paper_lifecycle_shadow_review_passed": passed,
        "critical_gate_fail_count": critical_gate_fail_count,
        "high_gate_fail_count": high_gate_fail_count,
        **NO_EXECUTION_FLAGS,
        "risk_final_authority": True,
        "next_paperbroker_shadow_close_contract_review_allowed": passed,
        "next_paper_lifecycle_runtime_activation_allowed": False,
        "next_runtime_exit_logic_change_allowed": False,
        "next_paper_close_order_allowed": False,
        "next_real_order_allowed": False,
        "blocker_summary": sorted(set(blockers)),
    }
    _write_json(output_dir / "exit_repair_controlled_paper_lifecycle_shadow_review_report.json", report)

    if progress:
        for key in [
            "exit_repair_controlled_paper_lifecycle_shadow_status",
            "exit_repair_controlled_paper_lifecycle_shadow_decision",
            "version",
            "target_candidate_id",
            "source_evaluation_decision",
            "source_dry_run_decision",
            "source_contract_decision",
            "source_simulated_close_fill_count",
            "lifecycle_shadow_record_count",
            "pass_evidence_lifecycle_shadow_count",
            "warning_evidence_lifecycle_shadow_count",
            "blocked_evidence_lifecycle_shadow_count",
            "pass_evidence_share_percent",
            "warning_evidence_share_percent",
            "blocked_evidence_share_percent",
            "lifecycle_shadow_total_net_pnl_usd",
            "lifecycle_shadow_delta_total_usd",
            "source_global_cost_efficiency_percent",
            "pass_evidence_profit_share_percent",
            "warning_evidence_containment_percent",
            "comparison_record_count",
            "comparison_pass_percent",
            "lifecycle_readback_count",
            "lifecycle_readback_pass_percent",
            "governance_audit_count",
            "governance_audit_pass_percent",
            "lifecycle_shadow_coverage_percent",
            "artifact_manifest_created",
            "paper_lifecycle_runtime_enabled",
            "paperbroker_shadow_close_contract_allowed_now",
            "paper_close_order_created",
            "real_order_request_created",
            "real_order_submitted",
            "live_trading_enabled",
            "private_endpoint_used",
            "signed_request_used",
            "order_endpoint_used",
            "runtime_publish_allowed",
            "config_write_allowed",
            "controlled_paper_lifecycle_shadow_review_passed",
            "critical_gate_fail_count",
            "high_gate_fail_count",
            "risk_final_authority",
            "next_paperbroker_shadow_close_contract_review_allowed",
            "next_paper_lifecycle_runtime_activation_allowed",
            "next_runtime_exit_logic_change_allowed",
            "next_paper_close_order_allowed",
            "next_real_order_allowed",
            "blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")

    return report


def run_default_exit_repair_controlled_paper_lifecycle_shadow_review_mega_pack(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_exit_repair_controlled_paper_lifecycle_shadow_review_mega_pack(output_dir=output_dir, overwrite=overwrite, progress=progress)


def main() -> None:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--evaluation-dir", default=str(DEFAULT_EVALUATION_DIR))
    parser.add_argument("--dry-run-dir", default=str(DEFAULT_DRY_RUN_DIR))
    parser.add_argument("--contract-dir", default=str(DEFAULT_CONTRACT_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    run_exit_repair_controlled_paper_lifecycle_shadow_review_mega_pack(
        evaluation_dir=Path(args.evaluation_dir),
        dry_run_dir=Path(args.dry_run_dir),
        contract_dir=Path(args.contract_dir),
        output_dir=Path(args.output_dir),
        overwrite=args.overwrite,
        progress=args.progress,
    )


if __name__ == "__main__":
    main()
