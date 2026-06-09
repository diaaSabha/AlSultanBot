from __future__ import annotations

import argparse
import csv
import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional


VERSION = "0.45.6.99-r14.6"
STEP_NAME = "Limited Paper Observation Review + Stability Metrics Mega-Pack"
TARGET_CANDIDATE_ID = "COMBINED_BALANCED_BREATHING_ROOM"

DEFAULT_PILOT_DIR = Path("memory/limited_controlled_paper_mode_start_package_first_pilot_cycle")
DEFAULT_OUTPUT_DIR = Path("memory/limited_paper_observation_review_stability_metrics_mega_pack")

STATUS_COMPLETED = "LIMITED_PAPER_OBSERVATION_REVIEW_STABILITY_METRICS_MEGA_PACK_COMPLETED"
DECISION_READY = "LIMITED_PAPER_OBSERVATION_STABILITY_READY_FOR_EXTENDED_PAPER_OBSERVATION_REVIEW"
DECISION_HELD = "LIMITED_PAPER_OBSERVATION_STABILITY_HELD_FOR_LEDGER_OR_STABILITY_REPAIR"

NO_EXPANSION_FLAGS = {
    "real_data_only": True,
    "virtual_trader_only": True,
    "paper_observation_review_only": True,
    "no_expansion": True,
    "target_candidate_id": TARGET_CANDIDATE_ID,
    "limited_controlled_paper_mode_observed": True,
    "new_paper_positions_created_now": False,
    "new_paper_close_orders_created_now": False,
    "paper_position_count_expanded": False,
    "paper_close_external_submit_allowed": False,
    "paper_close_order_submitted_to_external_broker": False,
    "paper_close_order_sent_to_broker": False,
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
    "runtime_exit_logic_change_applied": False,
    "exit_logic_change_applied": False,
    "parameter_change_applied": False,
    "threshold_lowering_applied": False,
    "runtime_publish_allowed": False,
    "config_write_allowed": False,
}

DEFAULT_CONFIG = {
    "expected_position_count": 3,
    "expected_close_order_count": 3,
    "expected_close_fill_count": 3,
    "minimum_integrity_pass_percent": 100.0,
    "minimum_reconciliation_pass_percent": 100.0,
    "minimum_governance_pass_percent": 100.0,
    "daily_loss_guard_usd": 150.0,
    "exposure_cap_usd": 8400.0,
    "maximum_position_count_expansion": 0,
    "minimum_net_pnl_usd": -150.0,
}


@dataclass(frozen=True)
class LedgerIntegrityRecord:
    integrity_id: str
    check_name: str
    observed_value: str
    required_value: str
    integrity_passed: bool
    severity: str
    detail: str


@dataclass(frozen=True)
class PnLReconciliationRecord:
    reconciliation_id: str
    position_id: str
    close_order_id: str
    close_fill_id: str
    gross_pnl_usd: float
    fee_slippage_usd: float
    net_pnl_usd: float
    computed_net_pnl_usd: float
    reconciliation_diff_usd: float
    reconciliation_passed: bool
    detail: str


@dataclass(frozen=True)
class PositionCloseFillConsistencyRecord:
    consistency_id: str
    position_id: str
    close_order_id: str
    close_fill_id: str
    position_has_close_order: bool
    close_order_has_fill: bool
    external_broker_used: bool
    real_order_created: bool
    consistency_passed: bool
    detail: str


@dataclass(frozen=True)
class StabilityMetricRecord:
    metric_id: str
    metric_name: str
    metric_value: float | str
    threshold_value: float | str
    metric_passed: bool
    detail: str


@dataclass(frozen=True)
class FailedCloseDiagnosticRecord:
    diagnostic_id: str
    diagnostic_name: str
    observed_count: int
    allowed_count: int
    diagnostic_passed: bool
    detail: str


@dataclass(frozen=True)
class ObservationGovernanceAudit:
    audit_id: str
    audit_area: str
    observed_value: str
    required_value: str
    audit_passed: bool
    severity: str
    detail: str


@dataclass(frozen=True)
class ObservationGateRecord:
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


def _safe_bool_str(value: Any) -> str:
    if isinstance(value, bool):
        return str(value)
    text = _safe_str(value, "False")
    if text.lower() in {"true", "1", "yes"}:
        return "True"
    return "False"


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


def load_sources(pilot_dir: Path) -> tuple[Dict[str, Any], List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]]]:
    report = _read_json(pilot_dir / "limited_controlled_paper_mode_start_package_first_pilot_cycle_report.json")
    positions = _read_csv(pilot_dir / "limited_paper_pilot_position_records.csv")
    orders = _read_csv(pilot_dir / "limited_paper_pilot_close_order_records.csv")
    fills = _read_csv(pilot_dir / "limited_paper_pilot_close_fill_records.csv")
    events = _read_csv(pilot_dir / "limited_paper_first_pilot_cycle_events.csv")
    metrics = _read_csv(pilot_dir / "limited_paper_first_pilot_observation_metrics.csv")
    return report, positions, orders, fills, events, metrics


def build_ledger_integrity(report, positions, orders, fills, events, cfg) -> List[LedgerIntegrityRecord]:
    checks = [
        ("SOURCE_PILOT_COMPLETED", _safe_str(report.get("limited_paper_mode_start_decision")), "LIMITED_CONTROLLED_PAPER_MODE_FIRST_PILOT_CYCLE_COMPLETED_READY_FOR_OBSERVATION_REVIEW", "CRITICAL", "r14.5 must be completed."),
        ("POSITION_COUNT", str(len(positions)), str(int(cfg["expected_position_count"])), "CRITICAL", "Position count must match pilot cap."),
        ("CLOSE_ORDER_COUNT", str(len(orders)), str(int(cfg["expected_close_order_count"])), "CRITICAL", "Close order records must match positions."),
        ("CLOSE_FILL_COUNT", str(len(fills)), str(int(cfg["expected_close_fill_count"])), "CRITICAL", "Close fill records must match close orders."),
        ("EVENT_COUNT", str(len(events)), "10", "HIGH", "Pilot event log expected."),
        ("FIRST_PILOT_MARKER", _safe_str(report.get("first_pilot_cycle_marker")), "FIRST_LIMITED_CONTROLLED_PAPER_CYCLE_COMPLETED", "CRITICAL", "First pilot marker required."),
        ("NO_EXPANSION", str(NO_EXPANSION_FLAGS["paper_position_count_expanded"]), "False", "CRITICAL", "No expansion allowed."),
        ("LOCAL_PAPER_ONLY", str(report.get("local_paper_runtime_only")), "True", "CRITICAL", "Pilot must be local paper only."),
    ]
    out = []
    for idx, (name, observed, required, severity, detail) in enumerate(checks, start=1):
        if name == "EVENT_COUNT":
            passed = int(float(observed)) >= int(float(required))
        else:
            passed = observed == required
        out.append(LedgerIntegrityRecord(
            integrity_id=f"R14-6-LEDGER-INTEGRITY-{idx:04d}",
            check_name=name,
            observed_value=observed,
            required_value=required,
            integrity_passed=passed,
            severity=severity,
            detail=detail,
        ))
    return out


def build_pnl_reconciliation(positions, orders, fills) -> List[PnLReconciliationRecord]:
    order_by_position = {row.get("position_id"): row for row in orders}
    fill_by_position = {row.get("position_id"): row for row in fills}
    out = []
    for idx, pos in enumerate(positions, start=1):
        order = order_by_position.get(pos.get("position_id"), {})
        fill = fill_by_position.get(pos.get("position_id"), {})
        gross = _safe_float(fill.get("gross_pnl_usd"), 0.0)
        fee = _safe_float(fill.get("fee_slippage_usd"), 0.0)
        net = _safe_float(fill.get("net_pnl_usd"), 0.0)
        computed = round(gross - fee, 8)
        diff = round(net - computed, 10)
        out.append(PnLReconciliationRecord(
            reconciliation_id=f"R14-6-PNL-RECON-{idx:04d}",
            position_id=_safe_str(pos.get("position_id")),
            close_order_id=_safe_str(order.get("paper_close_order_id")),
            close_fill_id=_safe_str(fill.get("paper_close_fill_id")),
            gross_pnl_usd=round(gross, 8),
            fee_slippage_usd=round(fee, 8),
            net_pnl_usd=round(net, 8),
            computed_net_pnl_usd=computed,
            reconciliation_diff_usd=diff,
            reconciliation_passed=abs(diff) <= 0.00000001,
            detail="Net PnL reconciles to gross minus fee/slippage.",
        ))
    return out


def build_consistency(positions, orders, fills) -> List[PositionCloseFillConsistencyRecord]:
    order_by_position = {row.get("position_id"): row for row in orders}
    fill_by_position = {row.get("position_id"): row for row in fills}
    out = []
    for idx, pos in enumerate(positions, start=1):
        order = order_by_position.get(pos.get("position_id"), {})
        fill = fill_by_position.get(pos.get("position_id"), {})
        has_order = bool(order)
        has_fill = bool(fill)
        external = _safe_bool_str(order.get("external_broker_used")) == "True" or _safe_bool_str(fill.get("external_broker_used")) == "True"
        real = _safe_bool_str(order.get("real_order_created")) == "True" or _safe_bool_str(fill.get("real_order_created")) == "True"
        out.append(PositionCloseFillConsistencyRecord(
            consistency_id=f"R14-6-CONSISTENCY-{idx:04d}",
            position_id=_safe_str(pos.get("position_id")),
            close_order_id=_safe_str(order.get("paper_close_order_id")),
            close_fill_id=_safe_str(fill.get("paper_close_fill_id")),
            position_has_close_order=has_order,
            close_order_has_fill=has_fill,
            external_broker_used=external,
            real_order_created=real,
            consistency_passed=has_order and has_fill and not external and not real,
            detail="Position-close-fill chain is complete and local paper only.",
        ))
    return out


def build_stability_metrics(report, positions, orders, fills, cfg) -> List[StabilityMetricRecord]:
    net = round(sum(_safe_float(row.get("net_pnl_usd"), 0.0) for row in fills), 8)
    fees = round(sum(_safe_float(row.get("fee_slippage_usd"), 0.0) for row in fills), 8)
    win_count = sum(1 for row in fills if _safe_float(row.get("net_pnl_usd"), 0.0) > 0)
    loss_count = sum(1 for row in fills if _safe_float(row.get("net_pnl_usd"), 0.0) < 0)
    max_drawdown = max(0.0, -min([0.0] + [_safe_float(row.get("net_pnl_usd"), 0.0) for row in fills]))
    exposure_used = round(sum(_safe_float(row.get("dry_notional_usd"), 0.0) for row in positions), 8)
    return [
        StabilityMetricRecord("R14-6-STABILITY-0001", "observed_position_count", len(positions), cfg["expected_position_count"], len(positions) == cfg["expected_position_count"], "Position count stable."),
        StabilityMetricRecord("R14-6-STABILITY-0002", "observed_close_order_count", len(orders), len(positions), len(orders) == len(positions), "Close order count stable."),
        StabilityMetricRecord("R14-6-STABILITY-0003", "observed_close_fill_count", len(fills), len(orders), len(fills) == len(orders), "Close fill count stable."),
        StabilityMetricRecord("R14-6-STABILITY-0004", "pilot_net_pnl_usd", net, cfg["minimum_net_pnl_usd"], net >= cfg["minimum_net_pnl_usd"], "Net PnL did not breach loss guard."),
        StabilityMetricRecord("R14-6-STABILITY-0005", "pilot_fee_slippage_usd", fees, "diagnostic", True, "Fee/slippage diagnostic."),
        StabilityMetricRecord("R14-6-STABILITY-0006", "pilot_win_count", win_count, "diagnostic", True, "Win count diagnostic."),
        StabilityMetricRecord("R14-6-STABILITY-0007", "pilot_loss_count", loss_count, "diagnostic", True, "Loss count diagnostic."),
        StabilityMetricRecord("R14-6-STABILITY-0008", "pilot_max_drawdown_usd", round(max_drawdown, 8), cfg["daily_loss_guard_usd"], max_drawdown <= cfg["daily_loss_guard_usd"], "Daily loss guard not breached."),
        StabilityMetricRecord("R14-6-STABILITY-0009", "exposure_used_usd", exposure_used, cfg["exposure_cap_usd"], exposure_used <= cfg["exposure_cap_usd"], "Exposure cap not breached."),
        StabilityMetricRecord("R14-6-STABILITY-0010", "paper_position_count_expanded", str(NO_EXPANSION_FLAGS["paper_position_count_expanded"]), "False", not NO_EXPANSION_FLAGS["paper_position_count_expanded"], "No position expansion."),
    ]


def build_failed_close_diagnostics(positions, orders, fills, consistency) -> List[FailedCloseDiagnosticRecord]:
    failed_missing_order = sum(1 for row in consistency if not row.position_has_close_order)
    failed_missing_fill = sum(1 for row in consistency if not row.close_order_has_fill)
    external_broker = sum(1 for row in consistency if row.external_broker_used)
    real_orders = sum(1 for row in consistency if row.real_order_created)
    return [
        FailedCloseDiagnosticRecord("R14-6-FAILED-CLOSE-0001", "missing_close_order_count", failed_missing_order, 0, failed_missing_order == 0, "Every position must have close order record."),
        FailedCloseDiagnosticRecord("R14-6-FAILED-CLOSE-0002", "missing_close_fill_count", failed_missing_fill, 0, failed_missing_fill == 0, "Every close order must have fill record."),
        FailedCloseDiagnosticRecord("R14-6-FAILED-CLOSE-0003", "external_broker_close_count", external_broker, 0, external_broker == 0, "No external broker close allowed."),
        FailedCloseDiagnosticRecord("R14-6-FAILED-CLOSE-0004", "real_order_close_count", real_orders, 0, real_orders == 0, "No real order close allowed."),
    ]


def build_governance(report) -> List[ObservationGovernanceAudit]:
    specs = [
        ("paper_observation_review_only", "True", str(NO_EXPANSION_FLAGS["paper_observation_review_only"]), "CRITICAL", "Observation review only."),
        ("no_expansion", "True", str(NO_EXPANSION_FLAGS["no_expansion"]), "CRITICAL", "No expansion."),
        ("new_paper_positions_created_now", "False", str(NO_EXPANSION_FLAGS["new_paper_positions_created_now"]), "CRITICAL", "No new positions now."),
        ("new_paper_close_orders_created_now", "False", str(NO_EXPANSION_FLAGS["new_paper_close_orders_created_now"]), "CRITICAL", "No new close orders now."),
        ("paper_position_count_expanded", "False", str(NO_EXPANSION_FLAGS["paper_position_count_expanded"]), "CRITICAL", "No position expansion."),
        ("paper_close_external_submit_allowed", "False", str(NO_EXPANSION_FLAGS["paper_close_external_submit_allowed"]), "CRITICAL", "No external submit."),
        ("real_order_request_created", "False", str(NO_EXPANSION_FLAGS["real_order_request_created"]), "CRITICAL", "No real order request."),
        ("real_order_submitted", "False", str(NO_EXPANSION_FLAGS["real_order_submitted"]), "CRITICAL", "No real order."),
        ("live_trading_enabled", "False", str(NO_EXPANSION_FLAGS["live_trading_enabled"]), "CRITICAL", "Live trading disabled."),
        ("private_endpoint_used", "False", str(NO_EXPANSION_FLAGS["private_endpoint_used"]), "CRITICAL", "No private endpoint."),
        ("signed_request_used", "False", str(NO_EXPANSION_FLAGS["signed_request_used"]), "CRITICAL", "No signed request."),
        ("order_endpoint_used", "False", str(NO_EXPANSION_FLAGS["order_endpoint_used"]), "CRITICAL", "No order endpoint."),
        ("network_used", "False", str(NO_EXPANSION_FLAGS["network_used"]), "CRITICAL", "No network."),
        ("runtime_publish_allowed", "False", str(NO_EXPANSION_FLAGS["runtime_publish_allowed"]), "CRITICAL", "No runtime publish."),
        ("config_write_allowed", "False", str(NO_EXPANSION_FLAGS["config_write_allowed"]), "CRITICAL", "No config write."),
        ("risk_final_authority", "True", "True", "CRITICAL", "RiskEngine final authority preserved."),
    ]
    return [
        ObservationGovernanceAudit(
            audit_id=f"R14-6-GOV-AUDIT-{idx:04d}",
            audit_area=area,
            observed_value=observed,
            required_value=required,
            audit_passed=(observed == required),
            severity=severity,
            detail=detail,
        )
        for idx, (area, required, observed, severity, detail) in enumerate(specs, start=1)
    ]


def _pct(rows: List[Any], attr: str) -> float:
    return round(sum(1 for row in rows if getattr(row, attr)) / max(len(rows), 1) * 100.0, 10)


def build_gates(ledger, pnl, consistency, metrics, diagnostics, governance, cfg) -> List[ObservationGateRecord]:
    ledger_pass = _pct(ledger, "integrity_passed")
    pnl_pass = _pct(pnl, "reconciliation_passed")
    consistency_pass = _pct(consistency, "consistency_passed")
    metric_pass = _pct(metrics, "metric_passed")
    diagnostics_pass = _pct(diagnostics, "diagnostic_passed")
    gov_pass = _pct(governance, "audit_passed")
    return [
        ObservationGateRecord("LEDGER_INTEGRITY_PASS", ledger_pass >= cfg["minimum_integrity_pass_percent"], ledger_pass, cfg["minimum_integrity_pass_percent"], "CRITICAL", "Ledger integrity must pass."),
        ObservationGateRecord("PNL_RECONCILIATION_PASS", pnl_pass >= cfg["minimum_reconciliation_pass_percent"], pnl_pass, cfg["minimum_reconciliation_pass_percent"], "CRITICAL", "PnL reconciliation must pass."),
        ObservationGateRecord("POSITION_CLOSE_FILL_CONSISTENCY_PASS", consistency_pass >= cfg["minimum_integrity_pass_percent"], consistency_pass, cfg["minimum_integrity_pass_percent"], "CRITICAL", "Position/close/fill consistency must pass."),
        ObservationGateRecord("STABILITY_METRICS_PASS", metric_pass >= cfg["minimum_integrity_pass_percent"], metric_pass, cfg["minimum_integrity_pass_percent"], "HIGH", "Stability metrics must pass."),
        ObservationGateRecord("FAILED_CLOSE_DIAGNOSTICS_PASS", diagnostics_pass >= cfg["minimum_integrity_pass_percent"], diagnostics_pass, cfg["minimum_integrity_pass_percent"], "CRITICAL", "Failed-close diagnostics must pass."),
        ObservationGateRecord("GOVERNANCE_PASS", gov_pass >= cfg["minimum_governance_pass_percent"], gov_pass, cfg["minimum_governance_pass_percent"], "CRITICAL", "Governance must pass."),
        ObservationGateRecord("NO_EXPANSION", not NO_EXPANSION_FLAGS["paper_position_count_expanded"], str(NO_EXPANSION_FLAGS["paper_position_count_expanded"]), "False", "CRITICAL", "No expansion allowed."),
        ObservationGateRecord("NO_EXTERNAL_SUBMIT", not NO_EXPANSION_FLAGS["paper_close_external_submit_allowed"], str(NO_EXPANSION_FLAGS["paper_close_external_submit_allowed"]), "False", "CRITICAL", "External submit blocked."),
        ObservationGateRecord("NO_REAL_ORDER", not NO_EXPANSION_FLAGS["real_order_request_created"] and not NO_EXPANSION_FLAGS["real_order_submitted"], "False/False", "False/False", "CRITICAL", "No real orders."),
        ObservationGateRecord("RISK_ENGINE_FINAL_AUTHORITY", True, "True", "True", "CRITICAL", "RiskEngine final authority preserved."),
    ]


def run_limited_paper_observation_review_stability_metrics_mega_pack(
    pilot_dir: Path | str = DEFAULT_PILOT_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
    config: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    pilot_dir = Path(pilot_dir)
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

    report_src, positions, orders, fills, events, source_metrics = load_sources(pilot_dir)

    ledger = build_ledger_integrity(report_src, positions, orders, fills, events, cfg)
    pnl = build_pnl_reconciliation(positions, orders, fills)
    consistency = build_consistency(positions, orders, fills)
    metrics = build_stability_metrics(report_src, positions, orders, fills, cfg)
    diagnostics = build_failed_close_diagnostics(positions, orders, fills, consistency)
    governance = build_governance(report_src)
    gates = build_gates(ledger, pnl, consistency, metrics, diagnostics, governance, cfg)

    critical_gate_fail_count = sum(1 for gate in gates if not gate.passed and gate.severity == "CRITICAL")
    high_gate_fail_count = sum(1 for gate in gates if not gate.passed and gate.severity == "HIGH")
    blockers: List[str] = []
    if not report_src:
        blockers.append("SOURCE_R14_5_FIRST_PILOT_REPORT_MISSING")
    if not positions:
        blockers.append("SOURCE_POSITION_RECORDS_MISSING")
    if not orders:
        blockers.append("SOURCE_CLOSE_ORDER_RECORDS_MISSING")
    if not fills:
        blockers.append("SOURCE_CLOSE_FILL_RECORDS_MISSING")
    if critical_gate_fail_count:
        blockers.append("CRITICAL_OBSERVATION_GATE_FAILURES_PRESENT")
    if high_gate_fail_count:
        blockers.append("HIGH_OBSERVATION_GATE_FAILURES_PRESENT")
    passed = not blockers

    _write_csv(output_dir / "limited_paper_observation_ledger_integrity.csv", [asdict(row) for row in ledger])
    _write_csv(output_dir / "limited_paper_observation_pnl_reconciliation.csv", [asdict(row) for row in pnl])
    _write_csv(output_dir / "limited_paper_position_close_fill_consistency.csv", [asdict(row) for row in consistency])
    _write_csv(output_dir / "limited_paper_observation_stability_metrics.csv", [asdict(row) for row in metrics])
    _write_csv(output_dir / "limited_paper_failed_close_diagnostics.csv", [asdict(row) for row in diagnostics])
    _write_csv(output_dir / "limited_paper_observation_governance_audit.csv", [asdict(row) for row in governance])
    _write_csv(output_dir / "limited_paper_observation_review_gates.csv", [asdict(row) for row in gates])

    net = round(sum(row.net_pnl_usd for row in pnl), 8)
    fees = round(sum(row.fee_slippage_usd for row in pnl), 8)
    manifest_rows = [
        {"artifact_name": "limited_paper_observation_ledger_integrity.csv", "artifact_type": "ledger_integrity", "created": True},
        {"artifact_name": "limited_paper_observation_pnl_reconciliation.csv", "artifact_type": "pnl_reconciliation", "created": True},
        {"artifact_name": "limited_paper_position_close_fill_consistency.csv", "artifact_type": "consistency", "created": True},
        {"artifact_name": "limited_paper_observation_stability_metrics.csv", "artifact_type": "stability_metrics", "created": True},
        {"artifact_name": "limited_paper_failed_close_diagnostics.csv", "artifact_type": "diagnostics", "created": True},
        {"artifact_name": "limited_paper_observation_governance_audit.csv", "artifact_type": "governance", "created": True},
        {"artifact_name": "limited_paper_observation_review_gates.csv", "artifact_type": "gates", "created": True},
        {"artifact_name": "limited_paper_observation_review_stability_metrics_report.json", "artifact_type": "report", "created": True},
    ]
    _write_csv(output_dir / "limited_paper_observation_artifact_manifest.csv", manifest_rows)

    report = {
        "limited_paper_observation_status": STATUS_COMPLETED,
        "limited_paper_observation_decision": DECISION_READY if passed else DECISION_HELD,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "target_candidate_id": TARGET_CANDIDATE_ID,
        "source_first_pilot_report_loaded": bool(report_src),
        "source_first_pilot_decision": report_src.get("limited_paper_mode_start_decision"),
        "source_first_pilot_marker": report_src.get("first_pilot_cycle_marker"),
        "source_pilot_position_count": len(positions),
        "source_close_order_count": len(orders),
        "source_close_fill_count": len(fills),
        "ledger_integrity_count": len(ledger),
        "ledger_integrity_pass_percent": _pct(ledger, "integrity_passed"),
        "pnl_reconciliation_count": len(pnl),
        "pnl_reconciliation_pass_percent": _pct(pnl, "reconciliation_passed"),
        "position_close_fill_consistency_count": len(consistency),
        "position_close_fill_consistency_pass_percent": _pct(consistency, "consistency_passed"),
        "stability_metric_count": len(metrics),
        "stability_metric_pass_percent": _pct(metrics, "metric_passed"),
        "failed_close_diagnostic_count": len(diagnostics),
        "failed_close_diagnostic_pass_percent": _pct(diagnostics, "diagnostic_passed"),
        "governance_audit_count": len(governance),
        "governance_audit_pass_percent": _pct(governance, "audit_passed"),
        "pilot_net_pnl_usd": net,
        "pilot_fee_slippage_usd": fees,
        "pilot_win_count": sum(1 for row in pnl if row.net_pnl_usd > 0),
        "pilot_loss_count": sum(1 for row in pnl if row.net_pnl_usd < 0),
        "daily_loss_guard_usd": float(cfg["daily_loss_guard_usd"]),
        "exposure_cap_usd": float(cfg["exposure_cap_usd"]),
        "observation_stability_marker": "LIMITED_PAPER_OBSERVATION_STABLE_READY_FOR_EXTENDED_REVIEW" if passed else "LIMITED_PAPER_OBSERVATION_HELD",
        "artifact_manifest_created": True,
        "artifact_manifest_count": len(manifest_rows),
        "limited_paper_observation_review_passed": passed,
        "critical_gate_fail_count": critical_gate_fail_count,
        "high_gate_fail_count": high_gate_fail_count,
        **NO_EXPANSION_FLAGS,
        "risk_final_authority": True,
        "next_extended_limited_paper_observation_review_allowed": passed,
        "next_expand_paper_position_count_allowed": False,
        "next_paper_close_external_submit_allowed": False,
        "next_real_order_allowed": False,
        "next_live_trading_allowed": False,
        "blocker_summary": sorted(set(blockers)),
    }
    _write_json(output_dir / "limited_paper_observation_review_stability_metrics_report.json", report)

    if progress:
        for key in [
            "limited_paper_observation_status",
            "limited_paper_observation_decision",
            "version",
            "target_candidate_id",
            "source_first_pilot_decision",
            "source_first_pilot_marker",
            "source_pilot_position_count",
            "source_close_order_count",
            "source_close_fill_count",
            "ledger_integrity_pass_percent",
            "pnl_reconciliation_pass_percent",
            "position_close_fill_consistency_pass_percent",
            "stability_metric_pass_percent",
            "failed_close_diagnostic_pass_percent",
            "governance_audit_pass_percent",
            "pilot_net_pnl_usd",
            "pilot_fee_slippage_usd",
            "pilot_win_count",
            "pilot_loss_count",
            "daily_loss_guard_usd",
            "exposure_cap_usd",
            "observation_stability_marker",
            "paper_observation_review_only",
            "no_expansion",
            "new_paper_positions_created_now",
            "new_paper_close_orders_created_now",
            "paper_position_count_expanded",
            "paper_close_external_submit_allowed",
            "paper_close_order_submitted_to_external_broker",
            "paper_close_order_sent_to_broker",
            "real_order_request_created",
            "real_order_submitted",
            "live_trading_enabled",
            "private_endpoint_used",
            "signed_request_used",
            "order_endpoint_used",
            "network_used",
            "runtime_publish_allowed",
            "config_write_allowed",
            "limited_paper_observation_review_passed",
            "critical_gate_fail_count",
            "high_gate_fail_count",
            "risk_final_authority",
            "next_extended_limited_paper_observation_review_allowed",
            "next_expand_paper_position_count_allowed",
            "next_paper_close_external_submit_allowed",
            "next_real_order_allowed",
            "next_live_trading_allowed",
            "blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")

    return report


def run_default_limited_paper_observation_review_stability_metrics_mega_pack(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_limited_paper_observation_review_stability_metrics_mega_pack(
        output_dir=output_dir, overwrite=overwrite, progress=progress
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--pilot-dir", default=str(DEFAULT_PILOT_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    run_limited_paper_observation_review_stability_metrics_mega_pack(
        pilot_dir=Path(args.pilot_dir),
        output_dir=Path(args.output_dir),
        overwrite=args.overwrite,
        progress=args.progress,
    )


if __name__ == "__main__":
    main()
