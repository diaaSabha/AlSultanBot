from __future__ import annotations

import argparse
import csv
import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean
from typing import Any, Dict, List, Optional


VERSION = "0.45.6.81-r13.31"
STEP_NAME = "Exit Repair Observation-Only Integration Mega-Pack / Read-Only / No Runtime Change"
TARGET_CANDIDATE_ID = "COMBINED_BALANCED_BREATHING_ROOM"

DEFAULT_BRIDGE_DIR = Path("memory/exit_repair_virtual_trader_readonly_bridge_review")
DEFAULT_SHADOW_DIR = Path("memory/exit_repair_shadow_replay_contract_validation")
DEFAULT_FREEZE_DIR = Path("memory/exit_repair_contract_freeze_review")
DEFAULT_OUTPUT_DIR = Path("memory/exit_repair_observation_only_integration_mega_pack")

STATUS_COMPLETED = "EXIT_REPAIR_OBSERVATION_ONLY_INTEGRATION_MEGA_PACK_COMPLETED"
DECISION_READY = "EXIT_REPAIR_OBSERVATION_ONLY_INTEGRATION_READY_FOR_PAPER_LIFECYCLE_SHADOW_EVALUATION_MEGA_PACK"
DECISION_HELD = "EXIT_REPAIR_OBSERVATION_ONLY_INTEGRATION_HELD_FOR_SOURCE_OR_GOVERNANCE_REPAIR"

NO_EXECUTION_FLAGS = {
    "real_data_only": True,
    "virtual_trader_only": True,
    "observation_only_integration": True,
    "readonly_reporting_only": True,
    "target_candidate_id": TARGET_CANDIDATE_ID,
    "bridge_influence_allowed": False,
    "observation_influence_allowed": False,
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
    "minimum_observation_count": 100,
    "minimum_bridge_coverage_percent": 100.0,
    "minimum_readonly_guard_percent": 100.0,
    "minimum_no_influence_guard_percent": 100.0,
    "minimum_reporting_injection_percent": 100.0,
}


@dataclass(frozen=True)
class ObservationFeedRecord:
    observation_id: str
    bridge_advisory_id: str
    paper_exit_decision_id: str
    symbol: str
    timeframe: str
    market_state: str
    target_candidate_id: str
    observation_layer: str
    observation_label: str
    advisory_profitability_state: str
    observed_shadow_net_pnl_usd: float
    observed_shadow_net_bps: float
    reporting_feed_created: bool
    observation_only: bool
    read_only: bool
    diagnostic_only: bool
    source_shadow_replay_match: bool
    bridge_influence_allowed: bool
    observation_influence_allowed: bool
    virtual_trader_decision_override_created: bool
    exit_decision_changed: bool
    close_order_created: bool
    real_order_request_created: bool
    runtime_exit_logic_change_applied: bool
    parameter_change_applied: bool


@dataclass(frozen=True)
class AdvisoryVsObservationRecord:
    comparison_id: str
    paper_exit_decision_id: str
    symbol: str
    timeframe: str
    market_state: str
    advisory_net_pnl_usd: float
    observation_net_pnl_usd: float
    pnl_diff_usd: float
    advisory_net_bps: float
    observation_net_bps: float
    bps_diff: float
    comparison_match: bool


@dataclass(frozen=True)
class ObservationSummaryRecord:
    dimension_name: str
    dimension_value: str
    observation_count: int
    positive_observation_count: int
    negative_observation_count: int
    total_observed_shadow_net_pnl_usd: float
    average_observed_shadow_net_bps: float
    reporting_feed_created_percent: float
    readonly_guard_percent: float
    no_influence_guard_percent: float
    summary_passed: bool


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
    bridge_dir: Path,
    shadow_dir: Path,
    freeze_dir: Path,
) -> tuple[Dict[str, Any], Dict[str, Any], Dict[str, Any], List[Dict[str, Any]], List[Dict[str, Any]]]:
    bridge_report = _read_json(bridge_dir / "exit_repair_virtual_trader_readonly_bridge_report.json")
    bridge_advisories = _read_csv(bridge_dir / "exit_repair_vt_readonly_bridge_advisories.csv")
    shadow_report = _read_json(shadow_dir / "exit_repair_shadow_replay_contract_validation_report.json")
    shadow_records = _read_csv(shadow_dir / "exit_repair_shadow_replay_records.csv")
    freeze_report = _read_json(freeze_dir / "exit_repair_contract_freeze_report.json")
    bridge_advisories = [row for row in bridge_advisories if _safe_str(row.get("target_candidate_id")) == TARGET_CANDIDATE_ID]
    shadow_records = [row for row in shadow_records if _safe_str(row.get("frozen_candidate_id")) == TARGET_CANDIDATE_ID]
    bridge_advisories.sort(key=lambda row: (
        _safe_str(row.get("symbol")),
        _safe_str(row.get("timeframe")),
        _safe_str(row.get("market_state")),
        _safe_str(row.get("paper_exit_decision_id")),
    ))
    shadow_records.sort(key=lambda row: (
        _safe_str(row.get("symbol")),
        _safe_str(row.get("timeframe")),
        _safe_str(row.get("market_state")),
        _safe_str(row.get("paper_exit_decision_id")),
    ))
    return bridge_report, shadow_report, freeze_report, bridge_advisories, shadow_records


def build_observation_feed(bridge_rows: List[Dict[str, Any]]) -> List[ObservationFeedRecord]:
    records: List[ObservationFeedRecord] = []
    for idx, row in enumerate(bridge_rows, start=1):
        net = _safe_float(row.get("advisory_net_pnl_usd"), 0.0)
        bps = _safe_float(row.get("advisory_net_bps"), 0.0)
        state = _safe_str(row.get("advisory_profitability_state"))
        if state == "POSITIVE_AFTER_COSTS":
            label = "OBSERVE_EXIT_REPAIR_POSITIVE_DIAGNOSTIC"
        elif state == "NEGATIVE_AFTER_COSTS":
            label = "OBSERVE_EXIT_REPAIR_NEGATIVE_DIAGNOSTIC"
        else:
            label = "OBSERVE_EXIT_REPAIR_NEUTRAL_DIAGNOSTIC"
        records.append(ObservationFeedRecord(
            observation_id=f"OBS-ONLY-EXIT-REPAIR-R13-31-{idx:08d}",
            bridge_advisory_id=_safe_str(row.get("bridge_advisory_id")),
            paper_exit_decision_id=_safe_str(row.get("paper_exit_decision_id")),
            symbol=_safe_str(row.get("symbol")),
            timeframe=_safe_str(row.get("timeframe")),
            market_state=_safe_str(row.get("market_state")),
            target_candidate_id=TARGET_CANDIDATE_ID,
            observation_layer="VIRTUAL_TRADER_OBSERVATION_ONLY_REPORTING_FEED",
            observation_label=label,
            advisory_profitability_state=state,
            observed_shadow_net_pnl_usd=round(net, 8),
            observed_shadow_net_bps=round(bps, 10),
            reporting_feed_created=True,
            observation_only=True,
            read_only=True,
            diagnostic_only=True,
            source_shadow_replay_match=_safe_bool(row.get("source_shadow_replay_match"), False),
            bridge_influence_allowed=False,
            observation_influence_allowed=False,
            virtual_trader_decision_override_created=False,
            exit_decision_changed=False,
            close_order_created=False,
            real_order_request_created=False,
            runtime_exit_logic_change_applied=False,
            parameter_change_applied=False,
        ))
    return records


def build_comparisons(observations: List[ObservationFeedRecord], bridge_rows: List[Dict[str, Any]]) -> List[AdvisoryVsObservationRecord]:
    bridge_map = {
        _safe_str(row.get("paper_exit_decision_id")): row
        for row in bridge_rows
    }
    out: List[AdvisoryVsObservationRecord] = []
    for idx, obs in enumerate(observations, start=1):
        bridge = bridge_map.get(obs.paper_exit_decision_id, {})
        advisory_net = _safe_float(bridge.get("advisory_net_pnl_usd"), 0.0)
        advisory_bps = _safe_float(bridge.get("advisory_net_bps"), 0.0)
        pnl_diff = obs.observed_shadow_net_pnl_usd - advisory_net
        bps_diff = obs.observed_shadow_net_bps - advisory_bps
        out.append(AdvisoryVsObservationRecord(
            comparison_id=f"ADV-VS-OBS-R13-31-{idx:08d}",
            paper_exit_decision_id=obs.paper_exit_decision_id,
            symbol=obs.symbol,
            timeframe=obs.timeframe,
            market_state=obs.market_state,
            advisory_net_pnl_usd=round(advisory_net, 8),
            observation_net_pnl_usd=obs.observed_shadow_net_pnl_usd,
            pnl_diff_usd=round(pnl_diff, 12),
            advisory_net_bps=round(advisory_bps, 10),
            observation_net_bps=obs.observed_shadow_net_bps,
            bps_diff=round(bps_diff, 12),
            comparison_match=abs(pnl_diff) <= 0.000001 and abs(bps_diff) <= 0.000001,
        ))
    return out


def build_summaries(observations: List[ObservationFeedRecord]) -> List[ObservationSummaryRecord]:
    out: List[ObservationSummaryRecord] = []
    for attr in ["symbol", "timeframe", "market_state", "advisory_profitability_state", "observation_label"]:
        groups: Dict[str, List[ObservationFeedRecord]] = {}
        for row in observations:
            groups.setdefault(getattr(row, attr), []).append(row)
        for value, rows in sorted(groups.items(), key=lambda item: (-len(item[1]), item[0])):
            positive = sum(1 for row in rows if row.observed_shadow_net_pnl_usd > 0)
            negative = sum(1 for row in rows if row.observed_shadow_net_pnl_usd < 0)
            total = sum(row.observed_shadow_net_pnl_usd for row in rows)
            avg_bps = mean([row.observed_shadow_net_bps for row in rows]) if rows else 0.0
            feed_percent = sum(1 for row in rows if row.reporting_feed_created) / max(len(rows), 1) * 100.0
            readonly_percent = sum(1 for row in rows if row.read_only and row.diagnostic_only and row.observation_only) / max(len(rows), 1) * 100.0
            no_influence_percent = sum(
                1 for row in rows
                if not row.bridge_influence_allowed
                and not row.observation_influence_allowed
                and not row.virtual_trader_decision_override_created
                and not row.exit_decision_changed
                and not row.close_order_created
                and not row.real_order_request_created
                and not row.runtime_exit_logic_change_applied
                and not row.parameter_change_applied
            ) / max(len(rows), 1) * 100.0
            out.append(ObservationSummaryRecord(
                dimension_name=attr,
                dimension_value=value,
                observation_count=len(rows),
                positive_observation_count=positive,
                negative_observation_count=negative,
                total_observed_shadow_net_pnl_usd=round(total, 8),
                average_observed_shadow_net_bps=round(avg_bps, 10),
                reporting_feed_created_percent=round(feed_percent, 10),
                readonly_guard_percent=round(readonly_percent, 10),
                no_influence_guard_percent=round(no_influence_percent, 10),
                summary_passed=feed_percent >= 100.0 and readonly_percent >= 100.0 and no_influence_percent >= 100.0,
            ))
    return out


def build_gates(
    bridge_report: Dict[str, Any],
    shadow_report: Dict[str, Any],
    freeze_report: Dict[str, Any],
    observations: List[ObservationFeedRecord],
    comparisons: List[AdvisoryVsObservationRecord],
    config: Dict[str, float],
) -> List[ObservationGateRecord]:
    observation_count = len(observations)
    bridge_source_count = _safe_float(bridge_report.get("bridge_advisory_count"), 0.0)
    bridge_coverage = observation_count / max(bridge_source_count, 1.0) * 100.0
    reporting_percent = sum(1 for row in observations if row.reporting_feed_created) / max(observation_count, 1) * 100.0
    readonly_percent = sum(1 for row in observations if row.read_only and row.diagnostic_only and row.observation_only) / max(observation_count, 1) * 100.0
    no_influence_percent = sum(
        1 for row in observations
        if not row.bridge_influence_allowed
        and not row.observation_influence_allowed
        and not row.virtual_trader_decision_override_created
        and not row.exit_decision_changed
        and not row.close_order_created
        and not row.real_order_request_created
        and not row.runtime_exit_logic_change_applied
        and not row.parameter_change_applied
    ) / max(observation_count, 1) * 100.0
    comparison_match_percent = sum(1 for row in comparisons if row.comparison_match) / max(len(comparisons), 1) * 100.0
    close_count = sum(1 for row in observations if row.close_order_created)
    real_count = sum(1 for row in observations if row.real_order_request_created)
    override_count = sum(1 for row in observations if row.virtual_trader_decision_override_created or row.exit_decision_changed)
    return [
        ObservationGateRecord("SOURCE_BRIDGE_READY", _safe_str(bridge_report.get("exit_repair_virtual_trader_readonly_bridge_decision")) == "EXIT_REPAIR_VIRTUAL_TRADER_READONLY_BRIDGE_READY_FOR_OBSERVATION_ONLY_INTEGRATION_REVIEW", _safe_str(bridge_report.get("exit_repair_virtual_trader_readonly_bridge_decision")), "EXIT_REPAIR_VIRTUAL_TRADER_READONLY_BRIDGE_READY_FOR_OBSERVATION_ONLY_INTEGRATION_REVIEW", "CRITICAL", "r13.30-r8 must be ready."),
        ObservationGateRecord("SOURCE_SHADOW_READY", _safe_str(shadow_report.get("exit_repair_shadow_replay_contract_validation_decision")) == "EXIT_REPAIR_SHADOW_REPLAY_CONTRACT_VALIDATION_READY_FOR_VIRTUAL_TRADER_READONLY_BRIDGE_REVIEW", _safe_str(shadow_report.get("exit_repair_shadow_replay_contract_validation_decision")), "EXIT_REPAIR_SHADOW_REPLAY_CONTRACT_VALIDATION_READY_FOR_VIRTUAL_TRADER_READONLY_BRIDGE_REVIEW", "HIGH", "Shadow replay source should be ready."),
        ObservationGateRecord("SOURCE_FREEZE_READY", _safe_str(freeze_report.get("exit_repair_contract_freeze_decision")) == "EXIT_REPAIR_CONTRACT_FREEZE_READY_FOR_SHADOW_REPLAY_CONTRACT_VALIDATION", _safe_str(freeze_report.get("exit_repair_contract_freeze_decision")), "EXIT_REPAIR_CONTRACT_FREEZE_READY_FOR_SHADOW_REPLAY_CONTRACT_VALIDATION", "HIGH", "Frozen contract should be ready."),
        ObservationGateRecord("OBSERVATION_COUNT", observation_count >= config["minimum_observation_count"], float(observation_count), float(config["minimum_observation_count"]), "CRITICAL", "Enough observation records required."),
        ObservationGateRecord("BRIDGE_TO_OBSERVATION_COVERAGE", bridge_coverage >= config["minimum_bridge_coverage_percent"], round(bridge_coverage, 10), float(config["minimum_bridge_coverage_percent"]), "CRITICAL", "Observation feed must cover bridge advisories."),
        ObservationGateRecord("REPORTING_INJECTION_PERCENT", reporting_percent >= config["minimum_reporting_injection_percent"], round(reporting_percent, 10), float(config["minimum_reporting_injection_percent"]), "CRITICAL", "Reporting feed must be created for all observations."),
        ObservationGateRecord("READONLY_GUARD_PERCENT", readonly_percent >= config["minimum_readonly_guard_percent"], round(readonly_percent, 10), float(config["minimum_readonly_guard_percent"]), "CRITICAL", "Read-only guard must pass."),
        ObservationGateRecord("NO_INFLUENCE_GUARD_PERCENT", no_influence_percent >= config["minimum_no_influence_guard_percent"], round(no_influence_percent, 10), float(config["minimum_no_influence_guard_percent"]), "CRITICAL", "No-influence guard must pass."),
        ObservationGateRecord("ADVISORY_VS_OBSERVATION_MATCH", comparison_match_percent >= 100.0, round(comparison_match_percent, 10), 100.0, "CRITICAL", "Observation output must match read-only advisory input."),
        ObservationGateRecord("NO_VIRTUAL_TRADER_OVERRIDE", override_count == 0, float(override_count), 0.0, "CRITICAL", "Observation may not override decisions."),
        ObservationGateRecord("NO_CLOSE_ORDER", close_count == 0, float(close_count), 0.0, "CRITICAL", "Observation may not create close orders."),
        ObservationGateRecord("NO_REAL_ORDER", real_count == 0, float(real_count), 0.0, "CRITICAL", "Observation may not create real orders."),
        ObservationGateRecord("NO_RUNTIME_PUBLISH", not _safe_bool(bridge_report.get("runtime_publish_allowed"), False), str(bridge_report.get("runtime_publish_allowed")), "False", "CRITICAL", "Runtime publish must remain disabled."),
        ObservationGateRecord("NO_CONFIG_WRITE", not _safe_bool(bridge_report.get("config_write_allowed"), False), str(bridge_report.get("config_write_allowed")), "False", "CRITICAL", "Config write must remain disabled."),
    ]


def run_exit_repair_observation_only_integration_mega_pack(
    bridge_dir: Path | str = DEFAULT_BRIDGE_DIR,
    shadow_dir: Path | str = DEFAULT_SHADOW_DIR,
    freeze_dir: Path | str = DEFAULT_FREEZE_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
    config: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    bridge_dir = Path(bridge_dir)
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

    bridge_report, shadow_report, freeze_report, bridge_rows, shadow_rows = load_sources(bridge_dir, shadow_dir, freeze_dir)
    observations = build_observation_feed(bridge_rows)
    comparisons = build_comparisons(observations, bridge_rows)
    summaries = build_summaries(observations)
    gates = build_gates(bridge_report, shadow_report, freeze_report, observations, comparisons, cfg)

    _write_csv(output_dir / "exit_repair_observation_feed.csv", [asdict(row) for row in observations])
    _write_csv(output_dir / "exit_repair_advisory_vs_observation_comparison.csv", [asdict(row) for row in comparisons])
    _write_csv(output_dir / "exit_repair_observation_summary.csv", [asdict(row) for row in summaries])
    _write_csv(output_dir / "exit_repair_observation_only_gates.csv", [asdict(row) for row in gates])

    observation_count = len(observations)
    positive_count = sum(1 for row in observations if row.observed_shadow_net_pnl_usd > 0)
    neutral_count = sum(1 for row in observations if row.observed_shadow_net_pnl_usd == 0)
    negative_count = sum(1 for row in observations if row.observed_shadow_net_pnl_usd < 0)
    total_net = sum(row.observed_shadow_net_pnl_usd for row in observations)
    avg_bps = mean([row.observed_shadow_net_bps for row in observations]) if observations else 0.0
    reporting_percent = sum(1 for row in observations if row.reporting_feed_created) / max(observation_count, 1) * 100.0
    readonly_percent = sum(1 for row in observations if row.read_only and row.diagnostic_only and row.observation_only) / max(observation_count, 1) * 100.0
    no_influence_percent = sum(
        1 for row in observations
        if not row.bridge_influence_allowed
        and not row.observation_influence_allowed
        and not row.virtual_trader_decision_override_created
        and not row.exit_decision_changed
        and not row.close_order_created
        and not row.real_order_request_created
        and not row.runtime_exit_logic_change_applied
        and not row.parameter_change_applied
    ) / max(observation_count, 1) * 100.0
    comparison_match_percent = sum(1 for row in comparisons if row.comparison_match) / max(len(comparisons), 1) * 100.0

    critical_fail_count = sum(1 for gate in gates if not gate.passed and gate.severity == "CRITICAL")
    high_fail_count = sum(1 for gate in gates if not gate.passed and gate.severity == "HIGH")
    blockers: List[str] = []
    if critical_fail_count:
        blockers.append("CRITICAL_EXIT_REPAIR_OBSERVATION_ONLY_GATE_FAILURES_PRESENT")
    if high_fail_count:
        blockers.append("HIGH_EXIT_REPAIR_OBSERVATION_ONLY_GATE_FAILURES_PRESENT")
    if not bridge_report:
        blockers.append("SOURCE_VT_READONLY_BRIDGE_REPORT_MISSING")
    if not observations:
        blockers.append("OBSERVATION_FEED_MISSING")
    passed = not blockers

    report = {
        "exit_repair_observation_only_integration_status": STATUS_COMPLETED,
        "exit_repair_observation_only_integration_decision": DECISION_READY if passed else DECISION_HELD,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "target_candidate_id": TARGET_CANDIDATE_ID,
        "source_bridge_report_loaded": bool(bridge_report),
        "source_bridge_decision": bridge_report.get("exit_repair_virtual_trader_readonly_bridge_decision"),
        "source_shadow_report_loaded": bool(shadow_report),
        "source_shadow_decision": shadow_report.get("exit_repair_shadow_replay_contract_validation_decision"),
        "source_freeze_report_loaded": bool(freeze_report),
        "source_freeze_decision": freeze_report.get("exit_repair_contract_freeze_decision"),
        "source_bridge_advisory_count": len(bridge_rows),
        "source_shadow_record_count": len(shadow_rows),
        "observation_feed_count": observation_count,
        "observation_feed_coverage_percent": round(observation_count / max(len(bridge_rows), 1) * 100.0, 10),
        "positive_observation_count": positive_count,
        "neutral_observation_count": neutral_count,
        "negative_observation_count": negative_count,
        "observation_total_shadow_net_pnl_usd": round(total_net, 8),
        "observation_average_shadow_net_bps": round(avg_bps, 10),
        "reporting_feed_created_percent": round(reporting_percent, 10),
        "readonly_guard_pass_percent": round(readonly_percent, 10),
        "no_influence_guard_pass_percent": round(no_influence_percent, 10),
        "advisory_vs_observation_match_percent": round(comparison_match_percent, 10),
        "observation_feed_created": True,
        "advisory_vs_observation_comparison_created": True,
        "observation_summary_created": True,
        "observation_gates_created": True,
        "exit_repair_observation_only_integration_passed": passed,
        "critical_gate_fail_count": critical_fail_count,
        "high_gate_fail_count": high_fail_count,
        **NO_EXECUTION_FLAGS,
        "no_close_preserved": True,
        "no_execution_preserved": True,
        "risk_final_authority": True,
        "next_paper_lifecycle_shadow_evaluation_mega_pack_allowed": passed,
        "next_runtime_exit_logic_change_allowed": False,
        "next_paper_close_order_allowed": False,
        "next_real_order_allowed": False,
        "blocker_summary": sorted(set(blockers)),
    }
    _write_json(output_dir / "exit_repair_observation_only_integration_report.json", report)

    if progress:
        for key in [
            "exit_repair_observation_only_integration_status",
            "exit_repair_observation_only_integration_decision",
            "version",
            "target_candidate_id",
            "source_bridge_decision",
            "source_shadow_decision",
            "source_freeze_decision",
            "source_bridge_advisory_count",
            "source_shadow_record_count",
            "observation_feed_count",
            "observation_feed_coverage_percent",
            "positive_observation_count",
            "neutral_observation_count",
            "negative_observation_count",
            "observation_total_shadow_net_pnl_usd",
            "observation_average_shadow_net_bps",
            "reporting_feed_created_percent",
            "readonly_guard_pass_percent",
            "no_influence_guard_pass_percent",
            "advisory_vs_observation_match_percent",
            "bridge_influence_allowed",
            "observation_influence_allowed",
            "virtual_trader_decision_override_allowed",
            "orchestrator_influence_allowed",
            "risk_engine_influence_allowed",
            "paper_close_order_created",
            "real_order_request_created",
            "real_order_submitted",
            "live_trading_enabled",
            "runtime_publish_allowed",
            "config_write_allowed",
            "exit_repair_observation_only_integration_passed",
            "critical_gate_fail_count",
            "high_gate_fail_count",
            "risk_final_authority",
            "next_paper_lifecycle_shadow_evaluation_mega_pack_allowed",
            "next_runtime_exit_logic_change_allowed",
            "next_paper_close_order_allowed",
            "next_real_order_allowed",
            "blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")

    return report


def run_default_exit_repair_observation_only_integration_mega_pack(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_exit_repair_observation_only_integration_mega_pack(output_dir=output_dir, overwrite=overwrite, progress=progress)


def main() -> None:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--bridge-dir", default=str(DEFAULT_BRIDGE_DIR))
    parser.add_argument("--shadow-dir", default=str(DEFAULT_SHADOW_DIR))
    parser.add_argument("--freeze-dir", default=str(DEFAULT_FREEZE_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    run_exit_repair_observation_only_integration_mega_pack(
        bridge_dir=Path(args.bridge_dir),
        shadow_dir=Path(args.shadow_dir),
        freeze_dir=Path(args.freeze_dir),
        output_dir=Path(args.output_dir),
        overwrite=args.overwrite,
        progress=args.progress,
    )


if __name__ == "__main__":
    main()
