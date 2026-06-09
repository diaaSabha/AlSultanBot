from __future__ import annotations

import argparse
import csv
import json
import math
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean, median, pstdev
from typing import Any, Dict, List, Optional, Tuple


VERSION = "0.45.6.49-r13.17-r3"
STEP_NAME = "Symbol-Timeframe Diversification Repair / Post-Selection Concentration Trim"

DEFAULT_LARGE_SAMPLE_DIR = Path("memory/expansion_source_discovery_large_sample_builder")
DEFAULT_SENSITIVITY_DIR = Path("memory/large_sample_diversification_sensitivity_rerun")
DEFAULT_OUTPUT_DIR = Path("memory/symbol_timeframe_diversification_repair")

STATUS_COMPLETED = "SYMBOL_TIMEFRAME_DIVERSIFICATION_REPAIR_COMPLETED"
DECISION_READY = "SYMBOL_TIMEFRAME_DIVERSIFICATION_REPAIR_READY_FOR_CANDIDATE_QUALITY_REVIEW"
DECISION_HELD = "SYMBOL_TIMEFRAME_DIVERSIFICATION_REPAIR_HELD_FOR_CANDIDATE_SOURCE_REPAIR"

NO_EXECUTION_FLAGS = {
    "real_data_only": True,
    "virtual_trader_only": True,
    "paper_execution_enabled": False,
    "paper_order_request_created": False,
    "market_close_order_created": False,
    "real_order_request_created": False,
    "real_order_submitted": False,
    "live_trading_enabled": False,
    "api_key_required": False,
    "private_endpoint_used": False,
    "signed_request_used": False,
    "network_used": False,
    "leverage_activation_allowed": False,
    "paperbroker_activation_allowed": False,
    "runtime_publish_allowed": False,
    "config_write_allowed": False,
}

DEFAULT_CONFIG = {
    "minimum_source_candidate_count": 300,
    "minimum_diversified_candidate_count": 200,
    "target_diversified_candidate_count": 300,
    "maximum_diversified_candidate_count": 500,
    "maximum_top_symbol_share_percent": 45.0,
    "maximum_top_timeframe_share_percent": 45.0,
    "maximum_top_state_share_percent": 85.0,
    "minimum_symbol_count": 3,
    "minimum_timeframe_count": 2,
    "minimum_state_count": 2,
    "minimum_score_retention_percent": 95.0,
    "symbol_cap_percent": 45.0,
    "timeframe_cap_percent": 45.0,
    "state_cap_percent": 85.0,
}


@dataclass(frozen=True)
class DiversifiedCandidateRecord:
    diversified_rank: int
    sample_id: str
    source_file: str
    source_row_number: int
    symbol: str
    timeframe: str
    market_state: str
    large_sample_score: float
    selected_threshold: float
    rotation_bucket: str
    selected_by_policy: bool
    selection_reason: str
    score_source: str
    state_source: str


@dataclass(frozen=True)
class DiversificationPolicyDecisionRecord:
    sample_id: str
    symbol: str
    timeframe: str
    market_state: str
    large_sample_score: float
    decision: str
    reason: str
    symbol_count_after_decision: int
    timeframe_count_after_decision: int
    state_count_after_decision: int


@dataclass(frozen=True)
class DiversificationDistributionRecord:
    dimension_name: str
    dimension_value: str
    candidate_count: int
    candidate_share_percent: float
    avg_score: float
    min_score: float
    max_score: float


@dataclass(frozen=True)
class DiversificationGateRecord:
    gate_name: str
    passed: bool
    observed_value: float
    required_value: float
    severity: str
    detail: str


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None:
            return default
        out = float(value)
        if math.isnan(out) or math.isinf(out):
            return default
        return out
    except Exception:
        return default


def _safe_int(value: Any, default: int = 0) -> int:
    try:
        return int(float(value))
    except Exception:
        return default


def _safe_str(value: Any, default: str = "UNKNOWN") -> str:
    if value is None:
        return default
    out = str(value).strip()
    return out if out else default


def _safe_bool(value: Any, default: bool = False) -> bool:
    text = str(value).strip().lower()
    if text in {"true", "1", "yes", "ready", "passed", "pass", "approved"}:
        return True
    if text in {"false", "0", "no", "blocked", "failed", "fail", "rejected"}:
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


def _score(row: Dict[str, Any]) -> float:
    for key in ["large_sample_score", "expanded_calibrated_score", "calibrated_entry_score", "final_score"]:
        if key in row:
            return _safe_float(row.get(key), 0.0)
    return 0.0


def _is_candidate(row: Dict[str, Any]) -> bool:
    return _safe_bool(row.get("sample_candidate"), False) or _safe_bool(row.get("threshold_passed"), False) or _safe_bool(row.get("final_candidate"), False)


def load_source_candidates(large_sample_dir: Path) -> List[Dict[str, Any]]:
    rows = _read_csv(large_sample_dir / "large_sample_candidates.csv")
    if not rows:
        rows = [row for row in _read_csv(large_sample_dir / "large_sample_records.csv") if _is_candidate(row)]
    rows.sort(key=lambda row: (-_score(row), _safe_str(row.get("symbol")), _safe_str(row.get("timeframe")), _safe_str(row.get("market_state"))))
    return rows


def _row_identity(row: Dict[str, Any], idx: int) -> str:
    sample_id = _safe_str(row.get("sample_id"), "")
    if sample_id:
        return sample_id
    return f"{_safe_str(row.get('source_file'), 'SOURCE')}::{_safe_str(row.get('source_row_number'), str(idx))}"


def _key(row: Dict[str, Any], field: str) -> str:
    return _safe_str(row.get(field), f"UNKNOWN_{field.upper()}")


def _make_record(row: Dict[str, Any], rank: int, sample_id: str, reason: str) -> DiversifiedCandidateRecord:
    symbol = _key(row, "symbol")
    timeframe = _key(row, "timeframe")
    state = _key(row, "market_state")
    return DiversifiedCandidateRecord(
        diversified_rank=rank,
        sample_id=sample_id,
        source_file=_safe_str(row.get("source_file"), ""),
        source_row_number=_safe_int(row.get("source_row_number"), -1),
        symbol=symbol,
        timeframe=timeframe,
        market_state=state,
        large_sample_score=round(_score(row), 10),
        selected_threshold=_safe_float(row.get("selected_threshold"), 0.70),
        rotation_bucket=f"{symbol}|{timeframe}|{state}",
        selected_by_policy=True,
        selection_reason=reason,
        score_source=_safe_str(row.get("score_source"), "UNKNOWN_SCORE_SOURCE"),
        state_source=_safe_str(row.get("state_source"), "UNKNOWN_STATE_SOURCE"),
    )


def _counts(records: List[DiversifiedCandidateRecord], attr: str) -> Dict[str, int]:
    out: Dict[str, int] = {}
    for record in records:
        value = getattr(record, attr)
        out[value] = out.get(value, 0) + 1
    return out


def _top_share(records: List[DiversifiedCandidateRecord], attr: str) -> Tuple[str, int, float]:
    if not records:
        return "NONE", 0, 0.0
    counts = _counts(records, attr)
    value, count = max(counts.items(), key=lambda item: (item[1], item[0]))
    return value, count, count / len(records) * 100.0


def _cap_for_target(target: int, percent: float) -> int:
    return max(1, int(math.floor(target * percent / 100.0)))


def _rank_records(records: List[DiversifiedCandidateRecord]) -> List[DiversifiedCandidateRecord]:
    ranked: List[DiversifiedCandidateRecord] = []
    for idx, record in enumerate(sorted(records, key=lambda r: (-r.large_sample_score, r.symbol, r.timeframe, r.market_state)), start=1):
        ranked.append(DiversifiedCandidateRecord(
            diversified_rank=idx,
            sample_id=record.sample_id,
            source_file=record.source_file,
            source_row_number=record.source_row_number,
            symbol=record.symbol,
            timeframe=record.timeframe,
            market_state=record.market_state,
            large_sample_score=record.large_sample_score,
            selected_threshold=record.selected_threshold,
            rotation_bucket=record.rotation_bucket,
            selected_by_policy=record.selected_by_policy,
            selection_reason=record.selection_reason,
            score_source=record.score_source,
            state_source=record.state_source,
        ))
    return ranked


def _trim_dominant_dimension(
    selected: List[DiversifiedCandidateRecord],
    attr: str,
    cap_percent: float,
    minimum_count: int,
) -> Tuple[List[DiversifiedCandidateRecord], int]:
    removed = 0
    while len(selected) > minimum_count:
        top_value, top_count, top_share = _top_share(selected, attr)
        if top_share <= cap_percent + 1e-12:
            break

        removable = [row for row in selected if getattr(row, attr) == top_value]
        if not removable:
            break

        # Remove the weakest candidate from the dominant dimension.
        weakest = min(removable, key=lambda r: (r.large_sample_score, r.symbol, r.timeframe, r.market_state, r.sample_id))
        selected = [row for row in selected if row.sample_id != weakest.sample_id]
        removed += 1

    return selected, removed


def apply_symbol_timeframe_rotation_policy(
    source_candidates: List[Dict[str, Any]],
    config: Dict[str, float],
) -> Tuple[List[DiversifiedCandidateRecord], List[DiversificationPolicyDecisionRecord]]:
    target = min(
        int(config["target_diversified_candidate_count"]),
        int(config["maximum_diversified_candidate_count"]),
        len(source_candidates),
    )
    symbol_cap = _cap_for_target(target, config["symbol_cap_percent"])
    timeframe_cap = _cap_for_target(target, config["timeframe_cap_percent"])
    state_cap = _cap_for_target(target, config["state_cap_percent"])

    selected: List[DiversifiedCandidateRecord] = []
    decisions: List[DiversificationPolicyDecisionRecord] = []
    selected_ids: set[str] = set()

    # Phase 1: target-quota rotation from small buckets first.
    buckets: Dict[Tuple[str, str, str], List[Dict[str, Any]]] = {}
    for row in source_candidates:
        buckets.setdefault((_key(row, "symbol"), _key(row, "timeframe"), _key(row, "market_state")), []).append(row)
    for bucket_rows in buckets.values():
        bucket_rows.sort(key=lambda row: -_score(row))
    bucket_keys = sorted(buckets.keys(), key=lambda key: (len(buckets[key]), key[0], key[1], key[2]))

    def quota_ok(row: Dict[str, Any]) -> Tuple[bool, str]:
        symbol_counts = _counts(selected, "symbol")
        timeframe_counts = _counts(selected, "timeframe")
        state_counts = _counts(selected, "market_state")
        symbol = _key(row, "symbol")
        timeframe = _key(row, "timeframe")
        state = _key(row, "market_state")
        if symbol_counts.get(symbol, 0) >= symbol_cap:
            return False, "REJECTED_SYMBOL_TARGET_QUOTA"
        if timeframe_counts.get(timeframe, 0) >= timeframe_cap:
            return False, "REJECTED_TIMEFRAME_TARGET_QUOTA"
        if state_counts.get(state, 0) >= state_cap:
            return False, "REJECTED_STATE_TARGET_QUOTA"
        return True, "SELECTABLE"

    progress = True
    while len(selected) < target and progress:
        progress = False
        for bucket in bucket_keys:
            if len(selected) >= target:
                break
            rows = buckets[bucket]
            while rows:
                row = rows.pop(0)
                sample_id = _row_identity(row, len(decisions))
                if sample_id in selected_ids:
                    continue
                allowed, reason = quota_ok(row)
                symbol, timeframe, state = _key(row, "symbol"), _key(row, "timeframe"), _key(row, "market_state")
                if not allowed:
                    decisions.append(DiversificationPolicyDecisionRecord(
                        sample_id=sample_id,
                        symbol=symbol,
                        timeframe=timeframe,
                        market_state=state,
                        large_sample_score=round(_score(row), 10),
                        decision="REJECTED",
                        reason=reason,
                        symbol_count_after_decision=_counts(selected, "symbol").get(symbol, 0),
                        timeframe_count_after_decision=_counts(selected, "timeframe").get(timeframe, 0),
                        state_count_after_decision=_counts(selected, "market_state").get(state, 0),
                    ))
                    continue
                selected.append(_make_record(row, len(selected) + 1, sample_id, "SELECTED_BY_TARGET_QUOTA_ROTATION"))
                selected_ids.add(sample_id)
                progress = True
                break

    # Phase 2: post-selection trim by actual final share, not target share.
    trim_min = int(config["minimum_diversified_candidate_count"])
    selected, symbol_removed = _trim_dominant_dimension(selected, "symbol", config["symbol_cap_percent"], trim_min)
    selected, timeframe_removed = _trim_dominant_dimension(selected, "timeframe", config["timeframe_cap_percent"], trim_min)
    selected, state_removed = _trim_dominant_dimension(selected, "market_state", config["state_cap_percent"], trim_min)

    for idx in range(symbol_removed):
        decisions.append(DiversificationPolicyDecisionRecord("TRIM_SYMBOL_" + str(idx + 1), "", "", "", 0.0, "REMOVED", "POST_SELECTION_DOMINANT_SYMBOL_TRIM", 0, 0, 0))
    for idx in range(timeframe_removed):
        decisions.append(DiversificationPolicyDecisionRecord("TRIM_TIMEFRAME_" + str(idx + 1), "", "", "", 0.0, "REMOVED", "POST_SELECTION_DOMINANT_TIMEFRAME_TRIM", 0, 0, 0))
    for idx in range(state_removed):
        decisions.append(DiversificationPolicyDecisionRecord("TRIM_STATE_" + str(idx + 1), "", "", "", 0.0, "REMOVED", "POST_SELECTION_DOMINANT_STATE_TRIM", 0, 0, 0))

    return _rank_records(selected), decisions


def build_distribution(candidates: List[DiversifiedCandidateRecord]) -> List[DiversificationDistributionRecord]:
    total = max(len(candidates), 1)
    rows: List[DiversificationDistributionRecord] = []
    for dimension in ["market_state", "symbol", "timeframe", "rotation_bucket"]:
        grouped: Dict[str, List[DiversifiedCandidateRecord]] = {}
        for candidate in candidates:
            grouped.setdefault(getattr(candidate, dimension), []).append(candidate)
        for value, group_rows in sorted(grouped.items(), key=lambda item: (-len(item[1]), item[0])):
            scores = [item.large_sample_score for item in group_rows]
            rows.append(DiversificationDistributionRecord(
                dimension_name=dimension,
                dimension_value=value,
                candidate_count=len(group_rows),
                candidate_share_percent=round(len(group_rows) / total * 100.0, 10),
                avg_score=round(mean(scores), 10) if scores else 0.0,
                min_score=round(min(scores), 10) if scores else 0.0,
                max_score=round(max(scores), 10) if scores else 0.0,
            ))
    return rows


def _top(distribution: List[DiversificationDistributionRecord], dimension: str) -> Tuple[str, float, int]:
    rows = [row for row in distribution if row.dimension_name == dimension]
    if not rows:
        return "NONE", 0.0, 0
    top = rows[0]
    return top.dimension_value, top.candidate_share_percent, len(rows)


def build_gates(
    source_candidates: List[Dict[str, Any]],
    diversified: List[DiversifiedCandidateRecord],
    distribution: List[DiversificationDistributionRecord],
    config: Dict[str, float],
) -> List[DiversificationGateRecord]:
    source_scores = [_score(row) for row in source_candidates]
    diversified_scores = [row.large_sample_score for row in diversified]
    source_avg = mean(source_scores) if source_scores else 0.0
    diversified_avg = mean(diversified_scores) if diversified_scores else 0.0
    score_retention = diversified_avg / max(source_avg, 1e-9) * 100.0 if source_avg else 0.0

    _, top_state_share, state_count = _top(distribution, "market_state")
    _, top_symbol_share, symbol_count = _top(distribution, "symbol")
    _, top_timeframe_share, timeframe_count = _top(distribution, "timeframe")

    return [
        DiversificationGateRecord("SOURCE_CANDIDATE_COUNT", len(source_candidates) >= config["minimum_source_candidate_count"], float(len(source_candidates)), float(config["minimum_source_candidate_count"]), "CRITICAL", "Source candidate pool must be large enough."),
        DiversificationGateRecord("DIVERSIFIED_CANDIDATE_COUNT_MIN", len(diversified) >= config["minimum_diversified_candidate_count"], float(len(diversified)), float(config["minimum_diversified_candidate_count"]), "CRITICAL", "Diversified candidate set must remain large enough."),
        DiversificationGateRecord("DIVERSIFIED_CANDIDATE_COUNT_MAX", len(diversified) <= config["maximum_diversified_candidate_count"], float(len(diversified)), float(config["maximum_diversified_candidate_count"]), "HIGH", "Diversified set must not flood downstream review."),
        DiversificationGateRecord("STATE_COUNT", state_count >= config["minimum_state_count"], float(state_count), float(config["minimum_state_count"]), "HIGH", "State diversification must be preserved."),
        DiversificationGateRecord("SYMBOL_COUNT", symbol_count >= config["minimum_symbol_count"], float(symbol_count), float(config["minimum_symbol_count"]), "HIGH", "Symbol diversity must be present."),
        DiversificationGateRecord("TIMEFRAME_COUNT", timeframe_count >= config["minimum_timeframe_count"], float(timeframe_count), float(config["minimum_timeframe_count"]), "HIGH", "Timeframe diversity must be present."),
        DiversificationGateRecord("TOP_STATE_CAP", top_state_share <= config["maximum_top_state_share_percent"], round(top_state_share, 10), float(config["maximum_top_state_share_percent"]), "HIGH", "Top state share must remain under cap."),
        DiversificationGateRecord("TOP_SYMBOL_CAP", top_symbol_share <= config["maximum_top_symbol_share_percent"], round(top_symbol_share, 10), float(config["maximum_top_symbol_share_percent"]), "HIGH", "Top symbol share must be repaired under cap."),
        DiversificationGateRecord("TOP_TIMEFRAME_CAP", top_timeframe_share <= config["maximum_top_timeframe_share_percent"], round(top_timeframe_share, 10), float(config["maximum_top_timeframe_share_percent"]), "HIGH", "Top timeframe share must be repaired under cap."),
        DiversificationGateRecord("SCORE_RETENTION", score_retention >= config["minimum_score_retention_percent"], round(score_retention, 10), float(config["minimum_score_retention_percent"]), "HIGH", "Diversification must not destroy score quality."),
    ]


def run_symbol_timeframe_diversification_repair(
    large_sample_dir: Path | str = DEFAULT_LARGE_SAMPLE_DIR,
    sensitivity_dir: Path | str = DEFAULT_SENSITIVITY_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
    config: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    large_sample_dir = Path(large_sample_dir)
    sensitivity_dir = Path(sensitivity_dir)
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

    source_sensitivity = _read_json(sensitivity_dir / "large_sample_diversification_sensitivity_report.json")
    source_candidates = load_source_candidates(large_sample_dir)
    diversified, decisions = apply_symbol_timeframe_rotation_policy(source_candidates, cfg)
    distribution = build_distribution(diversified)
    gates = build_gates(source_candidates, diversified, distribution, cfg)

    _write_csv(output_dir / "diversified_candidate_set.csv", [asdict(row) for row in diversified])
    _write_csv(output_dir / "diversification_policy_decisions.csv", [asdict(row) for row in decisions])
    _write_csv(output_dir / "diversified_candidate_distribution.csv", [asdict(row) for row in distribution])
    _write_csv(output_dir / "diversification_repair_gates.csv", [asdict(row) for row in gates])

    source_scores = [_score(row) for row in source_candidates]
    diversified_scores = [row.large_sample_score for row in diversified]
    source_avg = mean(source_scores) if source_scores else 0.0
    diversified_avg = mean(diversified_scores) if diversified_scores else 0.0
    score_retention = diversified_avg / max(source_avg, 1e-9) * 100.0 if source_avg else 0.0

    top_state, top_state_share, state_count = _top(distribution, "market_state")
    top_symbol, top_symbol_share, symbol_count = _top(distribution, "symbol")
    top_timeframe, top_timeframe_share, timeframe_count = _top(distribution, "timeframe")
    critical_fail_count = sum(1 for gate in gates if not gate.passed and gate.severity == "CRITICAL")
    high_fail_count = sum(1 for gate in gates if not gate.passed and gate.severity == "HIGH")

    blockers: List[str] = []
    if source_sensitivity and not source_sensitivity.get("next_symbol_timeframe_diversification_repair_required", False):
        blockers.append("SOURCE_SENSITIVITY_NOT_READY_FOR_REPAIR")
    if len(source_candidates) < cfg["minimum_source_candidate_count"]:
        blockers.append("INSUFFICIENT_SOURCE_CANDIDATES")
    if len(diversified) < cfg["minimum_diversified_candidate_count"]:
        blockers.append("INSUFFICIENT_DIVERSIFIED_CANDIDATES")
    if critical_fail_count > 0:
        blockers.append("CRITICAL_DIVERSIFICATION_REPAIR_GATE_FAILURES_PRESENT")
    if high_fail_count > 0:
        blockers.append("HIGH_DIVERSIFICATION_REPAIR_GATE_FAILURES_PRESENT")

    ready = not blockers

    report = {
        "symbol_timeframe_diversification_repair_status": STATUS_COMPLETED,
        "symbol_timeframe_diversification_repair_decision": DECISION_READY if ready else DECISION_HELD,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "source_sensitivity_report_loaded": bool(source_sensitivity),
        "source_sensitivity_decision": source_sensitivity.get("large_sample_diversification_sensitivity_decision"),
        "source_next_symbol_timeframe_diversification_repair_required": bool(source_sensitivity.get("next_symbol_timeframe_diversification_repair_required", False)),
        "source_candidate_count": len(source_candidates),
        "diversified_candidate_count": len(diversified),
        "target_diversified_candidate_count": int(cfg["target_diversified_candidate_count"]),
        "source_candidate_score_avg": round(source_avg, 10),
        "diversified_candidate_score_avg": round(diversified_avg, 10),
        "diversified_candidate_score_median": round(median(diversified_scores), 10) if diversified_scores else 0.0,
        "diversified_candidate_score_std": round(pstdev(diversified_scores), 10) if len(diversified_scores) > 1 else 0.0,
        "score_retention_percent": round(score_retention, 10),
        "candidate_state_count": state_count,
        "candidate_symbol_count": symbol_count,
        "candidate_timeframe_count": timeframe_count,
        "dominant_state": top_state,
        "top_state_share_percent": round(top_state_share, 10),
        "dominant_symbol": top_symbol,
        "top_symbol_share_percent": round(top_symbol_share, 10),
        "dominant_timeframe": top_timeframe,
        "top_timeframe_share_percent": round(top_timeframe_share, 10),
        "symbol_cap_percent": cfg["symbol_cap_percent"],
        "timeframe_cap_percent": cfg["timeframe_cap_percent"],
        "state_cap_percent": cfg["state_cap_percent"],
        "cap_enforcement_mode": "TARGET_QUOTA_ROTATION_PLUS_POST_SELECTION_CONCENTRATION_TRIM",
        "state_diversification_preserved": state_count >= cfg["minimum_state_count"] and top_state_share <= cfg["maximum_top_state_share_percent"],
        "symbol_diversification_repaired": symbol_count >= cfg["minimum_symbol_count"] and top_symbol_share <= cfg["maximum_top_symbol_share_percent"],
        "timeframe_diversification_repaired": timeframe_count >= cfg["minimum_timeframe_count"] and top_timeframe_share <= cfg["maximum_top_timeframe_share_percent"],
        "threshold_changed": False,
        "score_weights_changed": False,
        "diversification_policy_created": True,
        "diversified_candidate_set_created": bool(diversified),
        "critical_gate_fail_count": critical_fail_count,
        "high_gate_fail_count": high_fail_count,
        "symbol_timeframe_diversification_repair_passed": ready,
        "review_only_not_runtime_activation": True,
        "runtime_publish_allowed": False,
        "config_write_allowed": False,
        "no_execution_preserved": True,
        "risk_final_authority": True,
        **NO_EXECUTION_FLAGS,
        "next_candidate_quality_review_required": ready,
        "next_paperbroker_shadow_review_allowed": False,
        "next_live_readiness_allowed": False,
        "blocker_summary": sorted(set(blockers)),
    }

    _write_json(output_dir / "symbol_timeframe_diversification_repair_report.json", report)

    if progress:
        for key in [
            "symbol_timeframe_diversification_repair_status",
            "symbol_timeframe_diversification_repair_decision",
            "version",
            "source_sensitivity_decision",
            "source_candidate_count",
            "diversified_candidate_count",
            "source_candidate_score_avg",
            "diversified_candidate_score_avg",
            "score_retention_percent",
            "candidate_state_count",
            "candidate_symbol_count",
            "candidate_timeframe_count",
            "dominant_state",
            "top_state_share_percent",
            "dominant_symbol",
            "top_symbol_share_percent",
            "dominant_timeframe",
            "top_timeframe_share_percent",
            "cap_enforcement_mode",
            "state_diversification_preserved",
            "symbol_diversification_repaired",
            "timeframe_diversification_repaired",
            "threshold_changed",
            "score_weights_changed",
            "critical_gate_fail_count",
            "high_gate_fail_count",
            "symbol_timeframe_diversification_repair_passed",
            "runtime_publish_allowed",
            "config_write_allowed",
            "no_execution_preserved",
            "risk_final_authority",
            "next_candidate_quality_review_required",
            "next_paperbroker_shadow_review_allowed",
            "blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")

    return report


def run_default_symbol_timeframe_diversification_repair(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_symbol_timeframe_diversification_repair(
        large_sample_dir=DEFAULT_LARGE_SAMPLE_DIR,
        sensitivity_dir=DEFAULT_SENSITIVITY_DIR,
        output_dir=output_dir,
        overwrite=overwrite,
        progress=progress,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--large-sample-dir", default=str(DEFAULT_LARGE_SAMPLE_DIR))
    parser.add_argument("--sensitivity-dir", default=str(DEFAULT_SENSITIVITY_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--target-diversified-candidate-count", type=int, default=int(DEFAULT_CONFIG["target_diversified_candidate_count"]))
    parser.add_argument("--minimum-diversified-candidate-count", type=int, default=int(DEFAULT_CONFIG["minimum_diversified_candidate_count"]))
    parser.add_argument("--symbol-cap-percent", type=float, default=float(DEFAULT_CONFIG["symbol_cap_percent"]))
    parser.add_argument("--timeframe-cap-percent", type=float, default=float(DEFAULT_CONFIG["timeframe_cap_percent"]))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()

    config = {
        "target_diversified_candidate_count": args.target_diversified_candidate_count,
        "minimum_diversified_candidate_count": args.minimum_diversified_candidate_count,
        "symbol_cap_percent": args.symbol_cap_percent,
        "timeframe_cap_percent": args.timeframe_cap_percent,
        "maximum_top_symbol_share_percent": args.symbol_cap_percent,
        "maximum_top_timeframe_share_percent": args.timeframe_cap_percent,
    }

    run_symbol_timeframe_diversification_repair(
        large_sample_dir=Path(args.large_sample_dir),
        sensitivity_dir=Path(args.sensitivity_dir),
        output_dir=Path(args.output_dir),
        overwrite=args.overwrite,
        progress=args.progress,
        config=config,
    )


if __name__ == "__main__":
    main()
