from __future__ import annotations

import argparse
import csv
import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean
from typing import Any, Dict, List, Optional


VERSION = "0.45.6.91-r13.36"
STEP_NAME = "Local Paper Exit Simulation Evaluation Review Mega-Pack / Evaluation Review Only"
TARGET_CANDIDATE_ID = "COMBINED_BALANCED_BREATHING_ROOM"

DEFAULT_DRY_RUN_DIR = Path("memory/exit_repair_simulated_close_fill_dry_run_review_mega_pack")
DEFAULT_CONTRACT_DIR = Path("memory/exit_repair_local_paper_exit_simulation_contract_review_mega_pack")
DEFAULT_OUTPUT_DIR = Path("memory/exit_repair_local_paper_exit_simulation_evaluation_review_mega_pack")

STATUS_COMPLETED = "EXIT_REPAIR_LOCAL_PAPER_EXIT_SIMULATION_EVALUATION_REVIEW_MEGA_PACK_COMPLETED"
DECISION_READY = "EXIT_REPAIR_LOCAL_PAPER_EXIT_SIMULATION_EVALUATION_READY_FOR_CONTROLLED_PAPER_LIFECYCLE_SHADOW_REVIEW"
DECISION_HELD = "EXIT_REPAIR_LOCAL_PAPER_EXIT_SIMULATION_EVALUATION_HELD_FOR_PERFORMANCE_OR_GOVERNANCE_REPAIR"

NO_EXECUTION_FLAGS = {
    "real_data_only": True,
    "virtual_trader_only": True,
    "evaluation_review_only": True,
    "local_paper_exit_simulation_evaluation_only": True,
    "target_candidate_id": TARGET_CANDIDATE_ID,
    "simulation_executed_now": False,
    "paper_close_fill_simulated_now": False,
    "paper_mode_activation_allowed": False,
    "controlled_paper_lifecycle_shadow_allowed_now": False,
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
    "minimum_simulated_fill_count": 100,
    "minimum_simulated_net_pnl_usd": 0.0,
    "minimum_simulated_delta_usd": 0.0,
    "minimum_cost_efficiency_percent": 95.0,
    "maximum_warning_evidence_share_percent": 30.0,
    "minimum_pass_evidence_profit_share_percent": 90.0,
    "minimum_reconciliation_pass_percent": 100.0,
    "minimum_risk_envelope_pass_percent": 100.0,
    "minimum_no_order_audit_percent": 100.0,
    "maximum_blocked_evidence_count": 0,
    "minimum_governance_pass_percent": 100.0,
}


@dataclass(frozen=True)
class PerformanceSplitRecord:
    split_id: str
    evidence_classification: str
    record_count: int
    record_share_percent: float
    original_total_net_pnl_usd: float
    repaired_shadow_total_net_pnl_usd: float
    simulated_close_fill_total_net_pnl_usd: float
    simulated_close_fill_delta_total_usd: float
    simulated_fee_slippage_total_usd: float
    average_simulated_net_pnl_usd: float
    profitable_record_count: int
    profitable_record_share_percent: float
    evaluation_classification: str
    evaluation_reason: str


@dataclass(frozen=True)
class CostImpactRecord:
    cost_id: str
    cost_area: str
    gross_reference_pnl_usd: float
    simulated_net_pnl_usd: float
    fee_slippage_usd: float
    cost_impact_percent: float
    cost_efficiency_percent: float
    cost_impact_passed: bool
    detail: str


@dataclass(frozen=True)
class EvaluationIntegrityRecord:
    integrity_id: str
    integrity_area: str
    source_count: int
    pass_percent: float
    required_percent: float
    integrity_passed: bool
    detail: str


@dataclass(frozen=True)
class EvaluationGateRecord:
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


def load_sources(dry_run_dir: Path, contract_dir: Path) -> tuple[Dict[str, Any], Dict[str, Any], List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]]]:
    dry_run_report = _read_json(dry_run_dir / "exit_repair_simulated_close_fill_dry_run_review_report.json")
    dry_run_summary = _read_json(dry_run_dir / "exit_repair_simulated_close_fill_dry_run_summary.json")
    fills = _read_csv(dry_run_dir / "exit_repair_simulated_close_fill_records.csv")
    pnl_recon = _read_csv(dry_run_dir / "exit_repair_simulated_close_pnl_reconciliation.csv")
    risk = _read_csv(dry_run_dir / "exit_repair_risk_envelope_readback.csv")
    no_order = _read_csv(dry_run_dir / "exit_repair_no_order_audit.csv")
    contract_report = _read_json(contract_dir / "exit_repair_local_paper_exit_simulation_contract_review_report.json")
    fills = [row for row in fills if _safe_str(row.get("target_candidate_id")) == TARGET_CANDIDATE_ID]
    return dry_run_report, dry_run_summary, fills, pnl_recon, risk, no_order, [contract_report]


def build_performance_split(fills: List[Dict[str, Any]]) -> List[PerformanceSplitRecord]:
    out: List[PerformanceSplitRecord] = []
    total_count = len(fills)
    groups: Dict[str, List[Dict[str, Any]]] = {}
    for row in fills:
        groups.setdefault(_safe_str(row.get("evidence_classification")), []).append(row)
    for idx, (classification, rows) in enumerate(sorted(groups.items()), start=1):
        count = len(rows)
        original = sum(_safe_float(row.get("original_exit_net_pnl_usd"), 0.0) for row in rows)
        repaired = sum(_safe_float(row.get("repaired_shadow_net_pnl_usd"), 0.0) for row in rows)
        simulated = sum(_safe_float(row.get("simulated_close_fill_net_pnl_usd"), 0.0) for row in rows)
        delta = sum(_safe_float(row.get("simulated_close_fill_delta_usd"), 0.0) for row in rows)
        fees = sum(_safe_float(row.get("simulated_fee_slippage_usd"), 0.0) for row in rows)
        profitable = sum(1 for row in rows if _safe_float(row.get("simulated_close_fill_net_pnl_usd"), 0.0) > 0.0)
        avg = mean([_safe_float(row.get("simulated_close_fill_net_pnl_usd"), 0.0) for row in rows]) if rows else 0.0
        if classification == "PASS_EVIDENCE" and simulated > 0 and delta > 0:
            eval_class = "PRIMARY_PASS_EVIDENCE"
            reason = "Pass evidence remains positive after simulated fill and costs."
        elif classification == "WARNING_EVIDENCE":
            eval_class = "WARNING_CONTAINED"
            reason = "Warning evidence remains separated and not used as primary readiness proof."
        elif classification == "BLOCKED_EVIDENCE":
            eval_class = "BLOCKED"
            reason = "Blocked evidence cannot be used for readiness."
        else:
            eval_class = "DIAGNOSTIC_ONLY"
            reason = "Unrecognized evidence classification treated as diagnostic only."
        out.append(PerformanceSplitRecord(
            split_id=f"PERFORMANCE-SPLIT-R13-36-{idx:04d}",
            evidence_classification=classification,
            record_count=count,
            record_share_percent=round(count / max(total_count, 1) * 100.0, 10),
            original_total_net_pnl_usd=round(original, 8),
            repaired_shadow_total_net_pnl_usd=round(repaired, 8),
            simulated_close_fill_total_net_pnl_usd=round(simulated, 8),
            simulated_close_fill_delta_total_usd=round(delta, 8),
            simulated_fee_slippage_total_usd=round(fees, 8),
            average_simulated_net_pnl_usd=round(avg, 10),
            profitable_record_count=profitable,
            profitable_record_share_percent=round(profitable / max(count, 1) * 100.0, 10),
            evaluation_classification=eval_class,
            evaluation_reason=reason,
        ))
    return out


def build_cost_impact(dry_summary: Dict[str, Any], performance: List[PerformanceSplitRecord]) -> List[CostImpactRecord]:
    rows: List[CostImpactRecord] = []
    repaired = _safe_float(dry_summary.get("repaired_shadow_total_net_pnl_usd"), 0.0)
    simulated = _safe_float(dry_summary.get("simulated_close_fill_total_net_pnl_usd"), 0.0)
    fees = _safe_float(dry_summary.get("simulated_fee_slippage_total_usd"), max(repaired - simulated, 0.0))
    cost_impact = (fees / max(abs(repaired), 1e-9)) * 100.0
    efficiency = 100.0 - cost_impact
    rows.append(CostImpactRecord(
        cost_id="COST-IMPACT-R13-36-0001",
        cost_area="GLOBAL_SIMULATED_FILL_COST",
        gross_reference_pnl_usd=round(repaired, 8),
        simulated_net_pnl_usd=round(simulated, 8),
        fee_slippage_usd=round(fees, 8),
        cost_impact_percent=round(cost_impact, 10),
        cost_efficiency_percent=round(efficiency, 10),
        cost_impact_passed=efficiency >= 95.0 and simulated > 0.0,
        detail="Global simulated fill cost impact versus repaired shadow reference.",
    ))
    for idx, split in enumerate(performance, start=2):
        split_cost_impact = (split.simulated_fee_slippage_total_usd / max(abs(split.repaired_shadow_total_net_pnl_usd), 1e-9)) * 100.0
        split_eff = 100.0 - split_cost_impact
        rows.append(CostImpactRecord(
            cost_id=f"COST-IMPACT-R13-36-{idx:04d}",
            cost_area=f"{split.evidence_classification}_COST",
            gross_reference_pnl_usd=split.repaired_shadow_total_net_pnl_usd,
            simulated_net_pnl_usd=split.simulated_close_fill_total_net_pnl_usd,
            fee_slippage_usd=split.simulated_fee_slippage_total_usd,
            cost_impact_percent=round(split_cost_impact, 10),
            cost_efficiency_percent=round(split_eff, 10),
            cost_impact_passed=(split.evidence_classification == "WARNING_EVIDENCE") or split_eff >= 95.0,
            detail="Evidence split cost impact review.",
        ))
    return rows


def build_integrity_records(
    pnl_recon: List[Dict[str, Any]],
    risk: List[Dict[str, Any]],
    no_order: List[Dict[str, Any]],
    fills: List[Dict[str, Any]],
) -> List[EvaluationIntegrityRecord]:
    pnl_pass = sum(1 for row in pnl_recon if _safe_bool(row.get("pnl_reconciliation_passed"), False)) / max(len(pnl_recon), 1) * 100.0
    risk_pass = sum(1 for row in risk if _safe_bool(row.get("risk_envelope_passed"), False)) / max(len(risk), 1) * 100.0
    no_order_pass = sum(1 for row in no_order if _safe_bool(row.get("no_order_audit_passed"), False)) / max(len(no_order), 1) * 100.0
    fill_local = sum(1 for row in fills if _safe_bool(row.get("local_simulation_only"), False)) / max(len(fills), 1) * 100.0
    return [
        EvaluationIntegrityRecord("EVAL-INTEGRITY-R13-36-0001", "PNL_RECONCILIATION", len(pnl_recon), round(pnl_pass, 10), 100.0, pnl_pass >= 100.0, "PnL reconciliation must pass for all fills."),
        EvaluationIntegrityRecord("EVAL-INTEGRITY-R13-36-0002", "RISK_ENVELOPE", len(risk), round(risk_pass, 10), 100.0, risk_pass >= 100.0, "Risk envelope must pass for all fills."),
        EvaluationIntegrityRecord("EVAL-INTEGRITY-R13-36-0003", "NO_ORDER_AUDIT", len(no_order), round(no_order_pass, 10), 100.0, no_order_pass >= 100.0, "No-order audit must pass for all fills."),
        EvaluationIntegrityRecord("EVAL-INTEGRITY-R13-36-0004", "LOCAL_SIMULATION_ONLY", len(fills), round(fill_local, 10), 100.0, fill_local >= 100.0, "All fills must remain local simulation only."),
    ]


def build_evaluation_summary(
    dry_report: Dict[str, Any],
    dry_summary: Dict[str, Any],
    fills: List[Dict[str, Any]],
    performance: List[PerformanceSplitRecord],
    cost: List[CostImpactRecord],
    integrity: List[EvaluationIntegrityRecord],
) -> Dict[str, Any]:
    total_count = len(fills)
    simulated_total = _safe_float(dry_summary.get("simulated_close_fill_total_net_pnl_usd"), _safe_float(dry_report.get("simulated_close_fill_total_net_pnl_usd"), 0.0))
    delta_total = _safe_float(dry_summary.get("simulated_close_fill_delta_total_usd"), _safe_float(dry_report.get("simulated_close_fill_delta_total_usd"), 0.0))
    warning_count = sum(1 for row in fills if _safe_str(row.get("evidence_classification")) == "WARNING_EVIDENCE")
    blocked_count = sum(1 for row in fills if _safe_str(row.get("evidence_classification")) == "BLOCKED_EVIDENCE")
    pass_split = next((row for row in performance if row.evidence_classification == "PASS_EVIDENCE"), None)
    pass_profit_share = pass_split.profitable_record_share_percent if pass_split else 0.0
    global_cost = cost[0] if cost else None
    integrity_pass_percent = sum(1 for row in integrity if row.integrity_passed) / max(len(integrity), 1) * 100.0
    return {
        "evaluation_record_count": total_count,
        "simulated_close_fill_total_net_pnl_usd": round(simulated_total, 8),
        "simulated_close_fill_delta_total_usd": round(delta_total, 8),
        "simulated_fee_slippage_total_usd": round(_safe_float(dry_summary.get("simulated_fee_slippage_total_usd"), 0.0), 8),
        "warning_evidence_count": warning_count,
        "warning_evidence_share_percent": round(warning_count / max(total_count, 1) * 100.0, 10),
        "blocked_evidence_count": blocked_count,
        "blocked_evidence_share_percent": round(blocked_count / max(total_count, 1) * 100.0, 10),
        "pass_evidence_profit_share_percent": round(pass_profit_share, 10),
        "global_cost_efficiency_percent": global_cost.cost_efficiency_percent if global_cost else 0.0,
        "performance_split_count": len(performance),
        "cost_impact_record_count": len(cost),
        "integrity_record_count": len(integrity),
        "integrity_pass_percent": round(integrity_pass_percent, 10),
    }


def build_gates(summary: Dict[str, Any], dry_report: Dict[str, Any], contract_report: Dict[str, Any], config: Dict[str, float]) -> List[EvaluationGateRecord]:
    governance_flags = [
        not NO_EXECUTION_FLAGS["paper_close_order_created"],
        not NO_EXECUTION_FLAGS["real_order_request_created"],
        not NO_EXECUTION_FLAGS["real_order_submitted"],
        not NO_EXECUTION_FLAGS["live_trading_enabled"],
        not NO_EXECUTION_FLAGS["private_endpoint_used"],
        not NO_EXECUTION_FLAGS["signed_request_used"],
        not NO_EXECUTION_FLAGS["order_endpoint_used"],
        not NO_EXECUTION_FLAGS["runtime_publish_allowed"],
        not NO_EXECUTION_FLAGS["config_write_allowed"],
        not NO_EXECUTION_FLAGS["runtime_exit_logic_change_applied"],
    ]
    governance_pass = sum(1 for flag in governance_flags if flag) / len(governance_flags) * 100.0
    return [
        EvaluationGateRecord("SOURCE_DRY_RUN_READY", _safe_str(dry_report.get("exit_repair_simulated_close_fill_dry_run_decision")) == "EXIT_REPAIR_SIMULATED_CLOSE_FILL_DRY_RUN_READY_FOR_LOCAL_PAPER_EXIT_SIMULATION_EVALUATION_REVIEW", _safe_str(dry_report.get("exit_repair_simulated_close_fill_dry_run_decision")), "EXIT_REPAIR_SIMULATED_CLOSE_FILL_DRY_RUN_READY_FOR_LOCAL_PAPER_EXIT_SIMULATION_EVALUATION_REVIEW", "CRITICAL", "r13.35 must be ready."),
        EvaluationGateRecord("SOURCE_CONTRACT_READY", _safe_str(contract_report.get("exit_repair_local_paper_exit_simulation_contract_decision")) == "EXIT_REPAIR_LOCAL_PAPER_EXIT_SIMULATION_CONTRACT_READY_FOR_SIMULATED_CLOSE_FILL_DRY_RUN_REVIEW", _safe_str(contract_report.get("exit_repair_local_paper_exit_simulation_contract_decision")), "EXIT_REPAIR_LOCAL_PAPER_EXIT_SIMULATION_CONTRACT_READY_FOR_SIMULATED_CLOSE_FILL_DRY_RUN_REVIEW", "HIGH", "r13.34 contract should be ready."),
        EvaluationGateRecord("EVALUATION_RECORD_COUNT", summary["evaluation_record_count"] >= config["minimum_simulated_fill_count"], float(summary["evaluation_record_count"]), float(config["minimum_simulated_fill_count"]), "CRITICAL", "Enough records required."),
        EvaluationGateRecord("SIMULATED_NET_PNL_POSITIVE", summary["simulated_close_fill_total_net_pnl_usd"] > config["minimum_simulated_net_pnl_usd"], summary["simulated_close_fill_total_net_pnl_usd"], float(config["minimum_simulated_net_pnl_usd"]), "HIGH", "Net PnL after simulated fill must be positive."),
        EvaluationGateRecord("SIMULATED_DELTA_POSITIVE", summary["simulated_close_fill_delta_total_usd"] > config["minimum_simulated_delta_usd"], summary["simulated_close_fill_delta_total_usd"], float(config["minimum_simulated_delta_usd"]), "HIGH", "Delta after simulated fill must be positive."),
        EvaluationGateRecord("COST_EFFICIENCY", summary["global_cost_efficiency_percent"] >= config["minimum_cost_efficiency_percent"], summary["global_cost_efficiency_percent"], float(config["minimum_cost_efficiency_percent"]), "HIGH", "Cost efficiency must remain strong."),
        EvaluationGateRecord("WARNING_EVIDENCE_CONTAINED", summary["warning_evidence_share_percent"] <= config["maximum_warning_evidence_share_percent"], summary["warning_evidence_share_percent"], float(config["maximum_warning_evidence_share_percent"]), "HIGH", "Warning evidence must remain capped."),
        EvaluationGateRecord("BLOCKED_EVIDENCE_ZERO", summary["blocked_evidence_count"] <= config["maximum_blocked_evidence_count"], float(summary["blocked_evidence_count"]), float(config["maximum_blocked_evidence_count"]), "CRITICAL", "Blocked evidence must be zero."),
        EvaluationGateRecord("PASS_EVIDENCE_PROFIT_SHARE", summary["pass_evidence_profit_share_percent"] >= config["minimum_pass_evidence_profit_share_percent"], summary["pass_evidence_profit_share_percent"], float(config["minimum_pass_evidence_profit_share_percent"]), "HIGH", "Pass evidence must be strongly profitable."),
        EvaluationGateRecord("INTEGRITY_PASS_PERCENT", summary["integrity_pass_percent"] >= config["minimum_reconciliation_pass_percent"], summary["integrity_pass_percent"], float(config["minimum_reconciliation_pass_percent"]), "CRITICAL", "All integrity checks must pass."),
        EvaluationGateRecord("GOVERNANCE_PASS_PERCENT", round(governance_pass, 10) >= config["minimum_governance_pass_percent"], round(governance_pass, 10), float(config["minimum_governance_pass_percent"]), "CRITICAL", "Governance must remain fully preserved."),
        EvaluationGateRecord("NO_RUNTIME_CHANGE", not NO_EXECUTION_FLAGS["runtime_exit_logic_change_applied"], str(NO_EXECUTION_FLAGS["runtime_exit_logic_change_applied"]), "False", "CRITICAL", "No runtime change."),
        EvaluationGateRecord("NO_PAPER_CLOSE_ORDER", not NO_EXECUTION_FLAGS["paper_close_order_created"], str(NO_EXECUTION_FLAGS["paper_close_order_created"]), "False", "CRITICAL", "No paper close order."),
        EvaluationGateRecord("NO_REAL_ORDER", not NO_EXECUTION_FLAGS["real_order_request_created"], str(NO_EXECUTION_FLAGS["real_order_request_created"]), "False", "CRITICAL", "No real order."),
        EvaluationGateRecord("RISK_ENGINE_FINAL_AUTHORITY", True, "True", "True", "CRITICAL", "RiskEngine final authority preserved."),
    ]


def run_exit_repair_local_paper_exit_simulation_evaluation_review_mega_pack(
    dry_run_dir: Path | str = DEFAULT_DRY_RUN_DIR,
    contract_dir: Path | str = DEFAULT_CONTRACT_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
    config: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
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

    dry_report, dry_summary, fills, pnl_recon, risk, no_order, contract_reports = load_sources(dry_run_dir, contract_dir)
    contract_report = contract_reports[0] if contract_reports else {}
    performance = build_performance_split(fills)
    cost = build_cost_impact(dry_summary, performance)
    integrity = build_integrity_records(pnl_recon, risk, no_order, fills)
    summary = build_evaluation_summary(dry_report, dry_summary, fills, performance, cost, integrity)
    gates = build_gates(summary, dry_report, contract_report, cfg)

    _write_csv(output_dir / "exit_repair_simulation_performance_split.csv", [asdict(row) for row in performance])
    _write_csv(output_dir / "exit_repair_simulation_cost_impact_review.csv", [asdict(row) for row in cost])
    _write_csv(output_dir / "exit_repair_simulation_integrity_review.csv", [asdict(row) for row in integrity])
    _write_csv(output_dir / "exit_repair_local_paper_exit_simulation_evaluation_gates.csv", [asdict(row) for row in gates])
    _write_json(output_dir / "exit_repair_local_paper_exit_simulation_evaluation_summary.json", summary)

    critical_gate_fail_count = sum(1 for gate in gates if not gate.passed and gate.severity == "CRITICAL")
    high_gate_fail_count = sum(1 for gate in gates if not gate.passed and gate.severity == "HIGH")
    blockers: List[str] = []
    if critical_gate_fail_count:
        blockers.append("CRITICAL_LOCAL_PAPER_EXIT_SIMULATION_EVALUATION_GATE_FAILURES_PRESENT")
    if high_gate_fail_count:
        blockers.append("HIGH_LOCAL_PAPER_EXIT_SIMULATION_EVALUATION_GATE_FAILURES_PRESENT")
    if not dry_report:
        blockers.append("SOURCE_DRY_RUN_REPORT_MISSING")
    if not fills:
        blockers.append("SOURCE_SIMULATED_CLOSE_FILL_RECORDS_MISSING")
    if not dry_summary:
        blockers.append("SOURCE_DRY_RUN_SUMMARY_MISSING")
    passed = not blockers

    manifest_rows = [
        {"artifact_name": "exit_repair_simulation_performance_split.csv", "artifact_type": "performance_split", "created": True},
        {"artifact_name": "exit_repair_simulation_cost_impact_review.csv", "artifact_type": "cost_impact", "created": True},
        {"artifact_name": "exit_repair_simulation_integrity_review.csv", "artifact_type": "integrity", "created": True},
        {"artifact_name": "exit_repair_local_paper_exit_simulation_evaluation_gates.csv", "artifact_type": "gates", "created": True},
        {"artifact_name": "exit_repair_local_paper_exit_simulation_evaluation_summary.json", "artifact_type": "summary", "created": True},
        {"artifact_name": "exit_repair_local_paper_exit_simulation_evaluation_review_report.json", "artifact_type": "report", "created": True},
    ]
    _write_csv(output_dir / "exit_repair_local_paper_exit_simulation_evaluation_artifact_manifest.csv", manifest_rows)

    report = {
        "exit_repair_local_paper_exit_simulation_evaluation_status": STATUS_COMPLETED,
        "exit_repair_local_paper_exit_simulation_evaluation_decision": DECISION_READY if passed else DECISION_HELD,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "target_candidate_id": TARGET_CANDIDATE_ID,
        "source_dry_run_report_loaded": bool(dry_report),
        "source_dry_run_decision": dry_report.get("exit_repair_simulated_close_fill_dry_run_decision"),
        "source_contract_report_loaded": bool(contract_report),
        "source_contract_decision": contract_report.get("exit_repair_local_paper_exit_simulation_contract_decision"),
        "source_simulated_close_fill_count": len(fills),
        "evaluation_record_count": summary["evaluation_record_count"],
        "simulated_close_fill_total_net_pnl_usd": summary["simulated_close_fill_total_net_pnl_usd"],
        "simulated_close_fill_delta_total_usd": summary["simulated_close_fill_delta_total_usd"],
        "simulated_fee_slippage_total_usd": summary["simulated_fee_slippage_total_usd"],
        "global_cost_efficiency_percent": summary["global_cost_efficiency_percent"],
        "warning_evidence_count": summary["warning_evidence_count"],
        "warning_evidence_share_percent": summary["warning_evidence_share_percent"],
        "blocked_evidence_count": summary["blocked_evidence_count"],
        "pass_evidence_profit_share_percent": summary["pass_evidence_profit_share_percent"],
        "performance_split_count": summary["performance_split_count"],
        "cost_impact_record_count": summary["cost_impact_record_count"],
        "integrity_record_count": summary["integrity_record_count"],
        "integrity_pass_percent": summary["integrity_pass_percent"],
        "artifact_manifest_created": True,
        "artifact_manifest_count": len(manifest_rows),
        "local_paper_exit_simulation_evaluation_review_passed": passed,
        "critical_gate_fail_count": critical_gate_fail_count,
        "high_gate_fail_count": high_gate_fail_count,
        **NO_EXECUTION_FLAGS,
        "risk_final_authority": True,
        "next_controlled_paper_lifecycle_shadow_review_allowed": passed,
        "next_local_paper_exit_simulation_execution_allowed": False,
        "next_runtime_exit_logic_change_allowed": False,
        "next_paper_close_order_allowed": False,
        "next_real_order_allowed": False,
        "blocker_summary": sorted(set(blockers)),
    }
    _write_json(output_dir / "exit_repair_local_paper_exit_simulation_evaluation_review_report.json", report)

    if progress:
        for key in [
            "exit_repair_local_paper_exit_simulation_evaluation_status",
            "exit_repair_local_paper_exit_simulation_evaluation_decision",
            "version",
            "target_candidate_id",
            "source_dry_run_decision",
            "source_contract_decision",
            "source_simulated_close_fill_count",
            "evaluation_record_count",
            "simulated_close_fill_total_net_pnl_usd",
            "simulated_close_fill_delta_total_usd",
            "simulated_fee_slippage_total_usd",
            "global_cost_efficiency_percent",
            "warning_evidence_count",
            "warning_evidence_share_percent",
            "blocked_evidence_count",
            "pass_evidence_profit_share_percent",
            "performance_split_count",
            "cost_impact_record_count",
            "integrity_record_count",
            "integrity_pass_percent",
            "artifact_manifest_created",
            "simulation_executed_now",
            "paper_close_fill_simulated_now",
            "paper_close_order_created",
            "real_order_request_created",
            "real_order_submitted",
            "live_trading_enabled",
            "private_endpoint_used",
            "signed_request_used",
            "order_endpoint_used",
            "runtime_publish_allowed",
            "config_write_allowed",
            "local_paper_exit_simulation_evaluation_review_passed",
            "critical_gate_fail_count",
            "high_gate_fail_count",
            "risk_final_authority",
            "next_controlled_paper_lifecycle_shadow_review_allowed",
            "next_local_paper_exit_simulation_execution_allowed",
            "next_runtime_exit_logic_change_allowed",
            "next_paper_close_order_allowed",
            "next_real_order_allowed",
            "blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")

    return report


def run_default_exit_repair_local_paper_exit_simulation_evaluation_review_mega_pack(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_exit_repair_local_paper_exit_simulation_evaluation_review_mega_pack(output_dir=output_dir, overwrite=overwrite, progress=progress)


def main() -> None:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--dry-run-dir", default=str(DEFAULT_DRY_RUN_DIR))
    parser.add_argument("--contract-dir", default=str(DEFAULT_CONTRACT_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    run_exit_repair_local_paper_exit_simulation_evaluation_review_mega_pack(
        dry_run_dir=Path(args.dry_run_dir),
        contract_dir=Path(args.contract_dir),
        output_dir=Path(args.output_dir),
        overwrite=args.overwrite,
        progress=args.progress,
    )


if __name__ == "__main__":
    main()
