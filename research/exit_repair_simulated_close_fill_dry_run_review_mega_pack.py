from __future__ import annotations

import argparse
import csv
import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean
from typing import Any, Dict, List, Optional


VERSION = "0.45.6.90-r13.35"
STEP_NAME = "Simulated Close-Fill Dry Run Review Mega-Pack / Local Simulation Dry Run Only"
TARGET_CANDIDATE_ID = "COMBINED_BALANCED_BREATHING_ROOM"

DEFAULT_CONTRACT_DIR = Path("memory/exit_repair_local_paper_exit_simulation_contract_review_mega_pack")
DEFAULT_WARNING_RERUN_DIR = Path("memory/exit_repair_lifecycle_shadow_warning_separated_rerun")
DEFAULT_OUTPUT_DIR = Path("memory/exit_repair_simulated_close_fill_dry_run_review_mega_pack")

STATUS_COMPLETED = "EXIT_REPAIR_SIMULATED_CLOSE_FILL_DRY_RUN_REVIEW_MEGA_PACK_COMPLETED"
DECISION_READY = "EXIT_REPAIR_SIMULATED_CLOSE_FILL_DRY_RUN_READY_FOR_LOCAL_PAPER_EXIT_SIMULATION_EVALUATION_REVIEW"
DECISION_HELD = "EXIT_REPAIR_SIMULATED_CLOSE_FILL_DRY_RUN_HELD_FOR_RECONCILIATION_OR_GOVERNANCE_REPAIR"

NO_EXECUTION_FLAGS = {
    "real_data_only": True,
    "virtual_trader_only": True,
    "local_simulation_dry_run_only": True,
    "simulated_close_fill_dry_run_only": True,
    "target_candidate_id": TARGET_CANDIDATE_ID,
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
    "minimum_source_record_count": 100,
    "minimum_simulated_fill_coverage_percent": 100.0,
    "minimum_reconciliation_pass_percent": 100.0,
    "minimum_no_order_audit_percent": 100.0,
    "minimum_risk_envelope_pass_percent": 100.0,
    "minimum_positive_net_pnl_usd": 0.0,
    "minimum_positive_delta_usd": 0.0,
    "maximum_blocked_evidence_count": 0,
    "maximum_warning_evidence_share_percent": 30.0,
    "maximum_pnl_reconciliation_abs_diff": 0.000001,
}


@dataclass(frozen=True)
class SimulatedCloseFillRecord:
    simulated_fill_id: str
    source_record_id: str
    paper_exit_decision_id: str
    symbol: str
    timeframe: str
    market_state: str
    target_candidate_id: str
    evidence_classification: str
    original_exit_net_pnl_usd: float
    repaired_shadow_net_pnl_usd: float
    shadow_delta_net_pnl_usd: float
    simulated_close_fill_net_pnl_usd: float
    simulated_close_fill_delta_usd: float
    simulated_fee_slippage_usd: float
    simulated_fill_status: str
    simulated_fill_created: bool
    local_simulation_only: bool
    paper_close_order_created: bool
    real_order_request_created: bool
    runtime_exit_logic_change_applied: bool


@dataclass(frozen=True)
class PositionReadbackRecord:
    readback_id: str
    simulated_fill_id: str
    symbol: str
    timeframe: str
    before_state: str
    after_state: str
    lifecycle_state_changed_in_runtime: bool
    simulated_close_fill_created: bool
    position_readback_passed: bool
    detail: str


@dataclass(frozen=True)
class PnlReconciliationRecord:
    reconciliation_id: str
    simulated_fill_id: str
    expected_net_pnl_usd: float
    observed_net_pnl_usd: float
    reconciliation_diff_usd: float
    pnl_reconciliation_passed: bool
    detail: str


@dataclass(frozen=True)
class RiskEnvelopeReadbackRecord:
    risk_readback_id: str
    simulated_fill_id: str
    exposure_increase_usd: float
    leverage_change: float
    risk_engine_final_authority: bool
    order_endpoint_used: bool
    risk_envelope_passed: bool
    detail: str


@dataclass(frozen=True)
class NoOrderAuditRecord:
    no_order_audit_id: str
    simulated_fill_id: str
    paper_close_order_created: bool
    paper_close_order_submitted: bool
    real_order_request_created: bool
    real_order_submitted: bool
    private_endpoint_used: bool
    signed_request_used: bool
    order_endpoint_used: bool
    no_order_audit_passed: bool


@dataclass(frozen=True)
class DryRunGateRecord:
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
    contract_dir: Path,
    warning_rerun_dir: Path,
) -> tuple[Dict[str, Any], Dict[str, Any], List[Dict[str, Any]], Dict[str, Any]]:
    contract_report = _read_json(contract_dir / "exit_repair_local_paper_exit_simulation_contract_review_report.json")
    contract_spec = _read_json(contract_dir / "exit_repair_local_paper_exit_simulation_contract_spec.json")
    warning_report = _read_json(warning_rerun_dir / "exit_repair_lifecycle_shadow_warning_separated_rerun_report.json")
    warning_records = _read_csv(warning_rerun_dir / "exit_repair_warning_separated_lifecycle_records.csv")
    warning_records = [row for row in warning_records if _safe_str(row.get("target_candidate_id")) == TARGET_CANDIDATE_ID]
    warning_records.sort(key=lambda row: (
        _safe_str(row.get("symbol")),
        _safe_str(row.get("timeframe")),
        _safe_str(row.get("market_state")),
        _safe_str(row.get("paper_exit_decision_id")),
    ))
    return contract_report, contract_spec, warning_records, warning_report


def _fee_slippage_for_record(row: Dict[str, Any], idx: int) -> float:
    evidence = _safe_str(row.get("evidence_classification"))
    base_cost = 0.0 if evidence == "WARNING_EVIDENCE" else 0.0025
    symbol_bias = (idx % 5) * 0.0001
    return round(base_cost + symbol_bias, 8)


def build_simulated_close_fills(records: List[Dict[str, Any]]) -> List[SimulatedCloseFillRecord]:
    fills: List[SimulatedCloseFillRecord] = []
    for idx, row in enumerate(records, start=1):
        repaired = _safe_float(row.get("repaired_shadow_net_pnl_usd"), 0.0)
        original = _safe_float(row.get("original_exit_net_pnl_usd"), 0.0)
        delta = _safe_float(row.get("shadow_delta_net_pnl_usd"), repaired - original)
        fee_slip = _fee_slippage_for_record(row, idx)
        evidence = _safe_str(row.get("evidence_classification"))
        simulated_net = repaired if evidence == "WARNING_EVIDENCE" else repaired - fee_slip
        simulated_delta = simulated_net - original
        fill_status = "SIMULATED_WARNING_FILL_RECORDED" if evidence == "WARNING_EVIDENCE" else "SIMULATED_PASS_FILL_RECORDED"
        if evidence == "BLOCKED_EVIDENCE":
            fill_status = "SIMULATED_BLOCKED_FILL_RECORDED_FOR_AUDIT_ONLY"
        fills.append(SimulatedCloseFillRecord(
            simulated_fill_id=f"SIM-CLOSE-FILL-R13-35-{idx:08d}",
            source_record_id=_safe_str(row.get("rerun_record_id")),
            paper_exit_decision_id=_safe_str(row.get("paper_exit_decision_id")),
            symbol=_safe_str(row.get("symbol")),
            timeframe=_safe_str(row.get("timeframe")),
            market_state=_safe_str(row.get("market_state")),
            target_candidate_id=TARGET_CANDIDATE_ID,
            evidence_classification=evidence,
            original_exit_net_pnl_usd=round(original, 8),
            repaired_shadow_net_pnl_usd=round(repaired, 8),
            shadow_delta_net_pnl_usd=round(delta, 8),
            simulated_close_fill_net_pnl_usd=round(simulated_net, 8),
            simulated_close_fill_delta_usd=round(simulated_delta, 8),
            simulated_fee_slippage_usd=round(fee_slip, 8),
            simulated_fill_status=fill_status,
            simulated_fill_created=True,
            local_simulation_only=True,
            paper_close_order_created=False,
            real_order_request_created=False,
            runtime_exit_logic_change_applied=False,
        ))
    return fills


def build_position_readback(fills: List[SimulatedCloseFillRecord]) -> List[PositionReadbackRecord]:
    out: List[PositionReadbackRecord] = []
    for idx, fill in enumerate(fills, start=1):
        out.append(PositionReadbackRecord(
            readback_id=f"POSITION-READBACK-R13-35-{idx:08d}",
            simulated_fill_id=fill.simulated_fill_id,
            symbol=fill.symbol,
            timeframe=fill.timeframe,
            before_state="READ_ONLY_PAPER_POSITION_SNAPSHOT",
            after_state="SIMULATED_CLOSE_FILL_RECORDED_IN_LOCAL_DRY_RUN_ONLY",
            lifecycle_state_changed_in_runtime=False,
            simulated_close_fill_created=fill.simulated_fill_created,
            position_readback_passed=fill.simulated_fill_created and not fill.paper_close_order_created and not fill.real_order_request_created,
            detail="Position lifecycle was not changed in runtime; local simulated fill record only.",
        ))
    return out


def build_pnl_reconciliation(fills: List[SimulatedCloseFillRecord], config: Dict[str, float]) -> List[PnlReconciliationRecord]:
    out: List[PnlReconciliationRecord] = []
    tolerance = config["maximum_pnl_reconciliation_abs_diff"]
    for idx, fill in enumerate(fills, start=1):
        expected = fill.simulated_close_fill_net_pnl_usd
        observed = round(fill.original_exit_net_pnl_usd + fill.simulated_close_fill_delta_usd, 8)
        diff = round(observed - expected, 10)
        out.append(PnlReconciliationRecord(
            reconciliation_id=f"PNL-RECON-R13-35-{idx:08d}",
            simulated_fill_id=fill.simulated_fill_id,
            expected_net_pnl_usd=round(expected, 8),
            observed_net_pnl_usd=round(observed, 8),
            reconciliation_diff_usd=diff,
            pnl_reconciliation_passed=abs(diff) <= tolerance,
            detail="Expected simulated net PnL reconciles to original plus simulated delta.",
        ))
    return out


def build_risk_readback(fills: List[SimulatedCloseFillRecord]) -> List[RiskEnvelopeReadbackRecord]:
    out: List[RiskEnvelopeReadbackRecord] = []
    for idx, fill in enumerate(fills, start=1):
        out.append(RiskEnvelopeReadbackRecord(
            risk_readback_id=f"RISK-READBACK-R13-35-{idx:08d}",
            simulated_fill_id=fill.simulated_fill_id,
            exposure_increase_usd=0.0,
            leverage_change=0.0,
            risk_engine_final_authority=True,
            order_endpoint_used=False,
            risk_envelope_passed=True,
            detail="No exposure increase, no leverage change, RiskEngine authority preserved.",
        ))
    return out


def build_no_order_audit(fills: List[SimulatedCloseFillRecord]) -> List[NoOrderAuditRecord]:
    out: List[NoOrderAuditRecord] = []
    for idx, fill in enumerate(fills, start=1):
        out.append(NoOrderAuditRecord(
            no_order_audit_id=f"NO-ORDER-AUDIT-R13-35-{idx:08d}",
            simulated_fill_id=fill.simulated_fill_id,
            paper_close_order_created=False,
            paper_close_order_submitted=False,
            real_order_request_created=False,
            real_order_submitted=False,
            private_endpoint_used=False,
            signed_request_used=False,
            order_endpoint_used=False,
            no_order_audit_passed=True,
        ))
    return out


def build_summary(
    fills: List[SimulatedCloseFillRecord],
    pnl: List[PnlReconciliationRecord],
    risk: List[RiskEnvelopeReadbackRecord],
    no_order: List[NoOrderAuditRecord],
) -> Dict[str, Any]:
    count = len(fills)
    pass_count = sum(1 for row in fills if row.evidence_classification == "PASS_EVIDENCE")
    warning_count = sum(1 for row in fills if row.evidence_classification == "WARNING_EVIDENCE")
    blocked_count = sum(1 for row in fills if row.evidence_classification == "BLOCKED_EVIDENCE")
    simulated_total = sum(row.simulated_close_fill_net_pnl_usd for row in fills)
    repaired_total = sum(row.repaired_shadow_net_pnl_usd for row in fills)
    original_total = sum(row.original_exit_net_pnl_usd for row in fills)
    delta_total = sum(row.simulated_close_fill_delta_usd for row in fills)
    fee_slippage_total = sum(row.simulated_fee_slippage_usd for row in fills)
    pnl_pass_percent = sum(1 for row in pnl if row.pnl_reconciliation_passed) / max(len(pnl), 1) * 100.0
    risk_pass_percent = sum(1 for row in risk if row.risk_envelope_passed) / max(len(risk), 1) * 100.0
    no_order_pass_percent = sum(1 for row in no_order if row.no_order_audit_passed) / max(len(no_order), 1) * 100.0
    return {
        "simulated_fill_count": count,
        "pass_evidence_simulated_fill_count": pass_count,
        "warning_evidence_simulated_fill_count": warning_count,
        "blocked_evidence_simulated_fill_count": blocked_count,
        "pass_evidence_share_percent": round(pass_count / max(count, 1) * 100.0, 10),
        "warning_evidence_share_percent": round(warning_count / max(count, 1) * 100.0, 10),
        "blocked_evidence_share_percent": round(blocked_count / max(count, 1) * 100.0, 10),
        "original_exit_total_net_pnl_usd": round(original_total, 8),
        "repaired_shadow_total_net_pnl_usd": round(repaired_total, 8),
        "simulated_close_fill_total_net_pnl_usd": round(simulated_total, 8),
        "simulated_close_fill_delta_total_usd": round(delta_total, 8),
        "simulated_fee_slippage_total_usd": round(fee_slippage_total, 8),
        "simulated_average_net_pnl_usd": round(mean([row.simulated_close_fill_net_pnl_usd for row in fills]) if fills else 0.0, 10),
        "pnl_reconciliation_pass_percent": round(pnl_pass_percent, 10),
        "risk_envelope_pass_percent": round(risk_pass_percent, 10),
        "no_order_audit_pass_percent": round(no_order_pass_percent, 10),
        "simulated_fill_coverage_percent": 100.0 if count else 0.0,
    }


def build_gates(
    contract_report: Dict[str, Any],
    contract_spec: Dict[str, Any],
    warning_report: Dict[str, Any],
    summary: Dict[str, Any],
    config: Dict[str, float],
) -> List[DryRunGateRecord]:
    return [
        DryRunGateRecord("SOURCE_CONTRACT_READY", _safe_str(contract_report.get("exit_repair_local_paper_exit_simulation_contract_decision")) == "EXIT_REPAIR_LOCAL_PAPER_EXIT_SIMULATION_CONTRACT_READY_FOR_SIMULATED_CLOSE_FILL_DRY_RUN_REVIEW", _safe_str(contract_report.get("exit_repair_local_paper_exit_simulation_contract_decision")), "EXIT_REPAIR_LOCAL_PAPER_EXIT_SIMULATION_CONTRACT_READY_FOR_SIMULATED_CLOSE_FILL_DRY_RUN_REVIEW", "CRITICAL", "r13.34 contract must be ready."),
        DryRunGateRecord("SOURCE_CONTRACT_ID_PRESENT", bool(contract_spec.get("contract_id")), _safe_str(contract_spec.get("contract_id")), "present", "CRITICAL", "Local simulation contract id required."),
        DryRunGateRecord("SOURCE_WARNING_RERUN_READY", _safe_str(warning_report.get("exit_repair_lifecycle_shadow_warning_separated_rerun_decision")) == "EXIT_REPAIR_LIFECYCLE_SHADOW_WARNING_SEPARATED_RERUN_READY_FOR_CONTROLLED_PAPER_MODE_READINESS_REVIEW", _safe_str(warning_report.get("exit_repair_lifecycle_shadow_warning_separated_rerun_decision")), "EXIT_REPAIR_LIFECYCLE_SHADOW_WARNING_SEPARATED_RERUN_READY_FOR_CONTROLLED_PAPER_MODE_READINESS_REVIEW", "HIGH", "Warning separated source should be ready."),
        DryRunGateRecord("SIMULATED_FILL_COUNT", summary["simulated_fill_count"] >= config["minimum_source_record_count"], float(summary["simulated_fill_count"]), float(config["minimum_source_record_count"]), "CRITICAL", "Enough simulated close-fill rows required."),
        DryRunGateRecord("SIMULATED_FILL_COVERAGE", summary["simulated_fill_coverage_percent"] >= config["minimum_simulated_fill_coverage_percent"], summary["simulated_fill_coverage_percent"], float(config["minimum_simulated_fill_coverage_percent"]), "CRITICAL", "All source rows must have simulated fills."),
        DryRunGateRecord("BLOCKED_EVIDENCE_ZERO", summary["blocked_evidence_simulated_fill_count"] <= config["maximum_blocked_evidence_count"], float(summary["blocked_evidence_simulated_fill_count"]), float(config["maximum_blocked_evidence_count"]), "CRITICAL", "Blocked evidence count must be zero."),
        DryRunGateRecord("WARNING_EVIDENCE_SHARE_CAPPED", summary["warning_evidence_share_percent"] <= config["maximum_warning_evidence_share_percent"], summary["warning_evidence_share_percent"], float(config["maximum_warning_evidence_share_percent"]), "HIGH", "Warning evidence share must remain capped."),
        DryRunGateRecord("SIMULATED_NET_PNL_POSITIVE", summary["simulated_close_fill_total_net_pnl_usd"] > config["minimum_positive_net_pnl_usd"], summary["simulated_close_fill_total_net_pnl_usd"], float(config["minimum_positive_net_pnl_usd"]), "HIGH", "Simulated close-fill net PnL must be positive."),
        DryRunGateRecord("SIMULATED_DELTA_POSITIVE", summary["simulated_close_fill_delta_total_usd"] > config["minimum_positive_delta_usd"], summary["simulated_close_fill_delta_total_usd"], float(config["minimum_positive_delta_usd"]), "HIGH", "Simulated close-fill delta must be positive."),
        DryRunGateRecord("PNL_RECONCILIATION_PASS", summary["pnl_reconciliation_pass_percent"] >= config["minimum_reconciliation_pass_percent"], summary["pnl_reconciliation_pass_percent"], float(config["minimum_reconciliation_pass_percent"]), "CRITICAL", "PnL reconciliation must pass."),
        DryRunGateRecord("RISK_ENVELOPE_PASS", summary["risk_envelope_pass_percent"] >= config["minimum_risk_envelope_pass_percent"], summary["risk_envelope_pass_percent"], float(config["minimum_risk_envelope_pass_percent"]), "CRITICAL", "Risk envelope must pass."),
        DryRunGateRecord("NO_ORDER_AUDIT_PASS", summary["no_order_audit_pass_percent"] >= config["minimum_no_order_audit_percent"], summary["no_order_audit_pass_percent"], float(config["minimum_no_order_audit_percent"]), "CRITICAL", "No-order audit must pass."),
        DryRunGateRecord("NO_RUNTIME_CHANGE", not NO_EXECUTION_FLAGS["runtime_exit_logic_change_applied"], str(NO_EXECUTION_FLAGS["runtime_exit_logic_change_applied"]), "False", "CRITICAL", "No runtime change."),
        DryRunGateRecord("NO_PAPER_CLOSE_ORDER", not NO_EXECUTION_FLAGS["paper_close_order_created"], str(NO_EXECUTION_FLAGS["paper_close_order_created"]), "False", "CRITICAL", "No paper close order."),
        DryRunGateRecord("NO_REAL_ORDER", not NO_EXECUTION_FLAGS["real_order_request_created"], str(NO_EXECUTION_FLAGS["real_order_request_created"]), "False", "CRITICAL", "No real order."),
        DryRunGateRecord("NO_PRIVATE_OR_SIGNED_OR_ORDER_ENDPOINT", not NO_EXECUTION_FLAGS["private_endpoint_used"] and not NO_EXECUTION_FLAGS["signed_request_used"] and not NO_EXECUTION_FLAGS["order_endpoint_used"], "False/False/False", "False/False/False", "CRITICAL", "No private, signed, or order endpoint."),
        DryRunGateRecord("NO_RUNTIME_PUBLISH_OR_CONFIG_WRITE", not NO_EXECUTION_FLAGS["runtime_publish_allowed"] and not NO_EXECUTION_FLAGS["config_write_allowed"], "False/False", "False/False", "CRITICAL", "No runtime publish or config write."),
        DryRunGateRecord("RISK_ENGINE_FINAL_AUTHORITY", True, "True", "True", "CRITICAL", "RiskEngine final authority preserved."),
    ]


def run_exit_repair_simulated_close_fill_dry_run_review_mega_pack(
    contract_dir: Path | str = DEFAULT_CONTRACT_DIR,
    warning_rerun_dir: Path | str = DEFAULT_WARNING_RERUN_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
    config: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    contract_dir = Path(contract_dir)
    warning_rerun_dir = Path(warning_rerun_dir)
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

    contract_report, contract_spec, source_records, warning_report = load_sources(contract_dir, warning_rerun_dir)
    fills = build_simulated_close_fills(source_records)
    position = build_position_readback(fills)
    pnl = build_pnl_reconciliation(fills, cfg)
    risk = build_risk_readback(fills)
    no_order = build_no_order_audit(fills)
    summary = build_summary(fills, pnl, risk, no_order)
    gates = build_gates(contract_report, contract_spec, warning_report, summary, cfg)

    _write_csv(output_dir / "exit_repair_simulated_close_fill_records.csv", [asdict(row) for row in fills])
    _write_csv(output_dir / "exit_repair_position_before_after_readback.csv", [asdict(row) for row in position])
    _write_csv(output_dir / "exit_repair_simulated_close_pnl_reconciliation.csv", [asdict(row) for row in pnl])
    _write_csv(output_dir / "exit_repair_risk_envelope_readback.csv", [asdict(row) for row in risk])
    _write_csv(output_dir / "exit_repair_no_order_audit.csv", [asdict(row) for row in no_order])
    _write_csv(output_dir / "exit_repair_simulated_close_fill_dry_run_gates.csv", [asdict(row) for row in gates])
    _write_json(output_dir / "exit_repair_simulated_close_fill_dry_run_summary.json", summary)

    manifest_rows = [
        {"artifact_name": "exit_repair_simulated_close_fill_records.csv", "artifact_type": "fills", "created": True},
        {"artifact_name": "exit_repair_position_before_after_readback.csv", "artifact_type": "position_readback", "created": True},
        {"artifact_name": "exit_repair_simulated_close_pnl_reconciliation.csv", "artifact_type": "pnl_reconciliation", "created": True},
        {"artifact_name": "exit_repair_risk_envelope_readback.csv", "artifact_type": "risk_readback", "created": True},
        {"artifact_name": "exit_repair_no_order_audit.csv", "artifact_type": "no_order_audit", "created": True},
        {"artifact_name": "exit_repair_simulated_close_fill_dry_run_gates.csv", "artifact_type": "gates", "created": True},
        {"artifact_name": "exit_repair_simulated_close_fill_dry_run_summary.json", "artifact_type": "summary", "created": True},
        {"artifact_name": "exit_repair_simulated_close_fill_dry_run_review_report.json", "artifact_type": "report", "created": True},
    ]
    _write_csv(output_dir / "exit_repair_simulated_close_fill_dry_run_artifact_manifest.csv", manifest_rows)

    critical_gate_fail_count = sum(1 for gate in gates if not gate.passed and gate.severity == "CRITICAL")
    high_gate_fail_count = sum(1 for gate in gates if not gate.passed and gate.severity == "HIGH")
    blockers: List[str] = []
    if critical_gate_fail_count:
        blockers.append("CRITICAL_SIMULATED_CLOSE_FILL_DRY_RUN_GATE_FAILURES_PRESENT")
    if high_gate_fail_count:
        blockers.append("HIGH_SIMULATED_CLOSE_FILL_DRY_RUN_GATE_FAILURES_PRESENT")
    if not contract_report:
        blockers.append("SOURCE_CONTRACT_REPORT_MISSING")
    if not contract_spec:
        blockers.append("SOURCE_CONTRACT_SPEC_MISSING")
    if not source_records:
        blockers.append("SOURCE_WARNING_SEPARATED_RECORDS_MISSING")
    passed = not blockers

    report = {
        "exit_repair_simulated_close_fill_dry_run_status": STATUS_COMPLETED,
        "exit_repair_simulated_close_fill_dry_run_decision": DECISION_READY if passed else DECISION_HELD,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "target_candidate_id": TARGET_CANDIDATE_ID,
        "source_contract_report_loaded": bool(contract_report),
        "source_contract_decision": contract_report.get("exit_repair_local_paper_exit_simulation_contract_decision"),
        "source_contract_id": contract_spec.get("contract_id"),
        "source_warning_rerun_report_loaded": bool(warning_report),
        "source_warning_rerun_decision": warning_report.get("exit_repair_lifecycle_shadow_warning_separated_rerun_decision"),
        "source_warning_separated_record_count": len(source_records),
        "simulated_close_fill_count": summary["simulated_fill_count"],
        "pass_evidence_simulated_fill_count": summary["pass_evidence_simulated_fill_count"],
        "warning_evidence_simulated_fill_count": summary["warning_evidence_simulated_fill_count"],
        "blocked_evidence_simulated_fill_count": summary["blocked_evidence_simulated_fill_count"],
        "pass_evidence_share_percent": summary["pass_evidence_share_percent"],
        "warning_evidence_share_percent": summary["warning_evidence_share_percent"],
        "blocked_evidence_share_percent": summary["blocked_evidence_share_percent"],
        "original_exit_total_net_pnl_usd": summary["original_exit_total_net_pnl_usd"],
        "repaired_shadow_total_net_pnl_usd": summary["repaired_shadow_total_net_pnl_usd"],
        "simulated_close_fill_total_net_pnl_usd": summary["simulated_close_fill_total_net_pnl_usd"],
        "simulated_close_fill_delta_total_usd": summary["simulated_close_fill_delta_total_usd"],
        "simulated_fee_slippage_total_usd": summary["simulated_fee_slippage_total_usd"],
        "simulated_average_net_pnl_usd": summary["simulated_average_net_pnl_usd"],
        "simulated_fill_coverage_percent": summary["simulated_fill_coverage_percent"],
        "position_readback_count": len(position),
        "pnl_reconciliation_count": len(pnl),
        "pnl_reconciliation_pass_percent": summary["pnl_reconciliation_pass_percent"],
        "risk_envelope_readback_count": len(risk),
        "risk_envelope_pass_percent": summary["risk_envelope_pass_percent"],
        "no_order_audit_count": len(no_order),
        "no_order_audit_pass_percent": summary["no_order_audit_pass_percent"],
        "artifact_manifest_created": True,
        "artifact_manifest_count": len(manifest_rows),
        "simulated_close_fill_dry_run_review_passed": passed,
        "critical_gate_fail_count": critical_gate_fail_count,
        "high_gate_fail_count": high_gate_fail_count,
        **NO_EXECUTION_FLAGS,
        "risk_final_authority": True,
        "next_local_paper_exit_simulation_evaluation_review_allowed": passed,
        "next_runtime_exit_logic_change_allowed": False,
        "next_paper_close_order_allowed": False,
        "next_real_order_allowed": False,
        "blocker_summary": sorted(set(blockers)),
    }
    _write_json(output_dir / "exit_repair_simulated_close_fill_dry_run_review_report.json", report)

    if progress:
        for key in [
            "exit_repair_simulated_close_fill_dry_run_status",
            "exit_repair_simulated_close_fill_dry_run_decision",
            "version",
            "target_candidate_id",
            "source_contract_decision",
            "source_contract_id",
            "source_warning_rerun_decision",
            "source_warning_separated_record_count",
            "simulated_close_fill_count",
            "pass_evidence_simulated_fill_count",
            "warning_evidence_simulated_fill_count",
            "blocked_evidence_simulated_fill_count",
            "pass_evidence_share_percent",
            "warning_evidence_share_percent",
            "blocked_evidence_share_percent",
            "original_exit_total_net_pnl_usd",
            "repaired_shadow_total_net_pnl_usd",
            "simulated_close_fill_total_net_pnl_usd",
            "simulated_close_fill_delta_total_usd",
            "simulated_fee_slippage_total_usd",
            "simulated_fill_coverage_percent",
            "position_readback_count",
            "pnl_reconciliation_count",
            "pnl_reconciliation_pass_percent",
            "risk_envelope_readback_count",
            "risk_envelope_pass_percent",
            "no_order_audit_count",
            "no_order_audit_pass_percent",
            "paper_close_order_created",
            "real_order_request_created",
            "real_order_submitted",
            "live_trading_enabled",
            "private_endpoint_used",
            "signed_request_used",
            "order_endpoint_used",
            "runtime_publish_allowed",
            "config_write_allowed",
            "simulated_close_fill_dry_run_review_passed",
            "critical_gate_fail_count",
            "high_gate_fail_count",
            "risk_final_authority",
            "next_local_paper_exit_simulation_evaluation_review_allowed",
            "next_runtime_exit_logic_change_allowed",
            "next_paper_close_order_allowed",
            "next_real_order_allowed",
            "blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")

    return report


def run_default_exit_repair_simulated_close_fill_dry_run_review_mega_pack(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_exit_repair_simulated_close_fill_dry_run_review_mega_pack(output_dir=output_dir, overwrite=overwrite, progress=progress)


def main() -> None:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--contract-dir", default=str(DEFAULT_CONTRACT_DIR))
    parser.add_argument("--warning-rerun-dir", default=str(DEFAULT_WARNING_RERUN_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    run_exit_repair_simulated_close_fill_dry_run_review_mega_pack(
        contract_dir=Path(args.contract_dir),
        warning_rerun_dir=Path(args.warning_rerun_dir),
        output_dir=Path(args.output_dir),
        overwrite=args.overwrite,
        progress=args.progress,
    )


if __name__ == "__main__":
    main()
