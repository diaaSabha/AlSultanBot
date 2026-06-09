from __future__ import annotations

import argparse
import csv
import json
import math
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean, pstdev
from typing import Any, Dict, List, Optional, Tuple


VERSION = "0.45.6.50-r13.17-diagnostic"
STEP_NAME = "Diversification Feasibility Map / Available Candidate Capacity by Symbol-Timeframe-State"

DEFAULT_LARGE_SAMPLE_DIR = Path("memory/expansion_source_discovery_large_sample_builder")
DEFAULT_REPAIR_DIR = Path("memory/symbol_timeframe_diversification_repair")
DEFAULT_OUTPUT_DIR = Path("memory/diversification_feasibility_map")

STATUS_COMPLETED = "DIVERSIFICATION_FEASIBILITY_MAP_COMPLETED"
DECISION_FEASIBLE = "DIVERSIFICATION_FEASIBILITY_MAP_CAP_FEASIBLE_READY_FOR_POLICY_REPAIR"
DECISION_CAP_TOO_STRICT = "DIVERSIFICATION_FEASIBILITY_MAP_CAP_TOO_STRICT_READY_FOR_CAP_POLICY_REVIEW"
DECISION_SOURCE_LIMITED = "DIVERSIFICATION_FEASIBILITY_MAP_SOURCE_CAPACITY_LIMITED_REQUIRES_CANDIDATE_SOURCE_EXPANSION"
DECISION_HELD = "DIVERSIFICATION_FEASIBILITY_MAP_HELD_FOR_SOURCE_REPAIR"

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

CAPS_TO_TEST = [45.0, 50.0, 55.0, 60.0]

DEFAULT_CONFIG = {
    "minimum_source_candidate_count": 300,
    "minimum_feasible_candidate_count": 200,
    "target_candidate_count": 300,
    "minimum_symbol_count": 3,
    "minimum_timeframe_count": 2,
    "minimum_state_count": 2,
    "minimum_score_retention_percent": 95.0,
}


@dataclass(frozen=True)
class CapacityDimensionRecord:
    dimension_name: str
    dimension_value: str
    candidate_count: int
    candidate_share_percent: float
    avg_score: float
    min_score: float
    max_score: float


@dataclass(frozen=True)
class CapacityCombinationRecord:
    symbol: str
    timeframe: str
    market_state: str
    candidate_count: int
    candidate_share_percent: float
    avg_score: float
    max_score: float


@dataclass(frozen=True)
class FeasibilityScenarioRecord:
    cap_percent: float
    feasible: bool
    feasible_candidate_count: int
    target_candidate_count: int
    minimum_feasible_candidate_count: int
    top_symbol: str
    top_symbol_share_percent: float
    top_timeframe: str
    top_timeframe_share_percent: float
    top_state: str
    top_state_share_percent: float
    symbol_count: int
    timeframe_count: int
    state_count: int
    avg_score: float
    score_retention_percent: float
    failure_reason: str


@dataclass(frozen=True)
class FeasibilityFindingRecord:
    finding_name: str
    status: str
    severity: str
    observed_value: str
    interpretation: str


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


def _is_candidate(row: Dict[str, Any]) -> bool:
    return (
        _safe_bool(row.get("sample_candidate"), False)
        or _safe_bool(row.get("threshold_passed"), False)
        or _safe_bool(row.get("final_candidate"), False)
    )


def load_source_candidates(large_sample_dir: Path) -> List[Dict[str, Any]]:
    rows = _read_csv(large_sample_dir / "large_sample_candidates.csv")
    if not rows:
        rows = [row for row in _read_csv(large_sample_dir / "large_sample_records.csv") if _is_candidate(row)]
    rows.sort(key=lambda row: (-_score(row), _safe_str(row.get("symbol")), _safe_str(row.get("timeframe")), _safe_str(row.get("market_state"))))
    return rows


def _dim(row: Dict[str, Any], name: str) -> str:
    return _safe_str(row.get(name), f"UNKNOWN_{name.upper()}")


def _top(records: List[Dict[str, Any]], dim: str) -> Tuple[str, int, float]:
    if not records:
        return "NONE", 0, 0.0
    counts: Dict[str, int] = {}
    for row in records:
        value = _dim(row, dim)
        counts[value] = counts.get(value, 0) + 1
    value, count = max(counts.items(), key=lambda item: (item[1], item[0]))
    return value, count, count / len(records) * 100.0


def build_capacity_dimension(records: List[Dict[str, Any]]) -> List[CapacityDimensionRecord]:
    total = max(len(records), 1)
    out: List[CapacityDimensionRecord] = []
    for dim in ["market_state", "symbol", "timeframe"]:
        groups: Dict[str, List[Dict[str, Any]]] = {}
        for row in records:
            groups.setdefault(_dim(row, dim), []).append(row)
        for value, rows in sorted(groups.items(), key=lambda item: (-len(item[1]), item[0])):
            scores = [_score(row) for row in rows]
            out.append(CapacityDimensionRecord(
                dimension_name=dim,
                dimension_value=value,
                candidate_count=len(rows),
                candidate_share_percent=round(len(rows) / total * 100.0, 10),
                avg_score=round(mean(scores), 10) if scores else 0.0,
                min_score=round(min(scores), 10) if scores else 0.0,
                max_score=round(max(scores), 10) if scores else 0.0,
            ))
    return out


def build_capacity_combinations(records: List[Dict[str, Any]]) -> List[CapacityCombinationRecord]:
    total = max(len(records), 1)
    groups: Dict[Tuple[str, str, str], List[Dict[str, Any]]] = {}
    for row in records:
        key = (_dim(row, "symbol"), _dim(row, "timeframe"), _dim(row, "market_state"))
        groups.setdefault(key, []).append(row)
    out: List[CapacityCombinationRecord] = []
    for (symbol, timeframe, state), rows in sorted(groups.items(), key=lambda item: (-len(item[1]), item[0])):
        scores = [_score(row) for row in rows]
        out.append(CapacityCombinationRecord(
            symbol=symbol,
            timeframe=timeframe,
            market_state=state,
            candidate_count=len(rows),
            candidate_share_percent=round(len(rows) / total * 100.0, 10),
            avg_score=round(mean(scores), 10) if scores else 0.0,
            max_score=round(max(scores), 10) if scores else 0.0,
        ))
    return out


def _counts(records: List[Dict[str, Any]], dim: str) -> Dict[str, int]:
    out: Dict[str, int] = {}
    for row in records:
        value = _dim(row, dim)
        out[value] = out.get(value, 0) + 1
    return out


def _identity(row: Dict[str, Any], idx: int) -> str:
    sid = _safe_str(row.get("sample_id"), "")
    if sid:
        return sid
    return f"{_safe_str(row.get('source_file'), 'SOURCE')}::{_safe_str(row.get('source_row_number'), str(idx))}"


def greedy_feasible_selection(
    records: List[Dict[str, Any]],
    cap_percent: float,
    target_count: int,
) -> List[Dict[str, Any]]:
    selected: List[Dict[str, Any]] = []
    selected_ids: set[str] = set()

    # Use minority bucket first for feasibility, then score inside bucket.
    buckets: Dict[Tuple[str, str, str], List[Dict[str, Any]]] = {}
    for row in records:
        buckets.setdefault((_dim(row, "symbol"), _dim(row, "timeframe"), _dim(row, "market_state")), []).append(row)
    for rows in buckets.values():
        rows.sort(key=lambda row: -_score(row))

    bucket_keys = sorted(buckets.keys(), key=lambda key: (len(buckets[key]), key[0], key[1], key[2]))

    def can_add(row: Dict[str, Any]) -> bool:
        # Allow bootstrap until enough dimensions exist; final feasibility is checked after.
        if len(selected) < 3:
            return True
        next_total = len(selected) + 1
        for dim in ["symbol", "timeframe", "market_state"]:
            counts = _counts(selected, dim)
            value = _dim(row, dim)
            projected = counts.get(value, 0) + 1
            if projected / next_total * 100.0 > cap_percent + 1e-12:
                if dim != "market_state":
                    return False
        return True

    progress = True
    while len(selected) < target_count and progress:
        progress = False
        for key in bucket_keys:
            if len(selected) >= target_count:
                break
            rows = buckets[key]
            while rows:
                row = rows.pop(0)
                rid = _identity(row, len(selected))
                if rid in selected_ids:
                    continue
                if not can_add(row):
                    continue
                selected.append(row)
                selected_ids.add(rid)
                progress = True
                break

    # Post-trim to make actual shares compliant.
    selected = trim_to_cap(selected, "symbol", cap_percent)
    selected = trim_to_cap(selected, "timeframe", cap_percent)
    return selected


def trim_to_cap(records: List[Dict[str, Any]], dim: str, cap_percent: float) -> List[Dict[str, Any]]:
    out = list(records)
    while out:
        value, count, share = _top(out, dim)
        if share <= cap_percent + 1e-12:
            break
        group = [row for row in out if _dim(row, dim) == value]
        weakest = min(group, key=lambda row: (_score(row), _dim(row, "symbol"), _dim(row, "timeframe"), _dim(row, "market_state")))
        wid = id(weakest)
        removed = False
        new_out = []
        for row in out:
            if not removed and id(row) == wid:
                removed = True
                continue
            new_out.append(row)
        out = new_out
    return out


def scenario_for_cap(
    records: List[Dict[str, Any]],
    cap_percent: float,
    config: Dict[str, float],
    source_avg_score: float,
) -> FeasibilityScenarioRecord:
    target = min(int(config["target_candidate_count"]), len(records))
    selected = greedy_feasible_selection(records, cap_percent, target)
    scores = [_score(row) for row in selected]
    avg_score = mean(scores) if scores else 0.0
    score_retention = avg_score / max(source_avg_score, 1e-9) * 100.0 if source_avg_score else 0.0

    top_symbol, _, top_symbol_share = _top(selected, "symbol")
    top_timeframe, _, top_timeframe_share = _top(selected, "timeframe")
    top_state, _, top_state_share = _top(selected, "market_state")

    symbol_count = len(_counts(selected, "symbol"))
    timeframe_count = len(_counts(selected, "timeframe"))
    state_count = len(_counts(selected, "market_state"))

    reasons: List[str] = []
    if len(selected) < config["minimum_feasible_candidate_count"]:
        reasons.append("INSUFFICIENT_FEASIBLE_CANDIDATE_COUNT")
    if symbol_count < config["minimum_symbol_count"]:
        reasons.append("INSUFFICIENT_SYMBOL_COUNT")
    if timeframe_count < config["minimum_timeframe_count"]:
        reasons.append("INSUFFICIENT_TIMEFRAME_COUNT")
    if state_count < config["minimum_state_count"]:
        reasons.append("INSUFFICIENT_STATE_COUNT")
    if top_symbol_share > cap_percent:
        reasons.append("TOP_SYMBOL_CAP_NOT_FEASIBLE")
    if top_timeframe_share > cap_percent:
        reasons.append("TOP_TIMEFRAME_CAP_NOT_FEASIBLE")
    if score_retention < config["minimum_score_retention_percent"]:
        reasons.append("SCORE_RETENTION_TOO_LOW")

    return FeasibilityScenarioRecord(
        cap_percent=cap_percent,
        feasible=not reasons,
        feasible_candidate_count=len(selected),
        target_candidate_count=target,
        minimum_feasible_candidate_count=int(config["minimum_feasible_candidate_count"]),
        top_symbol=top_symbol,
        top_symbol_share_percent=round(top_symbol_share, 10),
        top_timeframe=top_timeframe,
        top_timeframe_share_percent=round(top_timeframe_share, 10),
        top_state=top_state,
        top_state_share_percent=round(top_state_share, 10),
        symbol_count=symbol_count,
        timeframe_count=timeframe_count,
        state_count=state_count,
        avg_score=round(avg_score, 10),
        score_retention_percent=round(score_retention, 10),
        failure_reason=";".join(reasons) if reasons else "",
    )


def build_findings(records: List[Dict[str, Any]], scenarios: List[FeasibilityScenarioRecord]) -> List[FeasibilityFindingRecord]:
    findings: List[FeasibilityFindingRecord] = []
    top_symbol, top_symbol_count, top_symbol_share = _top(records, "symbol")
    top_tf, top_tf_count, top_tf_share = _top(records, "timeframe")

    findings.append(FeasibilityFindingRecord(
        "SOURCE_SYMBOL_CONCENTRATION",
        "WARN" if top_symbol_share > 50 else "PASS",
        "HIGH",
        f"{top_symbol}={top_symbol_count}/{len(records)} ({top_symbol_share:.4f}%)",
        "High source concentration means candidate generation itself is biased toward one symbol.",
    ))
    findings.append(FeasibilityFindingRecord(
        "SOURCE_TIMEFRAME_CONCENTRATION",
        "WARN" if top_tf_share > 50 else "PASS",
        "HIGH",
        f"{top_tf}={top_tf_count}/{len(records)} ({top_tf_share:.4f}%)",
        "High source concentration means candidate generation itself is biased toward one timeframe.",
    ))

    feasible_caps = [s.cap_percent for s in scenarios if s.feasible]
    findings.append(FeasibilityFindingRecord(
        "CAP_FEASIBILITY",
        "PASS" if feasible_caps else "FAIL",
        "CRITICAL",
        f"feasible_caps={feasible_caps}",
        "If no caps are feasible, repair needs candidate source expansion or relaxed caps.",
    ))
    return findings


def run_diversification_feasibility_map(
    large_sample_dir: Path | str = DEFAULT_LARGE_SAMPLE_DIR,
    repair_dir: Path | str = DEFAULT_REPAIR_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
    config: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    large_sample_dir = Path(large_sample_dir)
    repair_dir = Path(repair_dir)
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

    source_repair = _read_json(repair_dir / "symbol_timeframe_diversification_repair_report.json")
    records = load_source_candidates(large_sample_dir)
    source_scores = [_score(row) for row in records]
    source_avg = mean(source_scores) if source_scores else 0.0

    capacity_dimension = build_capacity_dimension(records)
    capacity_combinations = build_capacity_combinations(records)
    scenarios = [scenario_for_cap(records, cap, cfg, source_avg) for cap in CAPS_TO_TEST]
    findings = build_findings(records, scenarios)

    _write_csv(output_dir / "diversification_capacity_by_dimension.csv", [asdict(row) for row in capacity_dimension])
    _write_csv(output_dir / "diversification_capacity_by_symbol_timeframe_state.csv", [asdict(row) for row in capacity_combinations])
    _write_csv(output_dir / "diversification_cap_feasibility_scenarios.csv", [asdict(row) for row in scenarios])
    _write_csv(output_dir / "diversification_feasibility_findings.csv", [asdict(row) for row in findings])

    top_symbol, top_symbol_count, top_symbol_share = _top(records, "symbol")
    top_timeframe, top_timeframe_count, top_timeframe_share = _top(records, "timeframe")
    top_state, top_state_count, top_state_share = _top(records, "market_state")
    feasible = [s for s in scenarios if s.feasible]
    feasible_45 = next((s for s in scenarios if s.cap_percent == 45.0), None)

    blockers: List[str] = []
    if len(records) < cfg["minimum_source_candidate_count"]:
        blockers.append("INSUFFICIENT_SOURCE_CANDIDATES")
    if not records:
        blockers.append("NO_SOURCE_CANDIDATES")

    if blockers:
        decision = DECISION_HELD
    elif feasible_45 and feasible_45.feasible:
        decision = DECISION_FEASIBLE
    elif feasible:
        decision = DECISION_CAP_TOO_STRICT
    else:
        decision = DECISION_SOURCE_LIMITED

    report = {
        "diversification_feasibility_map_status": STATUS_COMPLETED,
        "diversification_feasibility_map_decision": decision,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "source_repair_report_loaded": bool(source_repair),
        "source_repair_decision": source_repair.get("symbol_timeframe_diversification_repair_decision"),
        "source_candidate_count": len(records),
        "source_candidate_score_avg": round(source_avg, 10),
        "source_candidate_score_std": round(pstdev(source_scores), 10) if len(source_scores) > 1 else 0.0,
        "source_symbol_count": len(_counts(records, "symbol")),
        "source_timeframe_count": len(_counts(records, "timeframe")),
        "source_state_count": len(_counts(records, "market_state")),
        "source_top_symbol": top_symbol,
        "source_top_symbol_count": top_symbol_count,
        "source_top_symbol_share_percent": round(top_symbol_share, 10),
        "source_top_timeframe": top_timeframe,
        "source_top_timeframe_count": top_timeframe_count,
        "source_top_timeframe_share_percent": round(top_timeframe_share, 10),
        "source_top_state": top_state,
        "source_top_state_count": top_state_count,
        "source_top_state_share_percent": round(top_state_share, 10),
        "cap_45_feasible": bool(feasible_45.feasible) if feasible_45 else False,
        "cap_45_feasible_candidate_count": feasible_45.feasible_candidate_count if feasible_45 else 0,
        "cap_45_failure_reason": feasible_45.failure_reason if feasible_45 else "SCENARIO_MISSING",
        "feasible_cap_count": len(feasible),
        "lowest_feasible_cap_percent": min([s.cap_percent for s in feasible], default=0.0),
        "tested_cap_percent_values": CAPS_TO_TEST,
        "feasibility_map_created": True,
        "capacity_by_dimension_created": True,
        "capacity_by_symbol_timeframe_state_created": True,
        "cap_feasibility_scenarios_created": True,
        "threshold_changed": False,
        "score_weights_changed": False,
        "review_only_not_runtime_activation": True,
        "runtime_publish_allowed": False,
        "config_write_allowed": False,
        "no_execution_preserved": True,
        "risk_final_authority": True,
        **NO_EXECUTION_FLAGS,
        "next_policy_repair_allowed": decision == DECISION_FEASIBLE,
        "next_cap_policy_review_required": decision == DECISION_CAP_TOO_STRICT,
        "next_candidate_source_expansion_required": decision == DECISION_SOURCE_LIMITED,
        "next_paperbroker_shadow_review_allowed": False,
        "blocker_summary": sorted(set(blockers)),
    }

    _write_json(output_dir / "diversification_feasibility_map_report.json", report)

    if progress:
        for key in [
            "diversification_feasibility_map_status",
            "diversification_feasibility_map_decision",
            "version",
            "source_candidate_count",
            "source_candidate_score_avg",
            "source_symbol_count",
            "source_timeframe_count",
            "source_state_count",
            "source_top_symbol",
            "source_top_symbol_share_percent",
            "source_top_timeframe",
            "source_top_timeframe_share_percent",
            "source_top_state",
            "source_top_state_share_percent",
            "cap_45_feasible",
            "cap_45_feasible_candidate_count",
            "cap_45_failure_reason",
            "feasible_cap_count",
            "lowest_feasible_cap_percent",
            "threshold_changed",
            "score_weights_changed",
            "runtime_publish_allowed",
            "config_write_allowed",
            "no_execution_preserved",
            "risk_final_authority",
            "next_policy_repair_allowed",
            "next_cap_policy_review_required",
            "next_candidate_source_expansion_required",
            "next_paperbroker_shadow_review_allowed",
            "blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")

    return report


def run_default_diversification_feasibility_map(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_diversification_feasibility_map(output_dir=output_dir, overwrite=overwrite, progress=progress)


def main() -> None:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--large-sample-dir", default=str(DEFAULT_LARGE_SAMPLE_DIR))
    parser.add_argument("--repair-dir", default=str(DEFAULT_REPAIR_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--minimum-feasible-candidate-count", type=int, default=int(DEFAULT_CONFIG["minimum_feasible_candidate_count"]))
    parser.add_argument("--target-candidate-count", type=int, default=int(DEFAULT_CONFIG["target_candidate_count"]))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()

    config = {
        "minimum_feasible_candidate_count": args.minimum_feasible_candidate_count,
        "target_candidate_count": args.target_candidate_count,
    }

    run_diversification_feasibility_map(
        large_sample_dir=Path(args.large_sample_dir),
        repair_dir=Path(args.repair_dir),
        output_dir=Path(args.output_dir),
        overwrite=args.overwrite,
        progress=args.progress,
        config=config,
    )


if __name__ == "__main__":
    main()
