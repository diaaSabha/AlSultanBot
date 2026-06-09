from __future__ import annotations

import argparse
import csv
import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean
from typing import Any, Dict, List, Optional


VERSION = "0.45.6.80-r13.30-r8"
STEP_NAME = "Exit Repair Virtual Trader Read-Only Bridge Review / Combined Balanced Breathing Room / No Runtime Change"
TARGET_CANDIDATE_ID = "COMBINED_BALANCED_BREATHING_ROOM"

DEFAULT_SHADOW_DIR = Path("memory/exit_repair_shadow_replay_contract_validation")
DEFAULT_FREEZE_DIR = Path("memory/exit_repair_contract_freeze_review")
DEFAULT_POSITION_DIR = Path("memory/paper_position_lifecycle_monitor_mega")
DEFAULT_OUTPUT_DIR = Path("memory/exit_repair_virtual_trader_readonly_bridge_review")

STATUS_COMPLETED = "EXIT_REPAIR_VIRTUAL_TRADER_READONLY_BRIDGE_REVIEW_COMPLETED"
DECISION_READY = "EXIT_REPAIR_VIRTUAL_TRADER_READONLY_BRIDGE_READY_FOR_OBSERVATION_ONLY_INTEGRATION_REVIEW"
DECISION_HELD = "EXIT_REPAIR_VIRTUAL_TRADER_READONLY_BRIDGE_HELD_FOR_SOURCE_OR_GOVERNANCE_REPAIR"

NO_EXECUTION_FLAGS = {
    "real_data_only": True,
    "virtual_trader_only": True,
    "readonly_bridge_only": True,
    "target_candidate_id": TARGET_CANDIDATE_ID,
    "bridge_influence_allowed": False,
    "virtual_trader_decision_override_allowed": False,
    "orchestrator_influence_allowed": False,
    "risk_engine_influence_allowed": False,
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
    "minimum_shadow_replay_record_count": 100,
    "minimum_bridge_advisory_count": 100,
    "minimum_reconciliation_match_percent": 100.0,
    "minimum_advisory_coverage_percent": 100.0,
    "minimum_readonly_guard_pass_percent": 100.0,
}


@dataclass(frozen=True)
class ReadOnlyBridgeAdvisoryRecord:
    bridge_advisory_id: str
    paper_exit_decision_id: str
    symbol: str
    timeframe: str
    market_state: str
    target_candidate_id: str
    advisory_mode: str
    advisory_label: str
    advisory_net_pnl_usd: float
    advisory_net_bps: float
    advisory_profitability_state: str
    read_only: bool
    diagnostic_only: bool
    source_shadow_replay_match: bool
    virtual_trader_decision_override_created: bool
    exit_decision_changed: bool
    exit_order_created: bool
    paper_close_order_created: bool
    real_order_request_created: bool
    runtime_exit_logic_change_applied: bool
    parameter_change_applied: bool


@dataclass(frozen=True)
class ReadOnlyBridgeSummaryRecord:
    dimension_name: str
    dimension_value: str
    advisory_count: int
    positive_advisory_count: int
    average_advisory_net_bps: float
    total_advisory_net_pnl_usd: float
    source_match_percent: float
    readonly_guard_pass_percent: float
    summary_passed: bool


@dataclass(frozen=True)
class ReadOnlyBridgeGateRecord:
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


def load_sources(shadow_dir: Path, freeze_dir: Path) -> tuple[Dict[str, Any], Dict[str, Any], Dict[str, Any], List[Dict[str, Any]]]:
    shadow_report = _read_json(shadow_dir / "exit_repair_shadow_replay_contract_validation_report.json")
    shadow_records = _read_csv(shadow_dir / "exit_repair_shadow_replay_records.csv")
    freeze_report = _read_json(freeze_dir / "exit_repair_contract_freeze_report.json")
    frozen_contract = _read_json(freeze_dir / "exit_repair_frozen_contract_spec.json")
    shadow_records = [row for row in shadow_records if _safe_str(row.get("frozen_candidate_id")) == TARGET_CANDIDATE_ID]
    shadow_records.sort(key=lambda row: (
        _safe_str(row.get("symbol")),
        _safe_str(row.get("timeframe")),
        _safe_str(row.get("market_state")),
        _safe_str(row.get("paper_exit_decision_id")),
    ))
    return shadow_report, freeze_report, frozen_contract, shadow_records


def build_bridge_advisories(shadow_rows: List[Dict[str, Any]]) -> List[ReadOnlyBridgeAdvisoryRecord]:
    records: List[ReadOnlyBridgeAdvisoryRecord] = []
    for idx, row in enumerate(shadow_rows, start=1):
        net = _safe_float(row.get("shadow_replayed_net_pnl_usd"), 0.0)
        bps = _safe_float(row.get("shadow_replayed_net_bps"), 0.0)
        if net > 0 and bps > 0:
            state = "POSITIVE_AFTER_COSTS"
            label = "READONLY_EXIT_REPAIR_SUPPORTIVE_DIAGNOSTIC"
        elif net == 0:
            state = "FLAT_AFTER_COSTS"
            label = "READONLY_EXIT_REPAIR_NEUTRAL_DIAGNOSTIC"
        else:
            state = "NEGATIVE_AFTER_COSTS"
            label = "READONLY_EXIT_REPAIR_WEAK_DIAGNOSTIC"
        records.append(ReadOnlyBridgeAdvisoryRecord(
            bridge_advisory_id=f"VT-READONLY-EXIT-REPAIR-R13-30-R8-{idx:08d}",
            paper_exit_decision_id=_safe_str(row.get("paper_exit_decision_id")),
            symbol=_safe_str(row.get("symbol")),
            timeframe=_safe_str(row.get("timeframe")),
            market_state=_safe_str(row.get("market_state")),
            target_candidate_id=TARGET_CANDIDATE_ID,
            advisory_mode="VIRTUAL_TRADER_READONLY_DIAGNOSTIC_ONLY",
            advisory_label=label,
            advisory_net_pnl_usd=round(net, 8),
            advisory_net_bps=round(bps, 10),
            advisory_profitability_state=state,
            read_only=True,
            diagnostic_only=True,
            source_shadow_replay_match=_safe_bool(row.get("replay_match"), False),
            virtual_trader_decision_override_created=False,
            exit_decision_changed=False,
            exit_order_created=False,
            paper_close_order_created=False,
            real_order_request_created=False,
            runtime_exit_logic_change_applied=False,
            parameter_change_applied=False,
        ))
    return records


def build_summaries(records: List[ReadOnlyBridgeAdvisoryRecord]) -> List[ReadOnlyBridgeSummaryRecord]:
    out: List[ReadOnlyBridgeSummaryRecord] = []
    for attr in ["symbol", "timeframe", "market_state", "advisory_profitability_state", "advisory_label"]:
        groups: Dict[str, List[ReadOnlyBridgeAdvisoryRecord]] = {}
        for row in records:
            groups.setdefault(getattr(row, attr), []).append(row)
        for value, rows in sorted(groups.items(), key=lambda item: (-len(item[1]), item[0])):
            positive = sum(1 for row in rows if row.advisory_net_pnl_usd > 0)
            total = sum(row.advisory_net_pnl_usd for row in rows)
            avg_bps = mean([row.advisory_net_bps for row in rows]) if rows else 0.0
            match = sum(1 for row in rows if row.source_shadow_replay_match) / max(len(rows), 1) * 100.0
            readonly_guard = sum(
                1 for row in rows
                if row.read_only
                and row.diagnostic_only
                and not row.virtual_trader_decision_override_created
                and not row.exit_decision_changed
                and not row.exit_order_created
                and not row.paper_close_order_created
                and not row.real_order_request_created
                and not row.runtime_exit_logic_change_applied
                and not row.parameter_change_applied
            ) / max(len(rows), 1) * 100.0
            out.append(ReadOnlyBridgeSummaryRecord(
                dimension_name=attr,
                dimension_value=value,
                advisory_count=len(rows),
                positive_advisory_count=positive,
                average_advisory_net_bps=round(avg_bps, 10),
                total_advisory_net_pnl_usd=round(total, 8),
                source_match_percent=round(match, 10),
                readonly_guard_pass_percent=round(readonly_guard, 10),
                summary_passed=match >= 100.0 and readonly_guard >= 100.0,
            ))
    return out


def build_gates(shadow_report: Dict[str, Any], freeze_report: Dict[str, Any], contract: Dict[str, Any], advisories: List[ReadOnlyBridgeAdvisoryRecord], summaries: List[ReadOnlyBridgeSummaryRecord], config: Dict[str, float]) -> List[ReadOnlyBridgeGateRecord]:
    advisory_count = len(advisories)
    match_percent = sum(1 for row in advisories if row.source_shadow_replay_match) / max(advisory_count, 1) * 100.0
    coverage_percent = advisory_count / max(_safe_float(shadow_report.get("shadow_replay_record_count"), 0.0), 1.0) * 100.0
    readonly_guard_percent = sum(
        1 for row in advisories
        if row.read_only
        and row.diagnostic_only
        and not row.virtual_trader_decision_override_created
        and not row.exit_decision_changed
        and not row.exit_order_created
        and not row.paper_close_order_created
        and not row.real_order_request_created
        and not row.runtime_exit_logic_change_applied
        and not row.parameter_change_applied
    ) / max(advisory_count, 1) * 100.0
    override_count = sum(1 for row in advisories if row.virtual_trader_decision_override_created or row.exit_decision_changed)
    close_order_count = sum(1 for row in advisories if row.exit_order_created or row.paper_close_order_created)
    real_order_count = sum(1 for row in advisories if row.real_order_request_created)
    activation_state = contract.get("activation_state", {})
    return [
        ReadOnlyBridgeGateRecord("SOURCE_SHADOW_REPLAY_READY", _safe_str(shadow_report.get("exit_repair_shadow_replay_contract_validation_decision")) == "EXIT_REPAIR_SHADOW_REPLAY_CONTRACT_VALIDATION_READY_FOR_VIRTUAL_TRADER_READONLY_BRIDGE_REVIEW", _safe_str(shadow_report.get("exit_repair_shadow_replay_contract_validation_decision")), "EXIT_REPAIR_SHADOW_REPLAY_CONTRACT_VALIDATION_READY_FOR_VIRTUAL_TRADER_READONLY_BRIDGE_REVIEW", "CRITICAL", "r13.30-r7-r1 must be ready."),
        ReadOnlyBridgeGateRecord("SOURCE_FREEZE_READY", _safe_str(freeze_report.get("exit_repair_contract_freeze_decision")) == "EXIT_REPAIR_CONTRACT_FREEZE_READY_FOR_SHADOW_REPLAY_CONTRACT_VALIDATION", _safe_str(freeze_report.get("exit_repair_contract_freeze_decision")), "EXIT_REPAIR_CONTRACT_FREEZE_READY_FOR_SHADOW_REPLAY_CONTRACT_VALIDATION", "HIGH", "Frozen contract must be ready."),
        ReadOnlyBridgeGateRecord("CONTRACT_CANDIDATE_MATCH", _safe_str(contract.get("candidate_id")) == TARGET_CANDIDATE_ID, _safe_str(contract.get("candidate_id")), TARGET_CANDIDATE_ID, "CRITICAL", "Candidate must match."),
        ReadOnlyBridgeGateRecord("CONTRACT_RUNTIME_DISABLED", not _safe_bool(activation_state.get("runtime_exit_logic_change_allowed"), False), str(activation_state.get("runtime_exit_logic_change_allowed")), "False", "CRITICAL", "Runtime activation must remain disabled."),
        ReadOnlyBridgeGateRecord("BRIDGE_ADVISORY_COUNT", advisory_count >= config["minimum_bridge_advisory_count"], float(advisory_count), float(config["minimum_bridge_advisory_count"]), "CRITICAL", "Enough read-only bridge advisories required."),
        ReadOnlyBridgeGateRecord("ADVISORY_COVERAGE", coverage_percent >= config["minimum_advisory_coverage_percent"], round(coverage_percent, 10), float(config["minimum_advisory_coverage_percent"]), "CRITICAL", "Bridge must cover all shadow replay records."),
        ReadOnlyBridgeGateRecord("SOURCE_MATCH_PERCENT", match_percent >= config["minimum_reconciliation_match_percent"], round(match_percent, 10), float(config["minimum_reconciliation_match_percent"]), "CRITICAL", "All advisories must originate from matched replay rows."),
        ReadOnlyBridgeGateRecord("READONLY_GUARD_PERCENT", readonly_guard_percent >= config["minimum_readonly_guard_pass_percent"], round(readonly_guard_percent, 10), float(config["minimum_readonly_guard_pass_percent"]), "CRITICAL", "Read-only guard must pass for all advisories."),
        ReadOnlyBridgeGateRecord("NO_VIRTUAL_TRADER_OVERRIDE", override_count == 0, float(override_count), 0.0, "CRITICAL", "Bridge may not override Virtual Trader decisions."),
        ReadOnlyBridgeGateRecord("NO_CLOSE_ORDER", close_order_count == 0, float(close_order_count), 0.0, "CRITICAL", "Bridge may not create close orders."),
        ReadOnlyBridgeGateRecord("NO_REAL_ORDER", real_order_count == 0, float(real_order_count), 0.0, "CRITICAL", "Bridge may not create real orders."),
        ReadOnlyBridgeGateRecord("NO_RUNTIME_PUBLISH", not _safe_bool(shadow_report.get("runtime_publish_allowed"), False), str(shadow_report.get("runtime_publish_allowed")), "False", "CRITICAL", "Runtime publish must remain disabled."),
        ReadOnlyBridgeGateRecord("NO_CONFIG_WRITE", not _safe_bool(shadow_report.get("config_write_allowed"), False), str(shadow_report.get("config_write_allowed")), "False", "CRITICAL", "Config write must remain disabled."),
    ]


def run_exit_repair_virtual_trader_readonly_bridge_review(
    shadow_dir: Path | str = DEFAULT_SHADOW_DIR,
    freeze_dir: Path | str = DEFAULT_FREEZE_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
    config: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    shadow_dir = Path(shadow_dir)
    freeze_dir = Path(freeze_dir)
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

    shadow_report, freeze_report, contract, shadow_rows = load_sources(shadow_dir, freeze_dir)
    advisories = build_bridge_advisories(shadow_rows)
    summaries = build_summaries(advisories)
    gates = build_gates(shadow_report, freeze_report, contract, advisories, summaries, cfg)

    _write_csv(output_dir / "exit_repair_vt_readonly_bridge_advisories.csv", [asdict(row) for row in advisories])
    _write_csv(output_dir / "exit_repair_vt_readonly_bridge_summary.csv", [asdict(row) for row in summaries])
    _write_csv(output_dir / "exit_repair_vt_readonly_bridge_gates.csv", [asdict(row) for row in gates])

    advisory_count = len(advisories)
    positive_count = sum(1 for row in advisories if row.advisory_net_pnl_usd > 0)
    neutral_count = sum(1 for row in advisories if row.advisory_net_pnl_usd == 0)
    negative_count = sum(1 for row in advisories if row.advisory_net_pnl_usd < 0)
    total_net = sum(row.advisory_net_pnl_usd for row in advisories)
    avg_bps = mean([row.advisory_net_bps for row in advisories]) if advisories else 0.0
    match_percent = sum(1 for row in advisories if row.source_shadow_replay_match) / max(advisory_count, 1) * 100.0
    coverage_percent = advisory_count / max(_safe_float(shadow_report.get("shadow_replay_record_count"), 0.0), 1.0) * 100.0
    readonly_guard_percent = sum(
        1 for row in advisories
        if row.read_only
        and row.diagnostic_only
        and not row.virtual_trader_decision_override_created
        and not row.exit_decision_changed
        and not row.exit_order_created
        and not row.paper_close_order_created
        and not row.real_order_request_created
        and not row.runtime_exit_logic_change_applied
        and not row.parameter_change_applied
    ) / max(advisory_count, 1) * 100.0

    critical_fail_count = sum(1 for gate in gates if not gate.passed and gate.severity == "CRITICAL")
    high_fail_count = sum(1 for gate in gates if not gate.passed and gate.severity == "HIGH")
    blockers: List[str] = []
    if critical_fail_count:
        blockers.append("CRITICAL_EXIT_REPAIR_VT_READONLY_BRIDGE_GATE_FAILURES_PRESENT")
    if high_fail_count:
        blockers.append("HIGH_EXIT_REPAIR_VT_READONLY_BRIDGE_GATE_FAILURES_PRESENT")
    if not shadow_report:
        blockers.append("SOURCE_SHADOW_REPLAY_REPORT_MISSING")
    if not contract:
        blockers.append("FROZEN_CONTRACT_SPEC_MISSING")
    if not advisories:
        blockers.append("READONLY_BRIDGE_ADVISORIES_MISSING")
    passed = not blockers

    report = {
        "exit_repair_virtual_trader_readonly_bridge_status": STATUS_COMPLETED,
        "exit_repair_virtual_trader_readonly_bridge_decision": DECISION_READY if passed else DECISION_HELD,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "target_candidate_id": TARGET_CANDIDATE_ID,
        "source_shadow_replay_report_loaded": bool(shadow_report),
        "source_shadow_replay_decision": shadow_report.get("exit_repair_shadow_replay_contract_validation_decision"),
        "source_freeze_report_loaded": bool(freeze_report),
        "source_freeze_decision": freeze_report.get("exit_repair_contract_freeze_decision"),
        "frozen_contract_spec_loaded": bool(contract),
        "frozen_contract_id": contract.get("contract_id"),
        "bridge_advisory_count": advisory_count,
        "bridge_advisory_coverage_percent": round(coverage_percent, 10),
        "positive_readonly_advisory_count": positive_count,
        "neutral_readonly_advisory_count": neutral_count,
        "negative_readonly_advisory_count": negative_count,
        "readonly_advisory_net_pnl_usd": round(total_net, 8),
        "readonly_advisory_average_net_bps": round(avg_bps, 10),
        "source_shadow_replay_match_percent": round(match_percent, 10),
        "readonly_guard_pass_percent": round(readonly_guard_percent, 10),
        "bridge_advisories_created": True,
        "bridge_summary_created": True,
        "bridge_gates_created": True,
        "exit_repair_virtual_trader_readonly_bridge_passed": passed,
        "critical_gate_fail_count": critical_fail_count,
        "high_gate_fail_count": high_fail_count,
        **NO_EXECUTION_FLAGS,
        "no_close_preserved": True,
        "no_execution_preserved": True,
        "risk_final_authority": True,
        "next_observation_only_integration_review_allowed": passed,
        "next_runtime_exit_logic_change_allowed": False,
        "next_paper_close_order_allowed": False,
        "next_real_order_allowed": False,
        "blocker_summary": sorted(set(blockers)),
    }
    _write_json(output_dir / "exit_repair_virtual_trader_readonly_bridge_report.json", report)

    if progress:
        for key in [
            "exit_repair_virtual_trader_readonly_bridge_status",
            "exit_repair_virtual_trader_readonly_bridge_decision",
            "version",
            "target_candidate_id",
            "source_shadow_replay_decision",
            "source_freeze_decision",
            "frozen_contract_id",
            "bridge_advisory_count",
            "bridge_advisory_coverage_percent",
            "positive_readonly_advisory_count",
            "neutral_readonly_advisory_count",
            "negative_readonly_advisory_count",
            "readonly_advisory_net_pnl_usd",
            "readonly_advisory_average_net_bps",
            "source_shadow_replay_match_percent",
            "readonly_guard_pass_percent",
            "bridge_influence_allowed",
            "virtual_trader_decision_override_allowed",
            "orchestrator_influence_allowed",
            "risk_engine_influence_allowed",
            "paper_close_order_created",
            "real_order_request_created",
            "real_order_submitted",
            "live_trading_enabled",
            "runtime_publish_allowed",
            "config_write_allowed",
            "exit_repair_virtual_trader_readonly_bridge_passed",
            "critical_gate_fail_count",
            "high_gate_fail_count",
            "risk_final_authority",
            "next_observation_only_integration_review_allowed",
            "next_runtime_exit_logic_change_allowed",
            "next_paper_close_order_allowed",
            "next_real_order_allowed",
            "blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")

    return report


def run_default_exit_repair_virtual_trader_readonly_bridge_review(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_exit_repair_virtual_trader_readonly_bridge_review(output_dir=output_dir, overwrite=overwrite, progress=progress)


def main() -> None:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--shadow-dir", default=str(DEFAULT_SHADOW_DIR))
    parser.add_argument("--freeze-dir", default=str(DEFAULT_FREEZE_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    run_exit_repair_virtual_trader_readonly_bridge_review(
        shadow_dir=Path(args.shadow_dir),
        freeze_dir=Path(args.freeze_dir),
        output_dir=Path(args.output_dir),
        overwrite=args.overwrite,
        progress=args.progress,
    )


if __name__ == "__main__":
    main()
