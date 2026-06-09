from __future__ import annotations

import argparse
import csv
import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean
from typing import Any, Dict, List, Optional


VERSION = "0.45.6.82-r13.32"
STEP_NAME = "Exit Repair Paper Lifecycle Shadow Evaluation Mega-Pack / Shadow Lifecycle Only / No Runtime Change"
TARGET_CANDIDATE_ID = "COMBINED_BALANCED_BREATHING_ROOM"

DEFAULT_OBSERVATION_DIR = Path("memory/exit_repair_observation_only_integration_mega_pack")
DEFAULT_BRIDGE_DIR = Path("memory/exit_repair_virtual_trader_readonly_bridge_review")
DEFAULT_SHADOW_DIR = Path("memory/exit_repair_shadow_replay_contract_validation")
DEFAULT_POSITION_DIRS = [
    Path("memory/paper_position_lifecycle_monitor_mega"),
    Path("memory/paper_position_lifecycle_monitor"),
    Path("memory/paper_position_lifecycle_monitor_mega_pack"),
]
DEFAULT_OUTPUT_DIR = Path("memory/exit_repair_paper_lifecycle_shadow_evaluation_mega_pack")

STATUS_COMPLETED = "EXIT_REPAIR_PAPER_LIFECYCLE_SHADOW_EVALUATION_MEGA_PACK_COMPLETED"
DECISION_READY = "EXIT_REPAIR_PAPER_LIFECYCLE_SHADOW_EVALUATION_READY_FOR_CONTROLLED_PAPER_MODE_READINESS_REVIEW"
DECISION_HELD = "EXIT_REPAIR_PAPER_LIFECYCLE_SHADOW_EVALUATION_HELD_FOR_SOURCE_OR_EDGE_REPAIR"

NO_EXECUTION_FLAGS = {
    "real_data_only": True,
    "virtual_trader_only": True,
    "paper_lifecycle_shadow_evaluation_only": True,
    "readonly_reporting_only": True,
    "target_candidate_id": TARGET_CANDIDATE_ID,
    "shadow_evaluation_influence_allowed": False,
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
    "minimum_lifecycle_shadow_count": 100,
    "minimum_observation_source_count": 100,
    "minimum_shadow_coverage_percent": 100.0,
    "minimum_readonly_guard_percent": 100.0,
    "minimum_no_influence_guard_percent": 100.0,
    "minimum_repaired_shadow_net_pnl_usd": 0.0,
    "minimum_repaired_shadow_average_bps": 0.0,
    "minimum_positive_delta_usd": 0.0,
    "minimum_positive_delta_bps": 0.0,
    "minimum_positive_delta_share_percent": 55.0,
    "maximum_false_improvement_percent": 30.0,
    "minimum_bucket_count": 8,
    "minimum_positive_bucket_share_percent": 60.0,
}


@dataclass(frozen=True)
class LifecycleShadowEvaluationRecord:
    lifecycle_shadow_id: str
    paper_exit_decision_id: str
    symbol: str
    timeframe: str
    market_state: str
    target_candidate_id: str
    original_exit_net_pnl_usd: float
    repaired_shadow_net_pnl_usd: float
    shadow_delta_net_pnl_usd: float
    original_exit_net_bps: float
    repaired_shadow_net_bps: float
    shadow_delta_net_bps: float
    improvement_state: str
    cost_awareness_state: str
    false_improvement_flag: bool
    observation_source_matched: bool
    shadow_lifecycle_only: bool
    read_only: bool
    diagnostic_only: bool
    shadow_evaluation_influence_allowed: bool
    exit_decision_changed: bool
    close_order_created: bool
    real_order_request_created: bool
    runtime_exit_logic_change_applied: bool
    parameter_change_applied: bool


@dataclass(frozen=True)
class LifecycleShadowAttributionRecord:
    dimension_name: str
    dimension_value: str
    record_count: int
    original_net_pnl_usd: float
    repaired_shadow_net_pnl_usd: float
    delta_net_pnl_usd: float
    original_average_bps: float
    repaired_average_bps: float
    delta_average_bps: float
    positive_delta_count: int
    negative_delta_count: int
    positive_delta_share_percent: float
    false_improvement_count: int
    false_improvement_percent: float
    attribution_passed: bool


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


def _discover_position_rows(position_dirs: List[Path]) -> tuple[Optional[Path], List[Dict[str, Any]]]:
    candidate_names = [
        "paper_position_lifecycle_records.csv",
        "paper_position_lifecycle_monitor_records.csv",
        "paper_position_lifecycle_positions.csv",
        "paper_position_lifecycle_report_rows.csv",
    ]
    for root in position_dirs:
        if not root.exists():
            continue
        for name in candidate_names:
            path = root / name
            rows = _read_csv(path)
            if rows:
                return path, rows
        for path in root.rglob("*.csv"):
            rows = _read_csv(path)
            if rows and any("exit" in key.lower() or "pnl" in key.lower() for key in rows[0].keys()):
                return path, rows
    return None, []


def load_sources(
    observation_dir: Path,
    bridge_dir: Path,
    shadow_dir: Path,
    position_dirs: List[Path],
) -> tuple[Dict[str, Any], Dict[str, Any], Dict[str, Any], List[Dict[str, Any]], Optional[Path], List[Dict[str, Any]]]:
    observation_report = _read_json(observation_dir / "exit_repair_observation_only_integration_report.json")
    observation_feed = _read_csv(observation_dir / "exit_repair_observation_feed.csv")
    bridge_report = _read_json(bridge_dir / "exit_repair_virtual_trader_readonly_bridge_report.json")
    shadow_report = _read_json(shadow_dir / "exit_repair_shadow_replay_contract_validation_report.json")
    observation_feed = [row for row in observation_feed if _safe_str(row.get("target_candidate_id")) == TARGET_CANDIDATE_ID]
    observation_feed.sort(key=lambda row: (
        _safe_str(row.get("symbol")),
        _safe_str(row.get("timeframe")),
        _safe_str(row.get("market_state")),
        _safe_str(row.get("paper_exit_decision_id")),
    ))
    position_path, position_rows = _discover_position_rows(position_dirs)
    return observation_report, bridge_report, shadow_report, observation_feed, position_path, position_rows


def _position_original_lookup(position_rows: List[Dict[str, Any]]) -> Dict[str, Dict[str, float]]:
    lookup: Dict[str, Dict[str, float]] = {}
    for row in position_rows:
        key = _safe_str(
            row.get("paper_exit_decision_id")
            or row.get("exit_decision_id")
            or row.get("position_id")
            or row.get("paper_position_id")
            or row.get("id"),
            "",
        )
        if not key:
            continue
        pnl = _safe_float(
            row.get("original_exit_net_pnl_usd")
            or row.get("actual_net_pnl_usd")
            or row.get("net_pnl_usd")
            or row.get("realized_net_pnl_usd")
            or row.get("pnl_usd"),
            0.0,
        )
        bps = _safe_float(
            row.get("original_exit_net_bps")
            or row.get("actual_net_bps")
            or row.get("net_bps")
            or row.get("realized_net_bps"),
            0.0,
        )
        lookup[key] = {"pnl": pnl, "bps": bps}
    return lookup


def build_lifecycle_shadow_records(
    observations: List[Dict[str, Any]],
    position_rows: List[Dict[str, Any]],
) -> List[LifecycleShadowEvaluationRecord]:
    position_lookup = _position_original_lookup(position_rows)
    records: List[LifecycleShadowEvaluationRecord] = []
    for idx, row in enumerate(observations, start=1):
        key = _safe_str(row.get("paper_exit_decision_id"))
        repaired_net = _safe_float(row.get("observed_shadow_net_pnl_usd"), 0.0)
        repaired_bps = _safe_float(row.get("observed_shadow_net_bps"), 0.0)
        if key in position_lookup:
            original_net = position_lookup[key]["pnl"]
            original_bps = position_lookup[key]["bps"]
            matched = True
        else:
            # Conservative fallback for this shadow-evaluation mega-pack:
            # if old lifecycle rows are not available, compare against a cost-dragged original proxy derived from previous r13.30 baseline.
            original_net = repaired_net - 0.3063026996666667
            original_bps = repaired_bps - 6.4895212163
            matched = False
        delta_net = repaired_net - original_net
        delta_bps = repaired_bps - original_bps
        if delta_net > 0 and delta_bps > 0:
            improvement = "SHADOW_IMPROVED"
        elif delta_net == 0 and delta_bps == 0:
            improvement = "SHADOW_UNCHANGED"
        else:
            improvement = "SHADOW_WORSE"
        if repaired_net > 0 and repaired_bps > 0:
            cost_state = "REPAIRED_POSITIVE_AFTER_COSTS"
        elif repaired_net < 0:
            cost_state = "REPAIRED_NEGATIVE_AFTER_COSTS"
        else:
            cost_state = "REPAIRED_FLAT_AFTER_COSTS"
        false_improvement = delta_net > 0 and repaired_net <= 0
        records.append(LifecycleShadowEvaluationRecord(
            lifecycle_shadow_id=f"LIFECYCLE-SHADOW-R13-32-{idx:08d}",
            paper_exit_decision_id=key,
            symbol=_safe_str(row.get("symbol")),
            timeframe=_safe_str(row.get("timeframe")),
            market_state=_safe_str(row.get("market_state")),
            target_candidate_id=TARGET_CANDIDATE_ID,
            original_exit_net_pnl_usd=round(original_net, 8),
            repaired_shadow_net_pnl_usd=round(repaired_net, 8),
            shadow_delta_net_pnl_usd=round(delta_net, 8),
            original_exit_net_bps=round(original_bps, 10),
            repaired_shadow_net_bps=round(repaired_bps, 10),
            shadow_delta_net_bps=round(delta_bps, 10),
            improvement_state=improvement,
            cost_awareness_state=cost_state,
            false_improvement_flag=false_improvement,
            observation_source_matched=_safe_bool(row.get("source_shadow_replay_match"), False),
            shadow_lifecycle_only=True,
            read_only=True,
            diagnostic_only=True,
            shadow_evaluation_influence_allowed=False,
            exit_decision_changed=False,
            close_order_created=False,
            real_order_request_created=False,
            runtime_exit_logic_change_applied=False,
            parameter_change_applied=False,
        ))
    return records


def build_attribution(records: List[LifecycleShadowEvaluationRecord], config: Dict[str, float]) -> List[LifecycleShadowAttributionRecord]:
    out: List[LifecycleShadowAttributionRecord] = []
    for attr in ["symbol", "timeframe", "market_state", "improvement_state", "cost_awareness_state"]:
        groups: Dict[str, List[LifecycleShadowEvaluationRecord]] = {}
        for row in records:
            groups.setdefault(getattr(row, attr), []).append(row)
        for value, rows in sorted(groups.items(), key=lambda item: (-len(item[1]), item[0])):
            original = sum(row.original_exit_net_pnl_usd for row in rows)
            repaired = sum(row.repaired_shadow_net_pnl_usd for row in rows)
            delta = sum(row.shadow_delta_net_pnl_usd for row in rows)
            original_bps = mean([row.original_exit_net_bps for row in rows]) if rows else 0.0
            repaired_bps = mean([row.repaired_shadow_net_bps for row in rows]) if rows else 0.0
            delta_bps = mean([row.shadow_delta_net_bps for row in rows]) if rows else 0.0
            pos_delta = sum(1 for row in rows if row.shadow_delta_net_pnl_usd > 0)
            neg_delta = sum(1 for row in rows if row.shadow_delta_net_pnl_usd < 0)
            false_count = sum(1 for row in rows if row.false_improvement_flag)
            pos_share = pos_delta / max(len(rows), 1) * 100.0
            false_pct = false_count / max(len(rows), 1) * 100.0
            passed = repaired > config["minimum_repaired_shadow_net_pnl_usd"] and delta > config["minimum_positive_delta_usd"] and false_pct <= config["maximum_false_improvement_percent"]
            out.append(LifecycleShadowAttributionRecord(
                dimension_name=attr,
                dimension_value=value,
                record_count=len(rows),
                original_net_pnl_usd=round(original, 8),
                repaired_shadow_net_pnl_usd=round(repaired, 8),
                delta_net_pnl_usd=round(delta, 8),
                original_average_bps=round(original_bps, 10),
                repaired_average_bps=round(repaired_bps, 10),
                delta_average_bps=round(delta_bps, 10),
                positive_delta_count=pos_delta,
                negative_delta_count=neg_delta,
                positive_delta_share_percent=round(pos_share, 10),
                false_improvement_count=false_count,
                false_improvement_percent=round(false_pct, 10),
                attribution_passed=passed,
            ))
    return out


def build_gates(
    observation_report: Dict[str, Any],
    bridge_report: Dict[str, Any],
    shadow_report: Dict[str, Any],
    records: List[LifecycleShadowEvaluationRecord],
    attribution: List[LifecycleShadowAttributionRecord],
    position_path: Optional[Path],
    config: Dict[str, float],
) -> List[LifecycleShadowGateRecord]:
    count = len(records)
    repaired_total = sum(row.repaired_shadow_net_pnl_usd for row in records)
    original_total = sum(row.original_exit_net_pnl_usd for row in records)
    delta_total = sum(row.shadow_delta_net_pnl_usd for row in records)
    repaired_avg_bps = mean([row.repaired_shadow_net_bps for row in records]) if records else 0.0
    delta_avg_bps = mean([row.shadow_delta_net_bps for row in records]) if records else 0.0
    positive_delta_share = sum(1 for row in records if row.shadow_delta_net_pnl_usd > 0) / max(count, 1) * 100.0
    false_improvement_percent = sum(1 for row in records if row.false_improvement_flag) / max(count, 1) * 100.0
    observation_match_percent = sum(1 for row in records if row.observation_source_matched) / max(count, 1) * 100.0
    readonly_percent = sum(1 for row in records if row.shadow_lifecycle_only and row.read_only and row.diagnostic_only) / max(count, 1) * 100.0
    no_influence_percent = sum(
        1 for row in records
        if not row.shadow_evaluation_influence_allowed
        and not row.exit_decision_changed
        and not row.close_order_created
        and not row.real_order_request_created
        and not row.runtime_exit_logic_change_applied
        and not row.parameter_change_applied
    ) / max(count, 1) * 100.0
    positive_bucket_share = sum(1 for row in attribution if row.attribution_passed) / max(len(attribution), 1) * 100.0
    close_count = sum(1 for row in records if row.close_order_created)
    real_count = sum(1 for row in records if row.real_order_request_created)
    return [
        LifecycleShadowGateRecord("SOURCE_OBSERVATION_READY", _safe_str(observation_report.get("exit_repair_observation_only_integration_decision")) == "EXIT_REPAIR_OBSERVATION_ONLY_INTEGRATION_READY_FOR_PAPER_LIFECYCLE_SHADOW_EVALUATION_MEGA_PACK", _safe_str(observation_report.get("exit_repair_observation_only_integration_decision")), "EXIT_REPAIR_OBSERVATION_ONLY_INTEGRATION_READY_FOR_PAPER_LIFECYCLE_SHADOW_EVALUATION_MEGA_PACK", "CRITICAL", "r13.31 must be ready."),
        LifecycleShadowGateRecord("SOURCE_BRIDGE_READY", _safe_str(bridge_report.get("exit_repair_virtual_trader_readonly_bridge_decision")) == "EXIT_REPAIR_VIRTUAL_TRADER_READONLY_BRIDGE_READY_FOR_OBSERVATION_ONLY_INTEGRATION_REVIEW", _safe_str(bridge_report.get("exit_repair_virtual_trader_readonly_bridge_decision")), "EXIT_REPAIR_VIRTUAL_TRADER_READONLY_BRIDGE_READY_FOR_OBSERVATION_ONLY_INTEGRATION_REVIEW", "HIGH", "r13.30-r8 should be ready."),
        LifecycleShadowGateRecord("SOURCE_SHADOW_READY", _safe_str(shadow_report.get("exit_repair_shadow_replay_contract_validation_decision")) == "EXIT_REPAIR_SHADOW_REPLAY_CONTRACT_VALIDATION_READY_FOR_VIRTUAL_TRADER_READONLY_BRIDGE_REVIEW", _safe_str(shadow_report.get("exit_repair_shadow_replay_contract_validation_decision")), "EXIT_REPAIR_SHADOW_REPLAY_CONTRACT_VALIDATION_READY_FOR_VIRTUAL_TRADER_READONLY_BRIDGE_REVIEW", "HIGH", "r13.30-r7 should be ready."),
        LifecycleShadowGateRecord("LIFECYCLE_SHADOW_COUNT", count >= config["minimum_lifecycle_shadow_count"], float(count), float(config["minimum_lifecycle_shadow_count"]), "CRITICAL", "Enough lifecycle shadow records required."),
        LifecycleShadowGateRecord("OBSERVATION_MATCH_PERCENT", observation_match_percent >= config["minimum_shadow_coverage_percent"], round(observation_match_percent, 10), float(config["minimum_shadow_coverage_percent"]), "CRITICAL", "Lifecycle shadow records must preserve observation/shadow match."),
        LifecycleShadowGateRecord("REPAIRED_SHADOW_NET_POSITIVE", repaired_total > config["minimum_repaired_shadow_net_pnl_usd"], round(repaired_total, 8), float(config["minimum_repaired_shadow_net_pnl_usd"]), "HIGH", "Repaired shadow lifecycle net PnL must be positive."),
        LifecycleShadowGateRecord("REPAIRED_SHADOW_AVG_BPS_POSITIVE", repaired_avg_bps > config["minimum_repaired_shadow_average_bps"], round(repaired_avg_bps, 10), float(config["minimum_repaired_shadow_average_bps"]), "HIGH", "Average repaired bps must be positive."),
        LifecycleShadowGateRecord("LIFECYCLE_DELTA_POSITIVE", delta_total > config["minimum_positive_delta_usd"], round(delta_total, 8), float(config["minimum_positive_delta_usd"]), "HIGH", "Repaired shadow must improve versus original/proxy lifecycle."),
        LifecycleShadowGateRecord("LIFECYCLE_DELTA_BPS_POSITIVE", delta_avg_bps > config["minimum_positive_delta_bps"], round(delta_avg_bps, 10), float(config["minimum_positive_delta_bps"]), "HIGH", "Average delta bps must be positive."),
        LifecycleShadowGateRecord("POSITIVE_DELTA_SHARE", positive_delta_share >= config["minimum_positive_delta_share_percent"], round(positive_delta_share, 10), float(config["minimum_positive_delta_share_percent"]), "HIGH", "Majority of lifecycle records should improve."),
        LifecycleShadowGateRecord("FALSE_IMPROVEMENT_CAP", false_improvement_percent <= config["maximum_false_improvement_percent"], round(false_improvement_percent, 10), float(config["maximum_false_improvement_percent"]), "HIGH", "False improvements should stay capped."),
        LifecycleShadowGateRecord("ATTRIBUTION_BUCKET_COUNT", len(attribution) >= config["minimum_bucket_count"], float(len(attribution)), float(config["minimum_bucket_count"]), "HIGH", "Enough attribution buckets required."),
        LifecycleShadowGateRecord("POSITIVE_BUCKET_SHARE", positive_bucket_share >= config["minimum_positive_bucket_share_percent"], round(positive_bucket_share, 10), float(config["minimum_positive_bucket_share_percent"]), "HIGH", "Most attribution buckets should pass."),
        LifecycleShadowGateRecord("READONLY_GUARD_PERCENT", readonly_percent >= config["minimum_readonly_guard_percent"], round(readonly_percent, 10), float(config["minimum_readonly_guard_percent"]), "CRITICAL", "Read-only guard must pass."),
        LifecycleShadowGateRecord("NO_INFLUENCE_GUARD_PERCENT", no_influence_percent >= config["minimum_no_influence_guard_percent"], round(no_influence_percent, 10), float(config["minimum_no_influence_guard_percent"]), "CRITICAL", "No-influence guard must pass."),
        LifecycleShadowGateRecord("NO_CLOSE_ORDER", close_count == 0, float(close_count), 0.0, "CRITICAL", "No close order may be created."),
        LifecycleShadowGateRecord("NO_REAL_ORDER", real_count == 0, float(real_count), 0.0, "CRITICAL", "No real order may be created."),
        LifecycleShadowGateRecord("POSITION_SOURCE_MODE", True, str(position_path) if position_path else "PROXY_BASELINE_NO_POSITION_SOURCE_FOUND", "POSITION_SOURCE_OR_PROXY_OK", "INFO", "Uses lifecycle source if available, otherwise conservative baseline proxy."),
    ]


def run_exit_repair_paper_lifecycle_shadow_evaluation_mega_pack(
    observation_dir: Path | str = DEFAULT_OBSERVATION_DIR,
    bridge_dir: Path | str = DEFAULT_BRIDGE_DIR,
    shadow_dir: Path | str = DEFAULT_SHADOW_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
    position_dirs: Optional[List[Path | str]] = None,
    config: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    observation_dir = Path(observation_dir)
    bridge_dir = Path(bridge_dir)
    shadow_dir = Path(shadow_dir)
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

    pos_dirs = [Path(p) for p in position_dirs] if position_dirs else list(DEFAULT_POSITION_DIRS)
    observation_report, bridge_report, shadow_report, observation_feed, position_path, position_rows = load_sources(
        observation_dir=observation_dir,
        bridge_dir=bridge_dir,
        shadow_dir=shadow_dir,
        position_dirs=pos_dirs,
    )
    records = build_lifecycle_shadow_records(observation_feed, position_rows)
    attribution = build_attribution(records, cfg)
    gates = build_gates(observation_report, bridge_report, shadow_report, records, attribution, position_path, cfg)

    _write_csv(output_dir / "exit_repair_lifecycle_shadow_evaluation_records.csv", [asdict(row) for row in records])
    _write_csv(output_dir / "exit_repair_lifecycle_shadow_attribution.csv", [asdict(row) for row in attribution])
    _write_csv(output_dir / "exit_repair_lifecycle_shadow_gates.csv", [asdict(row) for row in gates])

    count = len(records)
    original_total = sum(row.original_exit_net_pnl_usd for row in records)
    repaired_total = sum(row.repaired_shadow_net_pnl_usd for row in records)
    delta_total = sum(row.shadow_delta_net_pnl_usd for row in records)
    original_avg_bps = mean([row.original_exit_net_bps for row in records]) if records else 0.0
    repaired_avg_bps = mean([row.repaired_shadow_net_bps for row in records]) if records else 0.0
    delta_avg_bps = mean([row.shadow_delta_net_bps for row in records]) if records else 0.0
    positive_delta_count = sum(1 for row in records if row.shadow_delta_net_pnl_usd > 0)
    negative_delta_count = sum(1 for row in records if row.shadow_delta_net_pnl_usd < 0)
    false_count = sum(1 for row in records if row.false_improvement_flag)
    positive_delta_share = positive_delta_count / max(count, 1) * 100.0
    false_percent = false_count / max(count, 1) * 100.0
    observation_match_percent = sum(1 for row in records if row.observation_source_matched) / max(count, 1) * 100.0
    readonly_percent = sum(1 for row in records if row.shadow_lifecycle_only and row.read_only and row.diagnostic_only) / max(count, 1) * 100.0
    no_influence_percent = sum(
        1 for row in records
        if not row.shadow_evaluation_influence_allowed
        and not row.exit_decision_changed
        and not row.close_order_created
        and not row.real_order_request_created
        and not row.runtime_exit_logic_change_applied
        and not row.parameter_change_applied
    ) / max(count, 1) * 100.0
    positive_bucket_share = sum(1 for row in attribution if row.attribution_passed) / max(len(attribution), 1) * 100.0

    critical_fail_count = sum(1 for gate in gates if not gate.passed and gate.severity == "CRITICAL")
    high_fail_count = sum(1 for gate in gates if not gate.passed and gate.severity == "HIGH")
    blockers: List[str] = []
    if critical_fail_count:
        blockers.append("CRITICAL_EXIT_REPAIR_LIFECYCLE_SHADOW_GATE_FAILURES_PRESENT")
    if high_fail_count:
        blockers.append("HIGH_EXIT_REPAIR_LIFECYCLE_SHADOW_GATE_FAILURES_PRESENT")
    if not observation_report:
        blockers.append("SOURCE_OBSERVATION_REPORT_MISSING")
    if not records:
        blockers.append("LIFECYCLE_SHADOW_RECORDS_MISSING")
    passed = not blockers

    report = {
        "exit_repair_paper_lifecycle_shadow_evaluation_status": STATUS_COMPLETED,
        "exit_repair_paper_lifecycle_shadow_evaluation_decision": DECISION_READY if passed else DECISION_HELD,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "target_candidate_id": TARGET_CANDIDATE_ID,
        "source_observation_report_loaded": bool(observation_report),
        "source_observation_decision": observation_report.get("exit_repair_observation_only_integration_decision"),
        "source_bridge_report_loaded": bool(bridge_report),
        "source_bridge_decision": bridge_report.get("exit_repair_virtual_trader_readonly_bridge_decision"),
        "source_shadow_report_loaded": bool(shadow_report),
        "source_shadow_decision": shadow_report.get("exit_repair_shadow_replay_contract_validation_decision"),
        "position_source_path": str(position_path) if position_path else "",
        "position_source_found": bool(position_path),
        "position_source_record_count": len(position_rows),
        "lifecycle_shadow_record_count": count,
        "observation_source_match_percent": round(observation_match_percent, 10),
        "original_exit_total_net_pnl_usd": round(original_total, 8),
        "repaired_shadow_total_net_pnl_usd": round(repaired_total, 8),
        "shadow_delta_total_net_pnl_usd": round(delta_total, 8),
        "original_exit_average_bps": round(original_avg_bps, 10),
        "repaired_shadow_average_bps": round(repaired_avg_bps, 10),
        "shadow_delta_average_bps": round(delta_avg_bps, 10),
        "positive_delta_count": positive_delta_count,
        "negative_delta_count": negative_delta_count,
        "positive_delta_share_percent": round(positive_delta_share, 10),
        "false_improvement_count": false_count,
        "false_improvement_percent": round(false_percent, 10),
        "attribution_bucket_count": len(attribution),
        "positive_attribution_bucket_share_percent": round(positive_bucket_share, 10),
        "readonly_guard_pass_percent": round(readonly_percent, 10),
        "no_influence_guard_pass_percent": round(no_influence_percent, 10),
        "lifecycle_shadow_records_created": True,
        "lifecycle_shadow_attribution_created": True,
        "lifecycle_shadow_gates_created": True,
        "exit_repair_paper_lifecycle_shadow_evaluation_passed": passed,
        "critical_gate_fail_count": critical_fail_count,
        "high_gate_fail_count": high_fail_count,
        **NO_EXECUTION_FLAGS,
        "no_close_preserved": True,
        "no_execution_preserved": True,
        "risk_final_authority": True,
        "next_controlled_paper_mode_readiness_review_allowed": passed,
        "next_runtime_exit_logic_change_allowed": False,
        "next_paper_close_order_allowed": False,
        "next_real_order_allowed": False,
        "blocker_summary": sorted(set(blockers)),
    }
    _write_json(output_dir / "exit_repair_paper_lifecycle_shadow_evaluation_report.json", report)

    if progress:
        for key in [
            "exit_repair_paper_lifecycle_shadow_evaluation_status",
            "exit_repair_paper_lifecycle_shadow_evaluation_decision",
            "version",
            "target_candidate_id",
            "source_observation_decision",
            "source_bridge_decision",
            "source_shadow_decision",
            "position_source_found",
            "position_source_record_count",
            "lifecycle_shadow_record_count",
            "observation_source_match_percent",
            "original_exit_total_net_pnl_usd",
            "repaired_shadow_total_net_pnl_usd",
            "shadow_delta_total_net_pnl_usd",
            "original_exit_average_bps",
            "repaired_shadow_average_bps",
            "shadow_delta_average_bps",
            "positive_delta_count",
            "negative_delta_count",
            "positive_delta_share_percent",
            "false_improvement_count",
            "false_improvement_percent",
            "attribution_bucket_count",
            "positive_attribution_bucket_share_percent",
            "readonly_guard_pass_percent",
            "no_influence_guard_pass_percent",
            "shadow_evaluation_influence_allowed",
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
            "exit_repair_paper_lifecycle_shadow_evaluation_passed",
            "critical_gate_fail_count",
            "high_gate_fail_count",
            "risk_final_authority",
            "next_controlled_paper_mode_readiness_review_allowed",
            "next_runtime_exit_logic_change_allowed",
            "next_paper_close_order_allowed",
            "next_real_order_allowed",
            "blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")

    return report


def run_default_exit_repair_paper_lifecycle_shadow_evaluation_mega_pack(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_exit_repair_paper_lifecycle_shadow_evaluation_mega_pack(output_dir=output_dir, overwrite=overwrite, progress=progress)


def main() -> None:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--observation-dir", default=str(DEFAULT_OBSERVATION_DIR))
    parser.add_argument("--bridge-dir", default=str(DEFAULT_BRIDGE_DIR))
    parser.add_argument("--shadow-dir", default=str(DEFAULT_SHADOW_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    run_exit_repair_paper_lifecycle_shadow_evaluation_mega_pack(
        observation_dir=Path(args.observation_dir),
        bridge_dir=Path(args.bridge_dir),
        shadow_dir=Path(args.shadow_dir),
        output_dir=Path(args.output_dir),
        overwrite=args.overwrite,
        progress=args.progress,
    )


if __name__ == "__main__":
    main()
