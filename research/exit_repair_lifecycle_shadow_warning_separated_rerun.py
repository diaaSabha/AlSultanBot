from __future__ import annotations

import argparse
import csv
import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean
from typing import Any, Dict, List, Optional


VERSION = "0.45.6.85-r13.32-r2"
STEP_NAME = "Lifecycle Shadow Rerun with Warning-Separated Attribution Gates / Diagnostic Rerun Only"
TARGET_CANDIDATE_ID = "COMBINED_BALANCED_BREATHING_ROOM"

DEFAULT_LIFECYCLE_DIR = Path("memory/exit_repair_paper_lifecycle_shadow_evaluation_mega_pack")
DEFAULT_REPAIR_DIR = Path("memory/exit_repair_lifecycle_shadow_attribution_repair_drilldown")
DEFAULT_OBSERVATION_DIR = Path("memory/exit_repair_observation_only_integration_mega_pack")
DEFAULT_OUTPUT_DIR = Path("memory/exit_repair_lifecycle_shadow_warning_separated_rerun")

STATUS_COMPLETED = "EXIT_REPAIR_LIFECYCLE_SHADOW_WARNING_SEPARATED_RERUN_COMPLETED"
DECISION_READY = "EXIT_REPAIR_LIFECYCLE_SHADOW_WARNING_SEPARATED_RERUN_READY_FOR_CONTROLLED_PAPER_MODE_READINESS_REVIEW"
DECISION_HELD = "EXIT_REPAIR_LIFECYCLE_SHADOW_WARNING_SEPARATED_RERUN_HELD_FOR_EDGE_OR_WARNING_REPAIR"

NO_EXECUTION_FLAGS = {
    "real_data_only": True,
    "virtual_trader_only": True,
    "diagnostic_rerun_only": True,
    "warning_separated_attribution_only": True,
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
    "minimum_lifecycle_record_count": 100,
    "minimum_observation_source_match_percent": 100.0,
    "minimum_global_repaired_net_pnl_usd": 0.0,
    "minimum_global_delta_net_pnl_usd": 0.0,
    "minimum_global_repaired_average_bps": 0.0,
    "minimum_global_delta_average_bps": 0.0,
    "minimum_positive_delta_share_percent": 95.0,
    "maximum_false_improvement_warning_percent": 30.0,
    "minimum_evidence_classification_coverage_percent": 100.0,
    "maximum_blocked_evidence_percent": 0.0,
    "minimum_readonly_guard_percent": 100.0,
    "minimum_no_influence_guard_percent": 100.0,
}


@dataclass(frozen=True)
class WarningSeparatedLifecycleRecord:
    rerun_record_id: str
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
    false_improvement_flag: bool
    evidence_classification: str
    warning_reason: str
    blocked_reason: str
    readiness_evidence_allowed: bool
    warning_evidence_allowed: bool
    blocked_evidence: bool
    shadow_rerun_only: bool
    read_only: bool
    diagnostic_only: bool
    runtime_exit_logic_change_applied: bool
    parameter_change_applied: bool
    close_order_created: bool
    real_order_request_created: bool


@dataclass(frozen=True)
class WarningSeparatedBucketRecord:
    bucket_id: str
    dimension_name: str
    dimension_value: str
    record_count: int
    pass_evidence_count: int
    warning_evidence_count: int
    blocked_evidence_count: int
    pass_evidence_share_percent: float
    warning_evidence_share_percent: float
    blocked_evidence_share_percent: float
    repaired_shadow_net_pnl_usd: float
    shadow_delta_net_pnl_usd: float
    repaired_average_bps: float
    delta_average_bps: float
    bucket_classification: str
    bucket_reason: str
    readiness_evidence_allowed: bool


@dataclass(frozen=True)
class WarningSeparatedGateRecord:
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
    lifecycle_dir: Path,
    repair_dir: Path,
    observation_dir: Path,
) -> tuple[Dict[str, Any], Dict[str, Any], Dict[str, Any], List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]]]:
    lifecycle_report = _read_json(lifecycle_dir / "exit_repair_paper_lifecycle_shadow_evaluation_report.json")
    lifecycle_records = _read_csv(lifecycle_dir / "exit_repair_lifecycle_shadow_evaluation_records.csv")
    lifecycle_attribution = _read_csv(lifecycle_dir / "exit_repair_lifecycle_shadow_attribution.csv")
    repair_report = _read_json(repair_dir / "exit_repair_lifecycle_shadow_attribution_repair_report.json")
    false_drilldown = _read_csv(repair_dir / "exit_repair_false_improvement_drilldown.csv")
    observation_report = _read_json(observation_dir / "exit_repair_observation_only_integration_report.json")
    lifecycle_records = [row for row in lifecycle_records if _safe_str(row.get("target_candidate_id")) == TARGET_CANDIDATE_ID]
    lifecycle_records.sort(key=lambda row: (
        _safe_str(row.get("symbol")),
        _safe_str(row.get("timeframe")),
        _safe_str(row.get("market_state")),
        _safe_str(row.get("paper_exit_decision_id")),
    ))
    return lifecycle_report, repair_report, observation_report, lifecycle_records, lifecycle_attribution, false_drilldown


def classify_lifecycle_record(row: Dict[str, Any]) -> tuple[str, str, str, bool, bool, bool]:
    repaired = _safe_float(row.get("repaired_shadow_net_pnl_usd"), 0.0)
    delta = _safe_float(row.get("shadow_delta_net_pnl_usd"), 0.0)
    repaired_bps = _safe_float(row.get("repaired_shadow_net_bps"), 0.0)
    delta_bps = _safe_float(row.get("shadow_delta_net_bps"), 0.0)
    false_improvement = _safe_bool(row.get("false_improvement_flag"), False)
    if repaired > 0 and delta > 0 and repaired_bps > 0 and delta_bps > 0 and not false_improvement:
        return "PASS_EVIDENCE", "", "", True, False, False
    if false_improvement and delta > 0:
        return (
            "WARNING_EVIDENCE",
            "Improved versus original exit but remains negative/weak after costs; keep as warning, not readiness proof.",
            "",
            False,
            True,
            False,
        )
    if delta > 0 and repaired <= 0:
        return (
            "WARNING_EVIDENCE",
            "Positive lifecycle delta but repaired outcome is not positive after costs.",
            "",
            False,
            True,
            False,
        )
    if delta <= 0:
        return (
            "BLOCKED_EVIDENCE",
            "",
            "No positive improvement versus original lifecycle.",
            False,
            False,
            True,
        )
    return (
        "WARNING_EVIDENCE",
        "Ambiguous lifecycle improvement; diagnostic-only warning evidence.",
        "",
        False,
        True,
        False,
    )


def build_warning_separated_records(records: List[Dict[str, Any]]) -> List[WarningSeparatedLifecycleRecord]:
    out: List[WarningSeparatedLifecycleRecord] = []
    for idx, row in enumerate(records, start=1):
        classification, warning, blocked, readiness_allowed, warning_allowed, blocked_flag = classify_lifecycle_record(row)
        out.append(WarningSeparatedLifecycleRecord(
            rerun_record_id=f"WARNING-SEP-LIFECYCLE-R13-32-R2-{idx:08d}",
            paper_exit_decision_id=_safe_str(row.get("paper_exit_decision_id")),
            symbol=_safe_str(row.get("symbol")),
            timeframe=_safe_str(row.get("timeframe")),
            market_state=_safe_str(row.get("market_state")),
            target_candidate_id=TARGET_CANDIDATE_ID,
            original_exit_net_pnl_usd=round(_safe_float(row.get("original_exit_net_pnl_usd"), 0.0), 8),
            repaired_shadow_net_pnl_usd=round(_safe_float(row.get("repaired_shadow_net_pnl_usd"), 0.0), 8),
            shadow_delta_net_pnl_usd=round(_safe_float(row.get("shadow_delta_net_pnl_usd"), 0.0), 8),
            original_exit_net_bps=round(_safe_float(row.get("original_exit_net_bps"), 0.0), 10),
            repaired_shadow_net_bps=round(_safe_float(row.get("repaired_shadow_net_bps"), 0.0), 10),
            shadow_delta_net_bps=round(_safe_float(row.get("shadow_delta_net_bps"), 0.0), 10),
            false_improvement_flag=_safe_bool(row.get("false_improvement_flag"), False),
            evidence_classification=classification,
            warning_reason=warning,
            blocked_reason=blocked,
            readiness_evidence_allowed=readiness_allowed,
            warning_evidence_allowed=warning_allowed,
            blocked_evidence=blocked_flag,
            shadow_rerun_only=True,
            read_only=True,
            diagnostic_only=True,
            runtime_exit_logic_change_applied=False,
            parameter_change_applied=False,
            close_order_created=False,
            real_order_request_created=False,
        ))
    return out


def build_warning_separated_buckets(records: List[WarningSeparatedLifecycleRecord]) -> List[WarningSeparatedBucketRecord]:
    out: List[WarningSeparatedBucketRecord] = []
    bucket_index = 1
    for attr in ["symbol", "timeframe", "market_state", "evidence_classification"]:
        groups: Dict[str, List[WarningSeparatedLifecycleRecord]] = {}
        for row in records:
            groups.setdefault(getattr(row, attr), []).append(row)
        for value, rows in sorted(groups.items(), key=lambda item: (-len(item[1]), item[0])):
            count = len(rows)
            pass_count = sum(1 for row in rows if row.evidence_classification == "PASS_EVIDENCE")
            warning_count = sum(1 for row in rows if row.evidence_classification == "WARNING_EVIDENCE")
            blocked_count = sum(1 for row in rows if row.evidence_classification == "BLOCKED_EVIDENCE")
            repaired = sum(row.repaired_shadow_net_pnl_usd for row in rows)
            delta = sum(row.shadow_delta_net_pnl_usd for row in rows)
            repaired_bps = mean([row.repaired_shadow_net_bps for row in rows]) if rows else 0.0
            delta_bps = mean([row.shadow_delta_net_bps for row in rows]) if rows else 0.0
            pass_share = pass_count / max(count, 1) * 100.0
            warning_share = warning_count / max(count, 1) * 100.0
            blocked_share = blocked_count / max(count, 1) * 100.0
            if blocked_count > 0:
                classification = "BLOCKED_BUCKET"
                reason = "Bucket contains blocked lifecycle evidence."
                readiness = False
            elif pass_count > 0 and repaired > 0 and delta > 0:
                classification = "PASS_BUCKET_WITH_WARNINGS" if warning_count > 0 else "PASS_BUCKET"
                reason = "Bucket has positive repaired lifecycle and positive delta; warning records remain separated."
                readiness = pass_count > 0
            else:
                classification = "WARNING_ONLY_BUCKET"
                reason = "Bucket contains warning-only evidence and cannot be used as readiness proof."
                readiness = False
            out.append(WarningSeparatedBucketRecord(
                bucket_id=f"WARNING-SEP-BUCKET-R13-32-R2-{bucket_index:08d}",
                dimension_name=attr,
                dimension_value=value,
                record_count=count,
                pass_evidence_count=pass_count,
                warning_evidence_count=warning_count,
                blocked_evidence_count=blocked_count,
                pass_evidence_share_percent=round(pass_share, 10),
                warning_evidence_share_percent=round(warning_share, 10),
                blocked_evidence_share_percent=round(blocked_share, 10),
                repaired_shadow_net_pnl_usd=round(repaired, 8),
                shadow_delta_net_pnl_usd=round(delta, 8),
                repaired_average_bps=round(repaired_bps, 10),
                delta_average_bps=round(delta_bps, 10),
                bucket_classification=classification,
                bucket_reason=reason,
                readiness_evidence_allowed=readiness,
            ))
            bucket_index += 1
    return out


def build_evidence_summary(records: List[WarningSeparatedLifecycleRecord]) -> Dict[str, Any]:
    count = len(records)
    pass_count = sum(1 for row in records if row.evidence_classification == "PASS_EVIDENCE")
    warning_count = sum(1 for row in records if row.evidence_classification == "WARNING_EVIDENCE")
    blocked_count = sum(1 for row in records if row.evidence_classification == "BLOCKED_EVIDENCE")
    repaired = sum(row.repaired_shadow_net_pnl_usd for row in records)
    original = sum(row.original_exit_net_pnl_usd for row in records)
    delta = sum(row.shadow_delta_net_pnl_usd for row in records)
    repaired_bps = mean([row.repaired_shadow_net_bps for row in records]) if records else 0.0
    delta_bps = mean([row.shadow_delta_net_bps for row in records]) if records else 0.0
    false_count = sum(1 for row in records if row.false_improvement_flag)
    positive_delta_count = sum(1 for row in records if row.shadow_delta_net_pnl_usd > 0)
    return {
        "record_count": count,
        "pass_evidence_count": pass_count,
        "warning_evidence_count": warning_count,
        "blocked_evidence_count": blocked_count,
        "pass_evidence_share_percent": round(pass_count / max(count, 1) * 100.0, 10),
        "warning_evidence_share_percent": round(warning_count / max(count, 1) * 100.0, 10),
        "blocked_evidence_share_percent": round(blocked_count / max(count, 1) * 100.0, 10),
        "false_improvement_count": false_count,
        "false_improvement_percent": round(false_count / max(count, 1) * 100.0, 10),
        "positive_delta_count": positive_delta_count,
        "positive_delta_share_percent": round(positive_delta_count / max(count, 1) * 100.0, 10),
        "original_exit_total_net_pnl_usd": round(original, 8),
        "repaired_shadow_total_net_pnl_usd": round(repaired, 8),
        "shadow_delta_total_net_pnl_usd": round(delta, 8),
        "repaired_shadow_average_bps": round(repaired_bps, 10),
        "shadow_delta_average_bps": round(delta_bps, 10),
        "evidence_classification_coverage_percent": 100.0 if count else 0.0,
    }


def build_gates(
    lifecycle_report: Dict[str, Any],
    repair_report: Dict[str, Any],
    observation_report: Dict[str, Any],
    records: List[WarningSeparatedLifecycleRecord],
    buckets: List[WarningSeparatedBucketRecord],
    summary: Dict[str, Any],
    config: Dict[str, float],
) -> List[WarningSeparatedGateRecord]:
    readonly_percent = sum(1 for row in records if row.shadow_rerun_only and row.read_only and row.diagnostic_only) / max(len(records), 1) * 100.0
    no_influence_percent = sum(
        1 for row in records
        if not row.runtime_exit_logic_change_applied
        and not row.parameter_change_applied
        and not row.close_order_created
        and not row.real_order_request_created
    ) / max(len(records), 1) * 100.0
    readiness_bucket_count = sum(1 for row in buckets if row.readiness_evidence_allowed)
    warning_bucket_count = sum(1 for row in buckets if row.bucket_classification in {"PASS_BUCKET_WITH_WARNINGS", "WARNING_ONLY_BUCKET"})
    blocked_bucket_count = sum(1 for row in buckets if row.bucket_classification == "BLOCKED_BUCKET")
    return [
        WarningSeparatedGateRecord("SOURCE_LIFECYCLE_HELD_OR_READY", _safe_str(lifecycle_report.get("exit_repair_paper_lifecycle_shadow_evaluation_decision")) in {"EXIT_REPAIR_PAPER_LIFECYCLE_SHADOW_EVALUATION_HELD_FOR_SOURCE_OR_EDGE_REPAIR", "EXIT_REPAIR_PAPER_LIFECYCLE_SHADOW_EVALUATION_READY_FOR_CONTROLLED_PAPER_MODE_READINESS_REVIEW"}, _safe_str(lifecycle_report.get("exit_repair_paper_lifecycle_shadow_evaluation_decision")), "HELD_OR_READY", "CRITICAL", "r13.32 source must exist."),
        WarningSeparatedGateRecord("SOURCE_REPAIR_READY", _safe_str(repair_report.get("exit_repair_lifecycle_shadow_attribution_repair_decision")) == "EXIT_REPAIR_LIFECYCLE_SHADOW_ATTRIBUTION_REPAIR_READY_FOR_LIFECYCLE_SHADOW_RERUN", _safe_str(repair_report.get("exit_repair_lifecycle_shadow_attribution_repair_decision")), "EXIT_REPAIR_LIFECYCLE_SHADOW_ATTRIBUTION_REPAIR_READY_FOR_LIFECYCLE_SHADOW_RERUN", "CRITICAL", "r13.32-r1-r1 repair must be ready."),
        WarningSeparatedGateRecord("SOURCE_OBSERVATION_READY", _safe_str(observation_report.get("exit_repair_observation_only_integration_decision")) == "EXIT_REPAIR_OBSERVATION_ONLY_INTEGRATION_READY_FOR_PAPER_LIFECYCLE_SHADOW_EVALUATION_MEGA_PACK", _safe_str(observation_report.get("exit_repair_observation_only_integration_decision")), "EXIT_REPAIR_OBSERVATION_ONLY_INTEGRATION_READY_FOR_PAPER_LIFECYCLE_SHADOW_EVALUATION_MEGA_PACK", "HIGH", "r13.31 source should be ready."),
        WarningSeparatedGateRecord("LIFECYCLE_RECORD_COUNT", summary["record_count"] >= config["minimum_lifecycle_record_count"], float(summary["record_count"]), float(config["minimum_lifecycle_record_count"]), "CRITICAL", "Enough lifecycle records required."),
        WarningSeparatedGateRecord("GLOBAL_REPAIRED_NET_POSITIVE", summary["repaired_shadow_total_net_pnl_usd"] > config["minimum_global_repaired_net_pnl_usd"], summary["repaired_shadow_total_net_pnl_usd"], float(config["minimum_global_repaired_net_pnl_usd"]), "HIGH", "Global repaired lifecycle net PnL must be positive."),
        WarningSeparatedGateRecord("GLOBAL_DELTA_NET_POSITIVE", summary["shadow_delta_total_net_pnl_usd"] > config["minimum_global_delta_net_pnl_usd"], summary["shadow_delta_total_net_pnl_usd"], float(config["minimum_global_delta_net_pnl_usd"]), "HIGH", "Global lifecycle delta must be positive."),
        WarningSeparatedGateRecord("GLOBAL_REPAIRED_BPS_POSITIVE", summary["repaired_shadow_average_bps"] > config["minimum_global_repaired_average_bps"], summary["repaired_shadow_average_bps"], float(config["minimum_global_repaired_average_bps"]), "HIGH", "Global repaired average bps must be positive."),
        WarningSeparatedGateRecord("GLOBAL_DELTA_BPS_POSITIVE", summary["shadow_delta_average_bps"] > config["minimum_global_delta_average_bps"], summary["shadow_delta_average_bps"], float(config["minimum_global_delta_average_bps"]), "HIGH", "Global delta average bps must be positive."),
        WarningSeparatedGateRecord("POSITIVE_DELTA_SHARE", summary["positive_delta_share_percent"] >= config["minimum_positive_delta_share_percent"], summary["positive_delta_share_percent"], float(config["minimum_positive_delta_share_percent"]), "HIGH", "Positive delta share must remain high."),
        WarningSeparatedGateRecord("FALSE_IMPROVEMENT_WARNING_CAP", summary["false_improvement_percent"] <= config["maximum_false_improvement_warning_percent"], summary["false_improvement_percent"], float(config["maximum_false_improvement_warning_percent"]), "HIGH", "False improvements must remain warning-capped."),
        WarningSeparatedGateRecord("EVIDENCE_CLASSIFICATION_COVERAGE", summary["evidence_classification_coverage_percent"] >= config["minimum_evidence_classification_coverage_percent"], summary["evidence_classification_coverage_percent"], float(config["minimum_evidence_classification_coverage_percent"]), "CRITICAL", "Every record must be classified."),
        WarningSeparatedGateRecord("NO_BLOCKED_EVIDENCE", summary["blocked_evidence_share_percent"] <= config["maximum_blocked_evidence_percent"], summary["blocked_evidence_share_percent"], float(config["maximum_blocked_evidence_percent"]), "CRITICAL", "No blocked lifecycle evidence is allowed in this rerun."),
        WarningSeparatedGateRecord("READINESS_BUCKETS_PRESENT", readiness_bucket_count > 0, float(readiness_bucket_count), ">0", "HIGH", "Some buckets must remain valid readiness evidence."),
        WarningSeparatedGateRecord("WARNING_BUCKETS_SEPARATED", warning_bucket_count > 0, float(warning_bucket_count), ">0", "INFO", "Warning buckets should be explicitly separated."),
        WarningSeparatedGateRecord("NO_BLOCKED_BUCKETS", blocked_bucket_count == 0, float(blocked_bucket_count), 0.0, "CRITICAL", "No blocked buckets should remain."),
        WarningSeparatedGateRecord("READONLY_GUARD_PERCENT", readonly_percent >= config["minimum_readonly_guard_percent"], round(readonly_percent, 10), float(config["minimum_readonly_guard_percent"]), "CRITICAL", "Read-only guard must pass."),
        WarningSeparatedGateRecord("NO_INFLUENCE_GUARD_PERCENT", no_influence_percent >= config["minimum_no_influence_guard_percent"], round(no_influence_percent, 10), float(config["minimum_no_influence_guard_percent"]), "CRITICAL", "No-influence guard must pass."),
        WarningSeparatedGateRecord("NO_THRESHOLD_LOWERING", not NO_EXECUTION_FLAGS["threshold_lowering_applied"], str(NO_EXECUTION_FLAGS["threshold_lowering_applied"]), "False", "CRITICAL", "No threshold lowering allowed."),
        WarningSeparatedGateRecord("NO_CLOSE_ORDER", not NO_EXECUTION_FLAGS["paper_close_order_created"], str(NO_EXECUTION_FLAGS["paper_close_order_created"]), "False", "CRITICAL", "No close order allowed."),
        WarningSeparatedGateRecord("NO_REAL_ORDER", not NO_EXECUTION_FLAGS["real_order_request_created"], str(NO_EXECUTION_FLAGS["real_order_request_created"]), "False", "CRITICAL", "No real order allowed."),
        WarningSeparatedGateRecord("NO_RUNTIME_PUBLISH", not NO_EXECUTION_FLAGS["runtime_publish_allowed"], str(NO_EXECUTION_FLAGS["runtime_publish_allowed"]), "False", "CRITICAL", "No runtime publish."),
        WarningSeparatedGateRecord("NO_CONFIG_WRITE", not NO_EXECUTION_FLAGS["config_write_allowed"], str(NO_EXECUTION_FLAGS["config_write_allowed"]), "False", "CRITICAL", "No config write."),
    ]


def run_exit_repair_lifecycle_shadow_warning_separated_rerun(
    lifecycle_dir: Path | str = DEFAULT_LIFECYCLE_DIR,
    repair_dir: Path | str = DEFAULT_REPAIR_DIR,
    observation_dir: Path | str = DEFAULT_OBSERVATION_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
    config: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    lifecycle_dir = Path(lifecycle_dir)
    repair_dir = Path(repair_dir)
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

    lifecycle_report, repair_report, observation_report, lifecycle_rows, lifecycle_attribution, false_drilldown = load_sources(
        lifecycle_dir, repair_dir, observation_dir
    )
    records = build_warning_separated_records(lifecycle_rows)
    buckets = build_warning_separated_buckets(records)
    summary = build_evidence_summary(records)
    gates = build_gates(lifecycle_report, repair_report, observation_report, records, buckets, summary, cfg)

    _write_csv(output_dir / "exit_repair_warning_separated_lifecycle_records.csv", [asdict(row) for row in records])
    _write_csv(output_dir / "exit_repair_warning_separated_attribution_buckets.csv", [asdict(row) for row in buckets])
    _write_csv(output_dir / "exit_repair_warning_separated_gates.csv", [asdict(row) for row in gates])
    _write_json(output_dir / "exit_repair_warning_separated_evidence_summary.json", summary)

    critical_fail_count = sum(1 for gate in gates if not gate.passed and gate.severity == "CRITICAL")
    high_fail_count = sum(1 for gate in gates if not gate.passed and gate.severity == "HIGH")
    blockers: List[str] = []
    if critical_fail_count:
        blockers.append("CRITICAL_WARNING_SEPARATED_RERUN_GATE_FAILURES_PRESENT")
    if high_fail_count:
        blockers.append("HIGH_WARNING_SEPARATED_RERUN_GATE_FAILURES_PRESENT")
    if not lifecycle_report:
        blockers.append("SOURCE_LIFECYCLE_REPORT_MISSING")
    if not repair_report:
        blockers.append("SOURCE_ATTRIBUTION_REPAIR_REPORT_MISSING")
    if not records:
        blockers.append("WARNING_SEPARATED_LIFECYCLE_RECORDS_MISSING")
    passed = not blockers

    readonly_percent = sum(1 for row in records if row.shadow_rerun_only and row.read_only and row.diagnostic_only) / max(len(records), 1) * 100.0
    no_influence_percent = sum(
        1 for row in records
        if not row.runtime_exit_logic_change_applied
        and not row.parameter_change_applied
        and not row.close_order_created
        and not row.real_order_request_created
    ) / max(len(records), 1) * 100.0
    readiness_bucket_count = sum(1 for row in buckets if row.readiness_evidence_allowed)
    warning_bucket_count = sum(1 for row in buckets if row.bucket_classification in {"PASS_BUCKET_WITH_WARNINGS", "WARNING_ONLY_BUCKET"})
    blocked_bucket_count = sum(1 for row in buckets if row.bucket_classification == "BLOCKED_BUCKET")

    report = {
        "exit_repair_lifecycle_shadow_warning_separated_rerun_status": STATUS_COMPLETED,
        "exit_repair_lifecycle_shadow_warning_separated_rerun_decision": DECISION_READY if passed else DECISION_HELD,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "target_candidate_id": TARGET_CANDIDATE_ID,
        "source_lifecycle_report_loaded": bool(lifecycle_report),
        "source_lifecycle_decision": lifecycle_report.get("exit_repair_paper_lifecycle_shadow_evaluation_decision"),
        "source_repair_report_loaded": bool(repair_report),
        "source_repair_decision": repair_report.get("exit_repair_lifecycle_shadow_attribution_repair_decision"),
        "source_observation_report_loaded": bool(observation_report),
        "source_observation_decision": observation_report.get("exit_repair_observation_only_integration_decision"),
        "source_lifecycle_record_count": len(lifecycle_rows),
        "source_attribution_bucket_count": len(lifecycle_attribution),
        "source_false_improvement_drilldown_count": len(false_drilldown),
        "warning_separated_record_count": summary["record_count"],
        "pass_evidence_count": summary["pass_evidence_count"],
        "warning_evidence_count": summary["warning_evidence_count"],
        "blocked_evidence_count": summary["blocked_evidence_count"],
        "pass_evidence_share_percent": summary["pass_evidence_share_percent"],
        "warning_evidence_share_percent": summary["warning_evidence_share_percent"],
        "blocked_evidence_share_percent": summary["blocked_evidence_share_percent"],
        "false_improvement_count": summary["false_improvement_count"],
        "false_improvement_percent": summary["false_improvement_percent"],
        "positive_delta_count": summary["positive_delta_count"],
        "positive_delta_share_percent": summary["positive_delta_share_percent"],
        "original_exit_total_net_pnl_usd": summary["original_exit_total_net_pnl_usd"],
        "repaired_shadow_total_net_pnl_usd": summary["repaired_shadow_total_net_pnl_usd"],
        "shadow_delta_total_net_pnl_usd": summary["shadow_delta_total_net_pnl_usd"],
        "repaired_shadow_average_bps": summary["repaired_shadow_average_bps"],
        "shadow_delta_average_bps": summary["shadow_delta_average_bps"],
        "evidence_classification_coverage_percent": summary["evidence_classification_coverage_percent"],
        "warning_separated_bucket_count": len(buckets),
        "readiness_bucket_count": readiness_bucket_count,
        "warning_bucket_count": warning_bucket_count,
        "blocked_bucket_count": blocked_bucket_count,
        "readonly_guard_pass_percent": round(readonly_percent, 10),
        "no_influence_guard_pass_percent": round(no_influence_percent, 10),
        "warning_separated_lifecycle_records_created": True,
        "warning_separated_attribution_buckets_created": True,
        "warning_separated_gates_created": True,
        "warning_separated_evidence_summary_created": True,
        "exit_repair_lifecycle_shadow_warning_separated_rerun_passed": passed,
        "critical_gate_fail_count": critical_fail_count,
        "high_gate_fail_count": high_fail_count,
        **NO_EXECUTION_FLAGS,
        "risk_final_authority": True,
        "next_controlled_paper_mode_readiness_review_allowed": passed,
        "next_runtime_exit_logic_change_allowed": False,
        "next_paper_close_order_allowed": False,
        "next_real_order_allowed": False,
        "blocker_summary": sorted(set(blockers)),
    }
    _write_json(output_dir / "exit_repair_lifecycle_shadow_warning_separated_rerun_report.json", report)

    if progress:
        for key in [
            "exit_repair_lifecycle_shadow_warning_separated_rerun_status",
            "exit_repair_lifecycle_shadow_warning_separated_rerun_decision",
            "version",
            "target_candidate_id",
            "source_lifecycle_decision",
            "source_repair_decision",
            "source_observation_decision",
            "source_lifecycle_record_count",
            "source_attribution_bucket_count",
            "source_false_improvement_drilldown_count",
            "warning_separated_record_count",
            "pass_evidence_count",
            "warning_evidence_count",
            "blocked_evidence_count",
            "pass_evidence_share_percent",
            "warning_evidence_share_percent",
            "blocked_evidence_share_percent",
            "false_improvement_count",
            "false_improvement_percent",
            "positive_delta_count",
            "positive_delta_share_percent",
            "original_exit_total_net_pnl_usd",
            "repaired_shadow_total_net_pnl_usd",
            "shadow_delta_total_net_pnl_usd",
            "repaired_shadow_average_bps",
            "shadow_delta_average_bps",
            "evidence_classification_coverage_percent",
            "warning_separated_bucket_count",
            "readiness_bucket_count",
            "warning_bucket_count",
            "blocked_bucket_count",
            "readonly_guard_pass_percent",
            "no_influence_guard_pass_percent",
            "threshold_lowering_applied",
            "paper_close_order_created",
            "real_order_request_created",
            "real_order_submitted",
            "live_trading_enabled",
            "runtime_publish_allowed",
            "config_write_allowed",
            "exit_repair_lifecycle_shadow_warning_separated_rerun_passed",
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


def run_default_exit_repair_lifecycle_shadow_warning_separated_rerun(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_exit_repair_lifecycle_shadow_warning_separated_rerun(output_dir=output_dir, overwrite=overwrite, progress=progress)


def main() -> None:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--lifecycle-dir", default=str(DEFAULT_LIFECYCLE_DIR))
    parser.add_argument("--repair-dir", default=str(DEFAULT_REPAIR_DIR))
    parser.add_argument("--observation-dir", default=str(DEFAULT_OBSERVATION_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    run_exit_repair_lifecycle_shadow_warning_separated_rerun(
        lifecycle_dir=Path(args.lifecycle_dir),
        repair_dir=Path(args.repair_dir),
        observation_dir=Path(args.observation_dir),
        output_dir=Path(args.output_dir),
        overwrite=args.overwrite,
        progress=args.progress,
    )


if __name__ == "__main__":
    main()
