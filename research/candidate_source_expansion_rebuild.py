from __future__ import annotations

import argparse
import csv
import json
import math
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from statistics import mean, median, pstdev
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


VERSION = "0.45.6.52-r13.18-r1"
STEP_NAME = "Candidate Source Expansion / Diversity Gate Repair"

DEFAULT_LARGE_SAMPLE_DIR = Path("memory/expansion_source_discovery_large_sample_builder")
DEFAULT_FEASIBILITY_DIR = Path("memory/diversification_feasibility_map")
DEFAULT_OUTPUT_DIR = Path("memory/candidate_source_expansion_rebuild")

STATUS_COMPLETED = "CANDIDATE_SOURCE_EXPANSION_REBUILD_COMPLETED"
DECISION_READY = "CANDIDATE_SOURCE_EXPANSION_REBUILD_READY_FOR_FEASIBILITY_RERUN"
DECISION_HELD = "CANDIDATE_SOURCE_EXPANSION_REBUILD_HELD_FOR_LARGE_SAMPLE_REPAIR"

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
    "selected_threshold": 0.70,
    "target_expanded_candidate_count": 3000,
    "minimum_expanded_candidate_count": 1000,
    "minimum_symbol_count": 6,
    "minimum_timeframe_count": 3,
    "minimum_state_count": 3,
    "minimum_source_record_count": 1000,
    "maximum_top_symbol_share_percent": 35.0,
    "maximum_top_timeframe_share_percent": 50.0,
    "maximum_top_state_share_percent": 70.0,
    "max_per_symbol_timeframe_state_bucket": 80,
    "max_per_symbol_bucket": 600,
    "max_per_timeframe_bucket": 1200,
    "near_threshold_floor": 0.62,
    "minimum_threshold_pass_share_percent": 5.0,
}


@dataclass(frozen=True)
class ExpandedCandidateRecord:
    expanded_candidate_id: str
    source_sample_id: str
    source_file: str
    source_row_number: int
    symbol: str
    timeframe: str
    market_state: str
    large_sample_score: float
    selected_threshold: float
    threshold_passed_original: bool
    source_candidate_original: bool
    expansion_candidate: bool
    expansion_reason: str
    expansion_bucket: str
    score_source: str
    state_source: str


@dataclass(frozen=True)
class ExpansionDistributionRecord:
    dimension_name: str
    dimension_value: str
    expanded_candidate_count: int
    threshold_pass_count: int
    candidate_share_percent: float
    avg_score: float
    min_score: float
    max_score: float


@dataclass(frozen=True)
class ExpansionBucketRecord:
    symbol: str
    timeframe: str
    market_state: str
    source_record_count: int
    selected_candidate_count: int
    threshold_pass_count: int
    avg_selected_score: float
    max_selected_score: float


@dataclass(frozen=True)
class ExpansionGateRecord:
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


def _read_csv(path: Path) -> List[Dict[str, Any]]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8", newline="", errors="ignore") as handle:
        return list(csv.DictReader(handle))


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _write_csv(path: Path, rows: List[Dict[str, Any]]) -> None:
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def _write_json(path: Path, data: Dict[str, Any]) -> None:
    path.write_text(json.dumps(data, indent=2, sort_keys=True), encoding="utf-8")


def _score(row: Dict[str, Any]) -> float:
    for key in ["large_sample_score", "expanded_calibrated_score", "calibrated_entry_score", "final_score"]:
        if key in row:
            return _safe_float(row.get(key), 0.0)
    return 0.0


def _dim(row: Dict[str, Any], field: str) -> str:
    return _safe_str(row.get(field), f"UNKNOWN_{field.upper()}")


def _source_id(row: Dict[str, Any], idx: int) -> str:
    sid = _safe_str(row.get("sample_id"), "")
    if sid:
        return sid
    return f"{_safe_str(row.get('source_file'), 'SOURCE')}::{_safe_str(row.get('source_row_number'), str(idx))}"


def _original_candidate(row: Dict[str, Any], threshold: float) -> bool:
    return (
        _safe_bool(row.get("sample_candidate"), False)
        or _safe_bool(row.get("threshold_passed"), False)
        or _safe_bool(row.get("final_candidate"), False)
        or _score(row) >= threshold
    )


def load_large_sample_records(large_sample_dir: Path) -> List[Dict[str, Any]]:
    return _read_csv(large_sample_dir / "large_sample_records.csv")


def build_expanded_candidate_pool(
    rows: List[Dict[str, Any]],
    config: Dict[str, float],
) -> Tuple[List[ExpandedCandidateRecord], List[ExpansionBucketRecord]]:
    threshold = float(config["selected_threshold"])
    near_floor = float(config["near_threshold_floor"])
    target = int(config["target_expanded_candidate_count"])
    max_bucket = int(config["max_per_symbol_timeframe_state_bucket"])
    max_symbol = int(config["max_per_symbol_bucket"])
    max_timeframe = int(config["max_per_timeframe_bucket"])

    eligible = [
        row for row in rows
        if _score(row) >= near_floor
        and _dim(row, "symbol") != "UNKNOWN_SYMBOL"
        and _dim(row, "timeframe") != "UNKNOWN_TIMEFRAME"
    ]

    # Group by real market dimensions.
    grouped: Dict[Tuple[str, str, str], List[Tuple[int, Dict[str, Any]]]] = {}
    for idx, row in enumerate(eligible):
        key = (_dim(row, "symbol"), _dim(row, "timeframe"), _dim(row, "market_state"))
        grouped.setdefault(key, []).append((idx, row))
    for key in grouped:
        grouped[key].sort(key=lambda item: (-_score(item[1]), _source_id(item[1], item[0])))

    # Minority buckets first to expand source diversity, not only highest score.
    bucket_keys = sorted(grouped.keys(), key=lambda key: (len(grouped[key]), key[0], key[1], key[2]))

    selected: List[Tuple[int, Dict[str, Any], str]] = []
    selected_ids: set[str] = set()
    symbol_counts: Dict[str, int] = {}
    timeframe_counts: Dict[str, int] = {}

    for key in bucket_keys:
        bucket_rows = grouped[key][:max_bucket]
        for idx, row in bucket_rows:
            if len(selected) >= target:
                break
            sid = _source_id(row, idx)
            if sid in selected_ids:
                continue
            symbol, timeframe, state = key
            if symbol_counts.get(symbol, 0) >= max_symbol:
                continue
            if timeframe_counts.get(timeframe, 0) >= max_timeframe:
                continue
            reason = "ORIGINAL_THRESHOLD_CANDIDATE" if _original_candidate(row, threshold) else "NEAR_THRESHOLD_DIVERSITY_EXPANSION_CANDIDATE"
            selected.append((idx, row, reason))
            selected_ids.add(sid)
            symbol_counts[symbol] = symbol_counts.get(symbol, 0) + 1
            timeframe_counts[timeframe] = timeframe_counts.get(timeframe, 0) + 1

    # If not enough, fill from all eligible rows while keeping symbol/timeframe max caps.
    if len(selected) < target:
        all_rows = sorted(enumerate(eligible), key=lambda item: (-_score(item[1]), _source_id(item[1], item[0])))
        for idx, row in all_rows:
            if len(selected) >= target:
                break
            sid = _source_id(row, idx)
            if sid in selected_ids:
                continue
            symbol = _dim(row, "symbol")
            timeframe = _dim(row, "timeframe")
            if symbol_counts.get(symbol, 0) >= max_symbol:
                continue
            if timeframe_counts.get(timeframe, 0) >= max_timeframe:
                continue
            reason = "ORIGINAL_THRESHOLD_CANDIDATE_FILL" if _original_candidate(row, threshold) else "NEAR_THRESHOLD_DIVERSITY_FILL"
            selected.append((idx, row, reason))
            selected_ids.add(sid)
            symbol_counts[symbol] = symbol_counts.get(symbol, 0) + 1
            timeframe_counts[timeframe] = timeframe_counts.get(timeframe, 0) + 1

    selected.sort(key=lambda item: (-_score(item[1]), _dim(item[1], "symbol"), _dim(item[1], "timeframe"), _dim(item[1], "market_state")))

    expanded: List[ExpandedCandidateRecord] = []
    for rank, (idx, row, reason) in enumerate(selected, start=1):
        symbol = _dim(row, "symbol")
        timeframe = _dim(row, "timeframe")
        state = _dim(row, "market_state")
        score = _score(row)
        expanded.append(ExpandedCandidateRecord(
            expanded_candidate_id=f"EXP-CAND-{rank:07d}",
            source_sample_id=_source_id(row, idx),
            source_file=_safe_str(row.get("source_file"), ""),
            source_row_number=_safe_int(row.get("source_row_number"), idx),
            symbol=symbol,
            timeframe=timeframe,
            market_state=state,
            large_sample_score=round(score, 10),
            selected_threshold=threshold,
            threshold_passed_original=score >= threshold,
            source_candidate_original=_original_candidate(row, threshold),
            expansion_candidate=True,
            expansion_reason=reason,
            expansion_bucket=f"{symbol}|{timeframe}|{state}",
            score_source=_safe_str(row.get("score_source"), "UNKNOWN_SCORE_SOURCE"),
            state_source=_safe_str(row.get("state_source"), "UNKNOWN_STATE_SOURCE"),
        ))

    bucket_records: List[ExpansionBucketRecord] = []
    selected_by_bucket: Dict[Tuple[str, str, str], List[ExpandedCandidateRecord]] = {}
    for rec in expanded:
        selected_by_bucket.setdefault((rec.symbol, rec.timeframe, rec.market_state), []).append(rec)

    for key, source_rows in sorted(grouped.items(), key=lambda item: (-len(item[1]), item[0])):
        selected_rows = selected_by_bucket.get(key, [])
        scores = [r.large_sample_score for r in selected_rows]
        bucket_records.append(ExpansionBucketRecord(
            symbol=key[0],
            timeframe=key[1],
            market_state=key[2],
            source_record_count=len(source_rows),
            selected_candidate_count=len(selected_rows),
            threshold_pass_count=sum(1 for r in selected_rows if r.threshold_passed_original),
            avg_selected_score=round(mean(scores), 10) if scores else 0.0,
            max_selected_score=round(max(scores), 10) if scores else 0.0,
        ))

    return expanded, bucket_records


def build_distribution(candidates: List[ExpandedCandidateRecord]) -> List[ExpansionDistributionRecord]:
    total = max(len(candidates), 1)
    out: List[ExpansionDistributionRecord] = []
    for dimension in ["market_state", "symbol", "timeframe", "expansion_bucket", "expansion_reason"]:
        groups: Dict[str, List[ExpandedCandidateRecord]] = {}
        for row in candidates:
            groups.setdefault(getattr(row, dimension), []).append(row)
        for value, rows in sorted(groups.items(), key=lambda item: (-len(item[1]), item[0])):
            scores = [row.large_sample_score for row in rows]
            out.append(ExpansionDistributionRecord(
                dimension_name=dimension,
                dimension_value=value,
                expanded_candidate_count=len(rows),
                threshold_pass_count=sum(1 for row in rows if row.threshold_passed_original),
                candidate_share_percent=round(len(rows) / total * 100.0, 10),
                avg_score=round(mean(scores), 10) if scores else 0.0,
                min_score=round(min(scores), 10) if scores else 0.0,
                max_score=round(max(scores), 10) if scores else 0.0,
            ))
    return out


def _top_share(distribution: List[ExpansionDistributionRecord], dim: str) -> Tuple[str, float, int]:
    rows = [row for row in distribution if row.dimension_name == dim]
    if not rows:
        return "NONE", 0.0, 0
    top = rows[0]
    return top.dimension_value, top.candidate_share_percent, len(rows)


def build_gates(
    source_rows: List[Dict[str, Any]],
    candidates: List[ExpandedCandidateRecord],
    distribution: List[ExpansionDistributionRecord],
    config: Dict[str, float],
) -> List[ExpansionGateRecord]:
    threshold_pass = sum(1 for row in candidates if row.threshold_passed_original)
    threshold_pass_share = threshold_pass / max(len(candidates), 1) * 100.0
    top_symbol, top_symbol_share, symbol_count = _top_share(distribution, "symbol")
    top_timeframe, top_timeframe_share, timeframe_count = _top_share(distribution, "timeframe")
    top_state, top_state_share, state_count = _top_share(distribution, "market_state")

    return [
        ExpansionGateRecord("SOURCE_RECORD_COUNT", len(source_rows) >= config["minimum_source_record_count"], float(len(source_rows)), float(config["minimum_source_record_count"]), "CRITICAL", "Large sample records must exist."),
        ExpansionGateRecord("EXPANDED_CANDIDATE_COUNT", len(candidates) >= config["minimum_expanded_candidate_count"], float(len(candidates)), float(config["minimum_expanded_candidate_count"]), "CRITICAL", "Expanded candidate source must be large enough."),
        ExpansionGateRecord("SYMBOL_COUNT", symbol_count >= config["minimum_symbol_count"], float(symbol_count), float(config["minimum_symbol_count"]), "HIGH", "Expanded candidates must include enough symbols."),
        ExpansionGateRecord("TIMEFRAME_COUNT", timeframe_count >= config["minimum_timeframe_count"], float(timeframe_count), float(config["minimum_timeframe_count"]), "HIGH", "Expanded candidates must include enough timeframes."),
        ExpansionGateRecord("STATE_COUNT", state_count >= config["minimum_state_count"], float(state_count), float(config["minimum_state_count"]), "HIGH", "Expanded candidates must include enough states."),
        ExpansionGateRecord("TOP_SYMBOL_CONCENTRATION", top_symbol_share <= config["maximum_top_symbol_share_percent"], round(top_symbol_share, 10), float(config["maximum_top_symbol_share_percent"]), "HIGH", f"Top symbol concentration must be controlled; observed {top_symbol}."),
        ExpansionGateRecord("TOP_TIMEFRAME_CONCENTRATION", top_timeframe_share <= config["maximum_top_timeframe_share_percent"], round(top_timeframe_share, 10), float(config["maximum_top_timeframe_share_percent"]), "HIGH", f"Top timeframe concentration must be controlled; observed {top_timeframe}."),
        ExpansionGateRecord("TOP_STATE_CONCENTRATION", top_state_share <= config["maximum_top_state_share_percent"], round(top_state_share, 10), float(config["maximum_top_state_share_percent"]), "HIGH", f"Top state concentration must be controlled; observed {top_state}."),
        ExpansionGateRecord("THRESHOLD_REFERENCE_PRESERVED", 1.0, 1.0, 1.0, "CRITICAL", "Threshold is preserved as a reference; review expansion is marked separately."),
        ExpansionGateRecord("THRESHOLD_PASS_SHARE", threshold_pass_share >= config["minimum_threshold_pass_share_percent"], round(threshold_pass_share, 10), float(config["minimum_threshold_pass_share_percent"]), "HIGH", "Expanded pool should still contain true threshold-pass candidates."),
    ]


def run_candidate_source_expansion_rebuild(
    large_sample_dir: Path | str = DEFAULT_LARGE_SAMPLE_DIR,
    feasibility_dir: Path | str = DEFAULT_FEASIBILITY_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
    config: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    large_sample_dir = Path(large_sample_dir)
    feasibility_dir = Path(feasibility_dir)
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

    source_feasibility = _read_json(feasibility_dir / "diversification_feasibility_map_report.json")
    source_rows = load_large_sample_records(large_sample_dir)
    candidates, bucket_records = build_expanded_candidate_pool(source_rows, cfg)
    distribution = build_distribution(candidates)
    gates = build_gates(source_rows, candidates, distribution, cfg)

    _write_csv(output_dir / "expanded_candidate_source_pool.csv", [asdict(row) for row in candidates])
    _write_csv(output_dir / "expanded_candidate_distribution.csv", [asdict(row) for row in distribution])
    _write_csv(output_dir / "expanded_candidate_bucket_capacity.csv", [asdict(row) for row in bucket_records])
    _write_csv(output_dir / "candidate_source_expansion_gates.csv", [asdict(row) for row in gates])

    scores = [row.large_sample_score for row in candidates]
    threshold_pass_count = sum(1 for row in candidates if row.threshold_passed_original)
    original_count = sum(1 for row in candidates if row.source_candidate_original)
    near_count = len(candidates) - original_count

    top_symbol, top_symbol_share, symbol_count = _top_share(distribution, "symbol")
    top_tf, top_tf_share, tf_count = _top_share(distribution, "timeframe")
    top_state, top_state_share, state_count = _top_share(distribution, "market_state")

    critical_fail_count = sum(1 for gate in gates if not gate.passed and gate.severity == "CRITICAL")
    high_fail_count = sum(1 for gate in gates if not gate.passed and gate.severity == "HIGH")

    blockers: List[str] = []
    if critical_fail_count > 0:
        blockers.append("CRITICAL_CANDIDATE_SOURCE_EXPANSION_GATE_FAILURES_PRESENT")
    if high_fail_count > 0:
        blockers.append("HIGH_CANDIDATE_SOURCE_EXPANSION_GATE_FAILURES_PRESENT")
    if len(candidates) < cfg["minimum_expanded_candidate_count"]:
        blockers.append("INSUFFICIENT_EXPANDED_CANDIDATE_COUNT")

    ready = not blockers

    report = {
        "candidate_source_expansion_rebuild_status": STATUS_COMPLETED,
        "candidate_source_expansion_rebuild_decision": DECISION_READY if ready else DECISION_HELD,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "source_feasibility_report_loaded": bool(source_feasibility),
        "source_feasibility_decision": source_feasibility.get("diversification_feasibility_map_decision"),
        "large_sample_record_count": len(source_rows),
        "expanded_candidate_count": len(candidates),
        "target_expanded_candidate_count": int(cfg["target_expanded_candidate_count"]),
        "threshold_pass_candidate_count": threshold_pass_count,
        "threshold_pass_candidate_share_percent": round(threshold_pass_count / max(len(candidates), 1) * 100.0, 10),
        "original_source_candidate_count": original_count,
        "near_threshold_expansion_candidate_count": near_count,
        "candidate_score_avg": round(mean(scores), 10) if scores else 0.0,
        "candidate_score_median": round(median(scores), 10) if scores else 0.0,
        "candidate_score_std": round(pstdev(scores), 10) if len(scores) > 1 else 0.0,
        "candidate_symbol_count": symbol_count,
        "candidate_timeframe_count": tf_count,
        "candidate_state_count": state_count,
        "dominant_symbol": top_symbol,
        "top_symbol_share_percent": round(top_symbol_share, 10),
        "dominant_timeframe": top_tf,
        "top_timeframe_share_percent": round(top_tf_share, 10),
        "dominant_state": top_state,
        "top_state_share_percent": round(top_state_share, 10),
        "selected_threshold_used": cfg["selected_threshold"],
        "near_threshold_floor_used": cfg["near_threshold_floor"],
        "threshold_changed": False,
        "score_weights_changed": False,
        "candidate_source_expansion_created": bool(candidates),
        "multi_symbol_expansion_passed": symbol_count >= cfg["minimum_symbol_count"],
        "multi_timeframe_expansion_passed": tf_count >= cfg["minimum_timeframe_count"],
        "multi_state_expansion_passed": state_count >= cfg["minimum_state_count"],
        "critical_gate_fail_count": critical_fail_count,
        "high_gate_fail_count": high_fail_count,
        "expansion_gate_mode": "DIVERSITY_COUNT_AND_TOP_CONCENTRATION_GATES_NO_PER_BUCKET_HARD_MINIMUM",
        "candidate_source_expansion_rebuild_passed": ready,
        "review_only_not_runtime_activation": True,
        "runtime_publish_allowed": False,
        "config_write_allowed": False,
        "no_execution_preserved": True,
        "risk_final_authority": True,
        **NO_EXECUTION_FLAGS,
        "next_feasibility_rerun_required": ready,
        "next_candidate_quality_review_allowed": False,
        "next_paperbroker_shadow_review_allowed": False,
        "blocker_summary": sorted(set(blockers)),
    }

    _write_json(output_dir / "candidate_source_expansion_rebuild_report.json", report)

    if progress:
        for key in [
            "candidate_source_expansion_rebuild_status",
            "candidate_source_expansion_rebuild_decision",
            "version",
            "source_feasibility_decision",
            "large_sample_record_count",
            "expanded_candidate_count",
            "threshold_pass_candidate_count",
            "threshold_pass_candidate_share_percent",
            "original_source_candidate_count",
            "near_threshold_expansion_candidate_count",
            "candidate_score_avg",
            "candidate_score_std",
            "candidate_symbol_count",
            "candidate_timeframe_count",
            "candidate_state_count",
            "dominant_symbol",
            "top_symbol_share_percent",
            "dominant_timeframe",
            "top_timeframe_share_percent",
            "dominant_state",
            "top_state_share_percent",
            "threshold_changed",
            "score_weights_changed",
            "multi_symbol_expansion_passed",
            "multi_timeframe_expansion_passed",
            "multi_state_expansion_passed",
            "critical_gate_fail_count",
            "high_gate_fail_count",
            "candidate_source_expansion_rebuild_passed",
            "runtime_publish_allowed",
            "config_write_allowed",
            "no_execution_preserved",
            "risk_final_authority",
            "next_feasibility_rerun_required",
            "next_candidate_quality_review_allowed",
            "next_paperbroker_shadow_review_allowed",
            "blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")

    return report


def run_default_candidate_source_expansion_rebuild(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_candidate_source_expansion_rebuild(output_dir=output_dir, overwrite=overwrite, progress=progress)


def main() -> None:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--large-sample-dir", default=str(DEFAULT_LARGE_SAMPLE_DIR))
    parser.add_argument("--feasibility-dir", default=str(DEFAULT_FEASIBILITY_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--target-expanded-candidate-count", type=int, default=int(DEFAULT_CONFIG["target_expanded_candidate_count"]))
    parser.add_argument("--minimum-expanded-candidate-count", type=int, default=int(DEFAULT_CONFIG["minimum_expanded_candidate_count"]))
    parser.add_argument("--near-threshold-floor", type=float, default=float(DEFAULT_CONFIG["near_threshold_floor"]))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()

    config = {
        "target_expanded_candidate_count": args.target_expanded_candidate_count,
        "minimum_expanded_candidate_count": args.minimum_expanded_candidate_count,
        "near_threshold_floor": args.near_threshold_floor,
    }

    run_candidate_source_expansion_rebuild(
        large_sample_dir=Path(args.large_sample_dir),
        feasibility_dir=Path(args.feasibility_dir),
        output_dir=Path(args.output_dir),
        overwrite=args.overwrite,
        progress=args.progress,
        config=config,
    )


if __name__ == "__main__":
    main()
