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


VERSION = "0.45.6.53-r13.19"
STEP_NAME = "Expanded Candidate Feasibility Rerun / Multi-Symbol Multi-Timeframe Pool"

DEFAULT_EXPANSION_DIR = Path("memory/candidate_source_expansion_rebuild")
DEFAULT_OUTPUT_DIR = Path("memory/expanded_candidate_feasibility_rerun")

STATUS_COMPLETED = "EXPANDED_CANDIDATE_FEASIBILITY_RERUN_COMPLETED"
DECISION_READY_FOR_QUALITY = "EXPANDED_CANDIDATE_FEASIBILITY_RERUN_READY_FOR_CANDIDATE_QUALITY_REVIEW"
DECISION_READY_FOR_POLICY_REPAIR = "EXPANDED_CANDIDATE_FEASIBILITY_RERUN_READY_FOR_DIVERSIFICATION_POLICY_REPAIR"
DECISION_HELD = "EXPANDED_CANDIDATE_FEASIBILITY_RERUN_HELD_FOR_EXPANSION_SOURCE_REPAIR"

CAPS_TO_TEST = [45.0, 50.0, 55.0, 60.0]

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
    "minimum_expanded_candidate_count": 1000,
    "minimum_feasible_candidate_count": 1000,
    "target_candidate_count": 2000,
    "minimum_symbol_count": 6,
    "minimum_timeframe_count": 3,
    "minimum_state_count": 3,
    "minimum_threshold_pass_share_percent": 5.0,
    "minimum_score_retention_percent": 90.0,
    "official_cap_percent": 45.0,
}


@dataclass(frozen=True)
class ExpandedFeasibilityScenarioRecord:
    cap_percent: float
    feasible: bool
    feasible_candidate_count: int
    target_candidate_count: int
    minimum_feasible_candidate_count: int
    symbol_count: int
    timeframe_count: int
    state_count: int
    top_symbol: str
    top_symbol_share_percent: float
    top_timeframe: str
    top_timeframe_share_percent: float
    top_state: str
    top_state_share_percent: float
    threshold_pass_candidate_count: int
    threshold_pass_candidate_share_percent: float
    avg_score: float
    score_retention_percent: float
    failure_reason: str


@dataclass(frozen=True)
class ExpandedFeasibilityDistributionRecord:
    cap_percent: float
    dimension_name: str
    dimension_value: str
    candidate_count: int
    candidate_share_percent: float
    threshold_pass_count: int
    avg_score: float
    min_score: float
    max_score: float


@dataclass(frozen=True)
class ExpandedFeasibilityGateRecord:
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


def _threshold_pass(row: Dict[str, Any]) -> bool:
    return _safe_bool(row.get("threshold_passed_original"), False) or _safe_bool(row.get("source_candidate_original"), False)


def load_expanded_candidates(expansion_dir: Path) -> List[Dict[str, Any]]:
    rows = _read_csv(expansion_dir / "expanded_candidate_source_pool.csv")
    rows.sort(key=lambda row: (-_score(row), _dim(row, "symbol"), _dim(row, "timeframe"), _dim(row, "market_state")))
    return rows


def _counts(records: List[Dict[str, Any]], field: str) -> Dict[str, int]:
    out: Dict[str, int] = {}
    for row in records:
        value = _dim(row, field)
        out[value] = out.get(value, 0) + 1
    return out


def _top(records: List[Dict[str, Any]], field: str) -> Tuple[str, int, float]:
    if not records:
        return "NONE", 0, 0.0
    counts = _counts(records, field)
    value, count = max(counts.items(), key=lambda item: (item[1], item[0]))
    return value, count, count / len(records) * 100.0


def _id(row: Dict[str, Any], idx: int) -> str:
    for key in ["expanded_candidate_id", "source_sample_id", "sample_id"]:
        value = _safe_str(row.get(key), "")
        if value:
            return value
    return str(idx)


def greedy_cap_feasible_selection(
    records: List[Dict[str, Any]],
    cap_percent: float,
    target_count: int,
) -> List[Dict[str, Any]]:
    selected: List[Dict[str, Any]] = []
    selected_ids: set[str] = set()

    groups: Dict[Tuple[str, str, str], List[Tuple[int, Dict[str, Any]]]] = {}
    for idx, row in enumerate(records):
        key = (_dim(row, "symbol"), _dim(row, "timeframe"), _dim(row, "market_state"))
        groups.setdefault(key, []).append((idx, row))
    for rows in groups.values():
        rows.sort(key=lambda item: -_score(item[1]))

    # Balanced first, but preserving score inside each group.
    bucket_keys = sorted(groups.keys(), key=lambda key: (len(groups[key]), key[0], key[1], key[2]))

    def cap_ok(row: Dict[str, Any], allow_bootstrap: bool = True) -> bool:
        if allow_bootstrap and len(selected) < 9:
            return True
        next_total = len(selected) + 1
        for field in ["symbol", "timeframe"]:
            counts = _counts(selected, field)
            value = _dim(row, field)
            if (counts.get(value, 0) + 1) / next_total * 100.0 > cap_percent + 1e-12:
                return False
        return True

    progress = True
    while len(selected) < target_count and progress:
        progress = False
        for key in bucket_keys:
            if len(selected) >= target_count:
                break
            rows = groups[key]
            while rows:
                idx, row = rows.pop(0)
                rid = _id(row, idx)
                if rid in selected_ids:
                    continue
                if not cap_ok(row):
                    continue
                selected.append(row)
                selected_ids.add(rid)
                progress = True
                break

    # Post trim to actual cap.
    selected = _trim_to_cap(selected, "symbol", cap_percent)
    selected = _trim_to_cap(selected, "timeframe", cap_percent)
    return selected


def _trim_to_cap(records: List[Dict[str, Any]], field: str, cap_percent: float) -> List[Dict[str, Any]]:
    out = list(records)
    while out:
        value, count, share = _top(out, field)
        if share <= cap_percent + 1e-12:
            break
        group = [row for row in out if _dim(row, field) == value]
        weakest = min(group, key=lambda row: (_score(row), _dim(row, "symbol"), _dim(row, "timeframe"), _dim(row, "market_state")))
        removed = False
        new_out = []
        for row in out:
            if not removed and row is weakest:
                removed = True
                continue
            new_out.append(row)
        out = new_out
    return out


def build_distribution(cap_percent: float, records: List[Dict[str, Any]]) -> List[ExpandedFeasibilityDistributionRecord]:
    total = max(len(records), 1)
    out: List[ExpandedFeasibilityDistributionRecord] = []
    for field in ["symbol", "timeframe", "market_state"]:
        groups: Dict[str, List[Dict[str, Any]]] = {}
        for row in records:
            groups.setdefault(_dim(row, field), []).append(row)
        for value, rows in sorted(groups.items(), key=lambda item: (-len(item[1]), item[0])):
            scores = [_score(row) for row in rows]
            out.append(ExpandedFeasibilityDistributionRecord(
                cap_percent=cap_percent,
                dimension_name=field,
                dimension_value=value,
                candidate_count=len(rows),
                candidate_share_percent=round(len(rows) / total * 100.0, 10),
                threshold_pass_count=sum(1 for row in rows if _threshold_pass(row)),
                avg_score=round(mean(scores), 10) if scores else 0.0,
                min_score=round(min(scores), 10) if scores else 0.0,
                max_score=round(max(scores), 10) if scores else 0.0,
            ))
    return out


def scenario_for_cap(
    records: List[Dict[str, Any]],
    cap_percent: float,
    config: Dict[str, float],
    source_avg: float,
) -> Tuple[ExpandedFeasibilityScenarioRecord, List[ExpandedFeasibilityDistributionRecord], List[Dict[str, Any]]]:
    target = min(int(config["target_candidate_count"]), len(records))
    selected = greedy_cap_feasible_selection(records, cap_percent, target)
    scores = [_score(row) for row in selected]
    avg_score = mean(scores) if scores else 0.0
    score_retention = avg_score / max(source_avg, 1e-9) * 100.0 if source_avg else 0.0

    top_symbol, _, top_symbol_share = _top(selected, "symbol")
    top_timeframe, _, top_timeframe_share = _top(selected, "timeframe")
    top_state, _, top_state_share = _top(selected, "market_state")

    threshold_pass_count = sum(1 for row in selected if _threshold_pass(row))
    threshold_pass_share = threshold_pass_count / max(len(selected), 1) * 100.0

    reasons: List[str] = []
    if len(selected) < config["minimum_feasible_candidate_count"]:
        reasons.append("INSUFFICIENT_FEASIBLE_CANDIDATE_COUNT")
    if len(_counts(selected, "symbol")) < config["minimum_symbol_count"]:
        reasons.append("INSUFFICIENT_SYMBOL_COUNT")
    if len(_counts(selected, "timeframe")) < config["minimum_timeframe_count"]:
        reasons.append("INSUFFICIENT_TIMEFRAME_COUNT")
    if len(_counts(selected, "market_state")) < config["minimum_state_count"]:
        reasons.append("INSUFFICIENT_STATE_COUNT")
    if top_symbol_share > cap_percent:
        reasons.append("TOP_SYMBOL_CAP_FAILED")
    if top_timeframe_share > cap_percent:
        reasons.append("TOP_TIMEFRAME_CAP_FAILED")
    if threshold_pass_share < config["minimum_threshold_pass_share_percent"]:
        reasons.append("THRESHOLD_PASS_SHARE_TOO_LOW")
    if score_retention < config["minimum_score_retention_percent"]:
        reasons.append("SCORE_RETENTION_TOO_LOW")

    scenario = ExpandedFeasibilityScenarioRecord(
        cap_percent=cap_percent,
        feasible=not reasons,
        feasible_candidate_count=len(selected),
        target_candidate_count=target,
        minimum_feasible_candidate_count=int(config["minimum_feasible_candidate_count"]),
        symbol_count=len(_counts(selected, "symbol")),
        timeframe_count=len(_counts(selected, "timeframe")),
        state_count=len(_counts(selected, "market_state")),
        top_symbol=top_symbol,
        top_symbol_share_percent=round(top_symbol_share, 10),
        top_timeframe=top_timeframe,
        top_timeframe_share_percent=round(top_timeframe_share, 10),
        top_state=top_state,
        top_state_share_percent=round(top_state_share, 10),
        threshold_pass_candidate_count=threshold_pass_count,
        threshold_pass_candidate_share_percent=round(threshold_pass_share, 10),
        avg_score=round(avg_score, 10),
        score_retention_percent=round(score_retention, 10),
        failure_reason=";".join(reasons) if reasons else "",
    )
    return scenario, build_distribution(cap_percent, selected), selected


def build_gates(records: List[Dict[str, Any]], official: ExpandedFeasibilityScenarioRecord, config: Dict[str, float]) -> List[ExpandedFeasibilityGateRecord]:
    return [
        ExpandedFeasibilityGateRecord("EXPANDED_SOURCE_COUNT", len(records) >= config["minimum_expanded_candidate_count"], float(len(records)), float(config["minimum_expanded_candidate_count"]), "CRITICAL", "Expanded candidate source must exist."),
        ExpandedFeasibilityGateRecord("OFFICIAL_CAP_FEASIBLE", bool(official.feasible), 1.0 if official.feasible else 0.0, 1.0, "HIGH", "Official cap scenario should be feasible before quality review."),
        ExpandedFeasibilityGateRecord("OFFICIAL_FEASIBLE_COUNT", official.feasible_candidate_count >= config["minimum_feasible_candidate_count"], float(official.feasible_candidate_count), float(config["minimum_feasible_candidate_count"]), "HIGH", "Feasible candidate count must be sufficient."),
        ExpandedFeasibilityGateRecord("SYMBOL_COUNT", official.symbol_count >= config["minimum_symbol_count"], float(official.symbol_count), float(config["minimum_symbol_count"]), "HIGH", "Feasible set must have enough symbols."),
        ExpandedFeasibilityGateRecord("TIMEFRAME_COUNT", official.timeframe_count >= config["minimum_timeframe_count"], float(official.timeframe_count), float(config["minimum_timeframe_count"]), "HIGH", "Feasible set must have enough timeframes."),
        ExpandedFeasibilityGateRecord("STATE_COUNT", official.state_count >= config["minimum_state_count"], float(official.state_count), float(config["minimum_state_count"]), "HIGH", "Feasible set must have enough states."),
        ExpandedFeasibilityGateRecord("THRESHOLD_PASS_SHARE", official.threshold_pass_candidate_share_percent >= config["minimum_threshold_pass_share_percent"], official.threshold_pass_candidate_share_percent, float(config["minimum_threshold_pass_share_percent"]), "HIGH", "Feasible set should preserve true threshold-pass candidates."),
        ExpandedFeasibilityGateRecord("NO_RUNTIME_PUBLISH", 1.0, 1.0, 1.0, "CRITICAL", "No runtime publish."),
    ]


def run_expanded_candidate_feasibility_rerun(
    expansion_dir: Path | str = DEFAULT_EXPANSION_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
    config: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    expansion_dir = Path(expansion_dir)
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

    expansion_report = _read_json(expansion_dir / "candidate_source_expansion_rebuild_report.json")
    records = load_expanded_candidates(expansion_dir)
    source_scores = [_score(row) for row in records]
    source_avg = mean(source_scores) if source_scores else 0.0

    scenarios: List[ExpandedFeasibilityScenarioRecord] = []
    distributions: List[ExpandedFeasibilityDistributionRecord] = []
    official_selected: List[Dict[str, Any]] = []
    official_cap = float(cfg["official_cap_percent"])

    for cap in CAPS_TO_TEST:
        scenario, dist, selected = scenario_for_cap(records, cap, cfg, source_avg)
        scenarios.append(scenario)
        distributions.extend(dist)
        if cap == official_cap:
            official_selected = selected

    official = next((s for s in scenarios if s.cap_percent == official_cap), scenarios[0] if scenarios else None)
    if official is None:
        official = ExpandedFeasibilityScenarioRecord(official_cap, False, 0, 0, int(cfg["minimum_feasible_candidate_count"]), 0, 0, 0, "NONE", 0.0, "NONE", 0.0, "NONE", 0.0, 0, 0.0, 0.0, 0.0, "NO_SCENARIO")

    gates = build_gates(records, official, cfg)

    # Persist official feasible set if any.
    if official_selected:
        _write_csv(output_dir / "expanded_feasible_candidate_set_cap45.csv", official_selected)
    else:
        _write_csv(output_dir / "expanded_feasible_candidate_set_cap45.csv", [])

    _write_csv(output_dir / "expanded_candidate_feasibility_scenarios.csv", [asdict(row) for row in scenarios])
    _write_csv(output_dir / "expanded_candidate_feasibility_distribution.csv", [asdict(row) for row in distributions])
    _write_csv(output_dir / "expanded_candidate_feasibility_gates.csv", [asdict(row) for row in gates])

    critical_fail_count = sum(1 for gate in gates if not gate.passed and gate.severity == "CRITICAL")
    high_fail_count = sum(1 for gate in gates if not gate.passed and gate.severity == "HIGH")
    blockers: List[str] = []
    if len(records) < cfg["minimum_expanded_candidate_count"]:
        blockers.append("INSUFFICIENT_EXPANDED_CANDIDATE_SOURCE")
    if critical_fail_count > 0:
        blockers.append("CRITICAL_EXPANDED_FEASIBILITY_GATE_FAILURES_PRESENT")
    if high_fail_count > 0:
        blockers.append("HIGH_EXPANDED_FEASIBILITY_GATE_FAILURES_PRESENT")

    feasible_caps = [s.cap_percent for s in scenarios if s.feasible]
    if blockers:
        decision = DECISION_HELD
    elif official.feasible:
        decision = DECISION_READY_FOR_QUALITY
    elif feasible_caps:
        decision = DECISION_READY_FOR_POLICY_REPAIR
    else:
        decision = DECISION_HELD

    report = {
        "expanded_candidate_feasibility_rerun_status": STATUS_COMPLETED,
        "expanded_candidate_feasibility_rerun_decision": decision,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "source_expansion_report_loaded": bool(expansion_report),
        "source_expansion_decision": expansion_report.get("candidate_source_expansion_rebuild_decision"),
        "expanded_candidate_source_count": len(records),
        "expanded_candidate_source_score_avg": round(source_avg, 10),
        "official_cap_percent": official_cap,
        "cap_45_feasible": bool(official.feasible),
        "cap_45_feasible_candidate_count": official.feasible_candidate_count,
        "cap_45_symbol_count": official.symbol_count,
        "cap_45_timeframe_count": official.timeframe_count,
        "cap_45_state_count": official.state_count,
        "cap_45_top_symbol": official.top_symbol,
        "cap_45_top_symbol_share_percent": official.top_symbol_share_percent,
        "cap_45_top_timeframe": official.top_timeframe,
        "cap_45_top_timeframe_share_percent": official.top_timeframe_share_percent,
        "cap_45_top_state": official.top_state,
        "cap_45_top_state_share_percent": official.top_state_share_percent,
        "cap_45_threshold_pass_candidate_count": official.threshold_pass_candidate_count,
        "cap_45_threshold_pass_candidate_share_percent": official.threshold_pass_candidate_share_percent,
        "cap_45_score_retention_percent": official.score_retention_percent,
        "cap_45_failure_reason": official.failure_reason,
        "feasible_cap_count": len(feasible_caps),
        "lowest_feasible_cap_percent": min(feasible_caps, default=0.0),
        "tested_cap_percent_values": CAPS_TO_TEST,
        "expanded_feasible_candidate_set_cap45_created": bool(official_selected),
        "threshold_changed": False,
        "score_weights_changed": False,
        "review_only_not_runtime_activation": True,
        "runtime_publish_allowed": False,
        "config_write_allowed": False,
        "no_execution_preserved": True,
        "risk_final_authority": True,
        **NO_EXECUTION_FLAGS,
        "critical_gate_fail_count": critical_fail_count,
        "high_gate_fail_count": high_fail_count,
        "expanded_candidate_feasibility_rerun_passed": decision in {DECISION_READY_FOR_QUALITY, DECISION_READY_FOR_POLICY_REPAIR},
        "next_candidate_quality_review_required": decision == DECISION_READY_FOR_QUALITY,
        "next_diversification_policy_repair_required": decision == DECISION_READY_FOR_POLICY_REPAIR,
        "next_candidate_source_expansion_required": decision == DECISION_HELD,
        "next_paperbroker_shadow_review_allowed": False,
        "blocker_summary": sorted(set(blockers)),
    }

    _write_json(output_dir / "expanded_candidate_feasibility_rerun_report.json", report)

    if progress:
        for key in [
            "expanded_candidate_feasibility_rerun_status",
            "expanded_candidate_feasibility_rerun_decision",
            "version",
            "source_expansion_decision",
            "expanded_candidate_source_count",
            "expanded_candidate_source_score_avg",
            "official_cap_percent",
            "cap_45_feasible",
            "cap_45_feasible_candidate_count",
            "cap_45_symbol_count",
            "cap_45_timeframe_count",
            "cap_45_state_count",
            "cap_45_top_symbol",
            "cap_45_top_symbol_share_percent",
            "cap_45_top_timeframe",
            "cap_45_top_timeframe_share_percent",
            "cap_45_top_state",
            "cap_45_top_state_share_percent",
            "cap_45_threshold_pass_candidate_count",
            "cap_45_threshold_pass_candidate_share_percent",
            "cap_45_score_retention_percent",
            "cap_45_failure_reason",
            "feasible_cap_count",
            "lowest_feasible_cap_percent",
            "expanded_feasible_candidate_set_cap45_created",
            "threshold_changed",
            "score_weights_changed",
            "critical_gate_fail_count",
            "high_gate_fail_count",
            "runtime_publish_allowed",
            "config_write_allowed",
            "no_execution_preserved",
            "risk_final_authority",
            "next_candidate_quality_review_required",
            "next_diversification_policy_repair_required",
            "next_candidate_source_expansion_required",
            "next_paperbroker_shadow_review_allowed",
            "blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")

    return report


def run_default_expanded_candidate_feasibility_rerun(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_expanded_candidate_feasibility_rerun(output_dir=output_dir, overwrite=overwrite, progress=progress)


def main() -> None:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--expansion-dir", default=str(DEFAULT_EXPANSION_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--minimum-feasible-candidate-count", type=int, default=int(DEFAULT_CONFIG["minimum_feasible_candidate_count"]))
    parser.add_argument("--target-candidate-count", type=int, default=int(DEFAULT_CONFIG["target_candidate_count"]))
    parser.add_argument("--official-cap-percent", type=float, default=float(DEFAULT_CONFIG["official_cap_percent"]))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()

    run_expanded_candidate_feasibility_rerun(
        expansion_dir=Path(args.expansion_dir),
        output_dir=Path(args.output_dir),
        overwrite=args.overwrite,
        progress=args.progress,
        config={
            "minimum_feasible_candidate_count": args.minimum_feasible_candidate_count,
            "target_candidate_count": args.target_candidate_count,
            "official_cap_percent": args.official_cap_percent,
        },
    )


if __name__ == "__main__":
    main()
