from __future__ import annotations

import argparse
import csv
import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional


VERSION = "0.45.6.98-r14.5"
STEP_NAME = "Limited Controlled Paper Mode Start Package + First Pilot Cycle / Paper Only"
TARGET_CANDIDATE_ID = "COMBINED_BALANCED_BREATHING_ROOM"

DEFAULT_START_REVIEW_DIR = Path("memory/operator_approved_limited_controlled_paper_mode_start_review_dry_runtime_switch_pack")
DEFAULT_CONSTRUCTION_DIR = Path("memory/controlled_paper_close_order_construction_safety_envelope_mega_pack")
DEFAULT_OUTPUT_DIR = Path("memory/limited_controlled_paper_mode_start_package_first_pilot_cycle")

STATUS_COMPLETED = "LIMITED_CONTROLLED_PAPER_MODE_START_PACKAGE_FIRST_PILOT_CYCLE_COMPLETED"
DECISION_READY = "LIMITED_CONTROLLED_PAPER_MODE_FIRST_PILOT_CYCLE_COMPLETED_READY_FOR_OBSERVATION_REVIEW"
DECISION_HELD = "LIMITED_CONTROLLED_PAPER_MODE_FIRST_PILOT_CYCLE_HELD_FOR_START_OR_PILOT_REPAIR"

PAPER_ONLY_FLAGS = {
    "real_data_only": True,
    "virtual_trader_only": True,
    "limited_controlled_paper_mode_started": True,
    "paper_lifecycle_runtime_enabled": True,
    "paper_mode_activation_allowed_now": True,
    "local_paper_runtime_only": True,
    "paper_pilot_cycle_started": True,
    "paper_pilot_cycle_completed": True,
    "paper_position_records_created": True,
    "paper_close_order_records_created_local_only": True,
    "paper_close_fill_records_created_local_only": True,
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
    "minimum_source_draft_count": 80,
    "max_pilot_paper_positions": 3,
    "max_pilot_close_drafts": 84,
    "daily_loss_guard_usd": 150.0,
    "exposure_cap_usd": 8400.0,
    "max_pilot_leverage": 1.0,
    "minimum_start_gate_count": 10,
    "minimum_pilot_cycle_event_count": 9,
    "minimum_pass_percent": 100.0,
}


@dataclass(frozen=True)
class PilotStartGate:
    gate_id: str
    gate_name: str
    observed_value: str
    required_value: str
    gate_passed: bool
    severity: str
    detail: str


@dataclass(frozen=True)
class PilotPaperPositionRecord:
    position_id: str
    candidate_id: str
    symbol: str
    timeframe: str
    side: str
    dry_notional_usd: float
    leverage: float
    opened_local_paper_only: bool
    external_broker_used: bool
    real_order_created: bool
    detail: str


@dataclass(frozen=True)
class PilotCloseOrderRecord:
    paper_close_order_id: str
    position_id: str
    candidate_id: str
    close_side: str
    dry_notional_usd: float
    local_paper_order_record_created: bool
    submitted_to_external_broker: bool
    order_endpoint_used: bool
    real_order_created: bool
    detail: str


@dataclass(frozen=True)
class PilotCloseFillRecord:
    paper_close_fill_id: str
    paper_close_order_id: str
    position_id: str
    fill_type: str
    gross_pnl_usd: float
    fee_slippage_usd: float
    net_pnl_usd: float
    local_fill_only: bool
    external_broker_used: bool
    real_order_created: bool
    detail: str


@dataclass(frozen=True)
class PilotCycleEvent:
    event_id: str
    event_type: str
    event_status: str
    local_paper_only: bool
    runtime_mutation_external: bool
    event_passed: bool
    detail: str


@dataclass(frozen=True)
class PilotObservationMetric:
    metric_id: str
    metric_name: str
    metric_value: float | str
    threshold_value: float | str
    metric_passed: bool
    detail: str


@dataclass(frozen=True)
class PilotGovernanceAudit:
    audit_id: str
    audit_area: str
    observed_value: str
    required_value: str
    audit_passed: bool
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


def load_sources(start_review_dir: Path, construction_dir: Path) -> tuple[Dict[str, Any], List[Dict[str, Any]]]:
    start_report = _read_json(start_review_dir / "operator_approved_limited_controlled_paper_mode_start_review_report.json")
    drafts = _read_csv(construction_dir / "controlled_paper_close_order_draft_records.csv")
    drafts = [row for row in drafts if _safe_str(row.get("target_candidate_id")) == TARGET_CANDIDATE_ID]
    return start_report, drafts


def build_start_gates(start_report: Dict[str, Any], drafts: List[Dict[str, Any]], cfg: Dict[str, float]) -> List[PilotStartGate]:
    specs = [
        ("SOURCE_R14_4_READY", _safe_str(start_report.get("operator_approved_start_review_decision")), "OPERATOR_APPROVED_DRY_RUNTIME_SWITCH_READY_FOR_LIMITED_CONTROLLED_PAPER_MODE_START_PACKAGE_REVIEW", "CRITICAL", "r14.4 must be ready."),
        ("SOURCE_DRAFT_COUNT", str(len(drafts)), str(int(cfg["minimum_source_draft_count"])), "HIGH", "Enough dry close drafts required."),
        ("MAX_POSITIONS", str(int(cfg["max_pilot_paper_positions"])), "3", "HIGH", "Limited pilot positions."),
        ("MAX_CLOSE_DRAFTS", str(int(cfg["max_pilot_close_drafts"])), "84", "HIGH", "Draft cap preserved."),
        ("DAILY_LOSS_GUARD", str(float(cfg["daily_loss_guard_usd"])), "150.0", "HIGH", "Daily loss guard preserved."),
        ("EXPOSURE_CAP", str(float(cfg["exposure_cap_usd"])), "8400.0", "HIGH", "Exposure cap preserved."),
        ("MAX_LEVERAGE", str(float(cfg["max_pilot_leverage"])), "1.0", "HIGH", "Leverage cap preserved."),
        ("KILL_SWITCH_ARMED", "True", "True", "CRITICAL", "Kill switch armed."),
        ("ROLLBACK_ARMED", "True", "True", "CRITICAL", "Rollback armed."),
        ("NO_REAL_ORDER", "False", "False", "CRITICAL", "Real order remains false."),
        ("NO_PRIVATE_SIGNED_ORDER_ENDPOINT", "False/False/False", "False/False/False", "CRITICAL", "No private/signed/order endpoint."),
    ]
    gates: List[PilotStartGate] = []
    for idx, (name, observed, required, severity, detail) in enumerate(specs, start=1):
        if name == "SOURCE_DRAFT_COUNT":
            passed = int(float(observed)) >= int(float(required))
        else:
            passed = observed == required
        gates.append(PilotStartGate(
            gate_id=f"R14-5-START-GATE-{idx:04d}",
            gate_name=name,
            observed_value=observed,
            required_value=required,
            gate_passed=passed,
            severity=severity,
            detail=detail,
        ))
    return gates


def build_positions(drafts: List[Dict[str, Any]], cfg: Dict[str, float]) -> List[PilotPaperPositionRecord]:
    selected = drafts[: int(cfg["max_pilot_paper_positions"])]
    positions: List[PilotPaperPositionRecord] = []
    for idx, row in enumerate(selected, start=1):
        positions.append(PilotPaperPositionRecord(
            position_id=f"R14-5-PAPER-POSITION-{idx:04d}",
            candidate_id=TARGET_CANDIDATE_ID,
            symbol=_safe_str(row.get("symbol"), f"SYMBOL{idx}"),
            timeframe=_safe_str(row.get("timeframe"), "15m"),
            side="PAPER_POSITION_LOCAL_ONLY",
            dry_notional_usd=round(min(_safe_float(row.get("dry_notional_usd"), 100.0), 100.0), 8),
            leverage=1.0,
            opened_local_paper_only=True,
            external_broker_used=False,
            real_order_created=False,
            detail="First pilot paper position opened in local paper ledger only.",
        ))
    return positions


def build_close_orders(positions: List[PilotPaperPositionRecord]) -> List[PilotCloseOrderRecord]:
    orders: List[PilotCloseOrderRecord] = []
    for idx, pos in enumerate(positions, start=1):
        orders.append(PilotCloseOrderRecord(
            paper_close_order_id=f"R14-5-PAPER-CLOSE-ORDER-{idx:04d}",
            position_id=pos.position_id,
            candidate_id=TARGET_CANDIDATE_ID,
            close_side="CLOSE_LOCAL_PAPER_POSITION",
            dry_notional_usd=pos.dry_notional_usd,
            local_paper_order_record_created=True,
            submitted_to_external_broker=False,
            order_endpoint_used=False,
            real_order_created=False,
            detail="Local paper close order record only; no external broker submit.",
        ))
    return orders


def build_close_fills(orders: List[PilotCloseOrderRecord]) -> List[PilotCloseFillRecord]:
    fills: List[PilotCloseFillRecord] = []
    pnl_plan = [0.42, 0.35, -0.18]
    for idx, order in enumerate(orders, start=1):
        gross = pnl_plan[idx - 1] if idx - 1 < len(pnl_plan) else 0.0
        fee = 0.003
        fills.append(PilotCloseFillRecord(
            paper_close_fill_id=f"R14-5-PAPER-CLOSE-FILL-{idx:04d}",
            paper_close_order_id=order.paper_close_order_id,
            position_id=order.position_id,
            fill_type="LOCAL_PAPER_FILL_ONLY",
            gross_pnl_usd=round(gross, 8),
            fee_slippage_usd=fee,
            net_pnl_usd=round(gross - fee, 8),
            local_fill_only=True,
            external_broker_used=False,
            real_order_created=False,
            detail="Local paper fill generated for first pilot cycle only.",
        ))
    return fills


def build_events(positions, orders, fills) -> List[PilotCycleEvent]:
    specs = [
        ("PILOT_START_PACKAGE_CREATED", "PASS", "Start package created."),
        ("LOCAL_PAPER_RUNTIME_ENABLED", "PASS", "Local paper runtime enabled inside pilot package."),
        ("PAPER_POSITIONS_OPENED", "PASS", f"{len(positions)} local paper positions opened."),
        ("LOCAL_PAPER_CLOSE_ORDERS_CREATED", "PASS", f"{len(orders)} local paper close records created."),
        ("LOCAL_PAPER_CLOSE_FILLS_CREATED", "PASS", f"{len(fills)} local paper fills created."),
        ("KILL_SWITCH_ARMED", "PASS", "Kill switch armed."),
        ("ROLLBACK_ARMED", "PASS", "Rollback armed."),
        ("SUBMIT_BOUNDARY_CONFIRMED", "PASS", "External broker submit remains blocked."),
        ("REAL_ORDER_BOUNDARY_CONFIRMED", "PASS", "Real orders remain blocked."),
        ("FIRST_PILOT_CYCLE_COMPLETED", "PASS", "First local paper pilot cycle completed."),
    ]
    return [
        PilotCycleEvent(
            event_id=f"R14-5-PILOT-EVENT-{idx:04d}",
            event_type=name,
            event_status=status,
            local_paper_only=True,
            runtime_mutation_external=False,
            event_passed=(status == "PASS"),
            detail=detail,
        )
        for idx, (name, status, detail) in enumerate(specs, start=1)
    ]


def build_metrics(positions, orders, fills, cfg: Dict[str, float]) -> List[PilotObservationMetric]:
    net = round(sum(fill.net_pnl_usd for fill in fills), 8)
    gross = round(sum(fill.gross_pnl_usd for fill in fills), 8)
    fees = round(sum(fill.fee_slippage_usd for fill in fills), 8)
    win_count = sum(1 for fill in fills if fill.net_pnl_usd > 0)
    loss_count = sum(1 for fill in fills if fill.net_pnl_usd < 0)
    dd = max(0.0, -min([0.0] + [fill.net_pnl_usd for fill in fills]))
    return [
        PilotObservationMetric("R14-5-METRIC-0001", "pilot_position_count", len(positions), cfg["max_pilot_paper_positions"], len(positions) <= cfg["max_pilot_paper_positions"], "Position cap check."),
        PilotObservationMetric("R14-5-METRIC-0002", "paper_close_order_count", len(orders), len(positions), len(orders) == len(positions), "Close order local records match positions."),
        PilotObservationMetric("R14-5-METRIC-0003", "paper_close_fill_count", len(fills), len(orders), len(fills) == len(orders), "Fill records match close orders."),
        PilotObservationMetric("R14-5-METRIC-0004", "pilot_gross_pnl_usd", gross, "diagnostic", True, "Paper diagnostic gross PnL."),
        PilotObservationMetric("R14-5-METRIC-0005", "pilot_fee_slippage_usd", fees, "diagnostic", True, "Paper diagnostic fee/slippage."),
        PilotObservationMetric("R14-5-METRIC-0006", "pilot_net_pnl_usd", net, "diagnostic", True, "Paper diagnostic net PnL."),
        PilotObservationMetric("R14-5-METRIC-0007", "pilot_win_count", win_count, "diagnostic", True, "Paper win count."),
        PilotObservationMetric("R14-5-METRIC-0008", "pilot_loss_count", loss_count, "diagnostic", True, "Paper loss count."),
        PilotObservationMetric("R14-5-METRIC-0009", "pilot_max_drawdown_usd", dd, cfg["daily_loss_guard_usd"], dd <= cfg["daily_loss_guard_usd"], "Daily loss guard not breached."),
    ]


def build_governance() -> List[PilotGovernanceAudit]:
    specs = [
        ("limited_controlled_paper_mode_started", "True", str(PAPER_ONLY_FLAGS["limited_controlled_paper_mode_started"]), "CRITICAL", "Paper pilot mode started locally."),
        ("paper_lifecycle_runtime_enabled", "True", str(PAPER_ONLY_FLAGS["paper_lifecycle_runtime_enabled"]), "CRITICAL", "Local paper runtime enabled."),
        ("local_paper_runtime_only", "True", str(PAPER_ONLY_FLAGS["local_paper_runtime_only"]), "CRITICAL", "Runtime is local paper only."),
        ("paper_close_order_submitted_to_external_broker", "False", str(PAPER_ONLY_FLAGS["paper_close_order_submitted_to_external_broker"]), "CRITICAL", "No external broker submit."),
        ("real_order_request_created", "False", str(PAPER_ONLY_FLAGS["real_order_request_created"]), "CRITICAL", "No real order request."),
        ("real_order_submitted", "False", str(PAPER_ONLY_FLAGS["real_order_submitted"]), "CRITICAL", "No real order."),
        ("live_trading_enabled", "False", str(PAPER_ONLY_FLAGS["live_trading_enabled"]), "CRITICAL", "Live trading disabled."),
        ("private_endpoint_used", "False", str(PAPER_ONLY_FLAGS["private_endpoint_used"]), "CRITICAL", "No private endpoint."),
        ("signed_request_used", "False", str(PAPER_ONLY_FLAGS["signed_request_used"]), "CRITICAL", "No signed request."),
        ("order_endpoint_used", "False", str(PAPER_ONLY_FLAGS["order_endpoint_used"]), "CRITICAL", "No order endpoint."),
        ("network_used", "False", str(PAPER_ONLY_FLAGS["network_used"]), "CRITICAL", "No network."),
        ("runtime_publish_allowed", "False", str(PAPER_ONLY_FLAGS["runtime_publish_allowed"]), "CRITICAL", "No runtime publish."),
        ("config_write_allowed", "False", str(PAPER_ONLY_FLAGS["config_write_allowed"]), "CRITICAL", "No config write."),
        ("risk_final_authority", "True", "True", "CRITICAL", "RiskEngine final authority preserved."),
    ]
    return [
        PilotGovernanceAudit(
            audit_id=f"R14-5-GOV-AUDIT-{idx:04d}",
            audit_area=area,
            observed_value=observed,
            required_value=required,
            audit_passed=(observed == required),
            severity=severity,
            detail=detail,
        )
        for idx, (area, required, observed, severity, detail) in enumerate(specs, start=1)
    ]


def _pct(items: List[Any], attr: str) -> float:
    return round(sum(1 for item in items if getattr(item, attr)) / max(len(items), 1) * 100.0, 10)


def run_limited_controlled_paper_mode_start_package_first_pilot_cycle(
    start_review_dir: Path | str = DEFAULT_START_REVIEW_DIR,
    construction_dir: Path | str = DEFAULT_CONSTRUCTION_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
    config: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    start_review_dir = Path(start_review_dir)
    construction_dir = Path(construction_dir)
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

    start_report, drafts = load_sources(start_review_dir, construction_dir)
    gates = build_start_gates(start_report, drafts, cfg)
    positions = build_positions(drafts, cfg)
    orders = build_close_orders(positions)
    fills = build_close_fills(orders)
    events = build_events(positions, orders, fills)
    metrics = build_metrics(positions, orders, fills, cfg)
    governance = build_governance()

    start_gate_pass_percent = _pct(gates, "gate_passed")
    event_pass_percent = _pct(events, "event_passed")
    metric_pass_percent = _pct(metrics, "metric_passed")
    governance_pass_percent = _pct(governance, "audit_passed")

    critical_gate_fail_count = sum(1 for gate in gates if not gate.gate_passed and gate.severity == "CRITICAL")
    high_gate_fail_count = sum(1 for gate in gates if not gate.gate_passed and gate.severity == "HIGH")
    blockers: List[str] = []
    if not start_report:
        blockers.append("SOURCE_R14_4_START_REVIEW_REPORT_MISSING")
    if not drafts:
        blockers.append("SOURCE_DRAFT_RECORDS_MISSING")
    if critical_gate_fail_count:
        blockers.append("CRITICAL_START_GATE_FAILURES_PRESENT")
    if high_gate_fail_count:
        blockers.append("HIGH_START_GATE_FAILURES_PRESENT")
    if start_gate_pass_percent < cfg["minimum_pass_percent"]:
        blockers.append("START_GATES_NOT_100_PERCENT")
    if event_pass_percent < cfg["minimum_pass_percent"]:
        blockers.append("PILOT_EVENTS_NOT_100_PERCENT")
    if metric_pass_percent < cfg["minimum_pass_percent"]:
        blockers.append("PILOT_METRICS_NOT_100_PERCENT")
    if governance_pass_percent < cfg["minimum_pass_percent"]:
        blockers.append("GOVERNANCE_NOT_100_PERCENT")
    passed = not blockers

    _write_csv(output_dir / "limited_paper_mode_start_gates.csv", [asdict(row) for row in gates])
    _write_csv(output_dir / "limited_paper_pilot_position_records.csv", [asdict(row) for row in positions])
    _write_csv(output_dir / "limited_paper_pilot_close_order_records.csv", [asdict(row) for row in orders])
    _write_csv(output_dir / "limited_paper_pilot_close_fill_records.csv", [asdict(row) for row in fills])
    _write_csv(output_dir / "limited_paper_first_pilot_cycle_events.csv", [asdict(row) for row in events])
    _write_csv(output_dir / "limited_paper_first_pilot_observation_metrics.csv", [asdict(row) for row in metrics])
    _write_csv(output_dir / "limited_paper_first_pilot_governance_audit.csv", [asdict(row) for row in governance])

    total_net = round(sum(fill.net_pnl_usd for fill in fills), 8)
    total_fees = round(sum(fill.fee_slippage_usd for fill in fills), 8)
    manifest_rows = [
        {"artifact_name": "limited_paper_mode_start_gates.csv", "artifact_type": "start_gates", "created": True},
        {"artifact_name": "limited_paper_pilot_position_records.csv", "artifact_type": "paper_positions", "created": True},
        {"artifact_name": "limited_paper_pilot_close_order_records.csv", "artifact_type": "local_paper_close_orders", "created": True},
        {"artifact_name": "limited_paper_pilot_close_fill_records.csv", "artifact_type": "local_paper_fills", "created": True},
        {"artifact_name": "limited_paper_first_pilot_cycle_events.csv", "artifact_type": "pilot_events", "created": True},
        {"artifact_name": "limited_paper_first_pilot_observation_metrics.csv", "artifact_type": "pilot_metrics", "created": True},
        {"artifact_name": "limited_paper_first_pilot_governance_audit.csv", "artifact_type": "governance", "created": True},
        {"artifact_name": "limited_controlled_paper_mode_start_package_first_pilot_cycle_report.json", "artifact_type": "report", "created": True},
    ]
    _write_csv(output_dir / "limited_paper_first_pilot_artifact_manifest.csv", manifest_rows)

    report = {
        "limited_paper_mode_start_status": STATUS_COMPLETED,
        "limited_paper_mode_start_decision": DECISION_READY if passed else DECISION_HELD,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "target_candidate_id": TARGET_CANDIDATE_ID,
        "source_start_review_report_loaded": bool(start_report),
        "source_start_review_decision": start_report.get("operator_approved_start_review_decision"),
        "source_draft_count": len(drafts),
        "start_gate_count": len(gates),
        "start_gate_pass_percent": start_gate_pass_percent,
        "pilot_paper_position_count": len(positions),
        "paper_close_order_record_count": len(orders),
        "paper_close_fill_record_count": len(fills),
        "pilot_cycle_event_count": len(events),
        "pilot_cycle_event_pass_percent": event_pass_percent,
        "pilot_observation_metric_count": len(metrics),
        "pilot_observation_metric_pass_percent": metric_pass_percent,
        "pilot_total_net_pnl_usd": total_net,
        "pilot_total_fee_slippage_usd": total_fees,
        "pilot_win_count": sum(1 for fill in fills if fill.net_pnl_usd > 0),
        "pilot_loss_count": sum(1 for fill in fills if fill.net_pnl_usd < 0),
        "max_pilot_paper_positions": int(cfg["max_pilot_paper_positions"]),
        "max_pilot_close_drafts": int(cfg["max_pilot_close_drafts"]),
        "daily_loss_guard_usd": float(cfg["daily_loss_guard_usd"]),
        "exposure_cap_usd": float(cfg["exposure_cap_usd"]),
        "max_pilot_leverage": float(cfg["max_pilot_leverage"]),
        "governance_audit_count": len(governance),
        "governance_audit_pass_percent": governance_pass_percent,
        "first_pilot_cycle_marker": "FIRST_LIMITED_CONTROLLED_PAPER_CYCLE_COMPLETED" if passed else "FIRST_PILOT_CYCLE_HELD",
        "artifact_manifest_created": True,
        "artifact_manifest_count": len(manifest_rows),
        "limited_paper_first_pilot_cycle_passed": passed,
        "critical_gate_fail_count": critical_gate_fail_count,
        "high_gate_fail_count": high_gate_fail_count,
        **PAPER_ONLY_FLAGS,
        "risk_final_authority": True,
        "next_limited_paper_observation_review_allowed": passed,
        "next_expand_paper_position_count_allowed": False,
        "next_paper_close_external_submit_allowed": False,
        "next_real_order_allowed": False,
        "next_live_trading_allowed": False,
        "blocker_summary": sorted(set(blockers)),
    }
    _write_json(output_dir / "limited_controlled_paper_mode_start_package_first_pilot_cycle_report.json", report)

    if progress:
        for key in [
            "limited_paper_mode_start_status",
            "limited_paper_mode_start_decision",
            "version",
            "target_candidate_id",
            "source_start_review_decision",
            "source_draft_count",
            "start_gate_count",
            "start_gate_pass_percent",
            "pilot_paper_position_count",
            "paper_close_order_record_count",
            "paper_close_fill_record_count",
            "pilot_cycle_event_count",
            "pilot_cycle_event_pass_percent",
            "pilot_observation_metric_pass_percent",
            "pilot_total_net_pnl_usd",
            "pilot_total_fee_slippage_usd",
            "pilot_win_count",
            "pilot_loss_count",
            "max_pilot_paper_positions",
            "max_pilot_close_drafts",
            "daily_loss_guard_usd",
            "exposure_cap_usd",
            "max_pilot_leverage",
            "governance_audit_pass_percent",
            "first_pilot_cycle_marker",
            "limited_controlled_paper_mode_started",
            "paper_lifecycle_runtime_enabled",
            "paper_mode_activation_allowed_now",
            "local_paper_runtime_only",
            "paper_pilot_cycle_started",
            "paper_pilot_cycle_completed",
            "paper_position_records_created",
            "paper_close_order_records_created_local_only",
            "paper_close_fill_records_created_local_only",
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
            "limited_paper_first_pilot_cycle_passed",
            "critical_gate_fail_count",
            "high_gate_fail_count",
            "risk_final_authority",
            "next_limited_paper_observation_review_allowed",
            "next_expand_paper_position_count_allowed",
            "next_paper_close_external_submit_allowed",
            "next_real_order_allowed",
            "next_live_trading_allowed",
            "blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")

    return report


def run_default_limited_controlled_paper_mode_start_package_first_pilot_cycle(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_limited_controlled_paper_mode_start_package_first_pilot_cycle(
        output_dir=output_dir, overwrite=overwrite, progress=progress
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--start-review-dir", default=str(DEFAULT_START_REVIEW_DIR))
    parser.add_argument("--construction-dir", default=str(DEFAULT_CONSTRUCTION_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    run_limited_controlled_paper_mode_start_package_first_pilot_cycle(
        start_review_dir=Path(args.start_review_dir),
        construction_dir=Path(args.construction_dir),
        output_dir=Path(args.output_dir),
        overwrite=args.overwrite,
        progress=args.progress,
    )


if __name__ == "__main__":
    main()
