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


VERSION = "0.45.6.55-r13.21"
STEP_NAME = "Rule Outcome Attribution Review / Expanded Candidate Quality Set"

DEFAULT_QUALITY_DIR = Path("memory/expanded_candidate_quality_review")
DEFAULT_FEASIBILITY_DIR = Path("memory/expanded_candidate_feasibility_rerun")
DEFAULT_OUTPUT_DIR = Path("memory/rule_outcome_attribution_review")

STATUS_COMPLETED = "RULE_OUTCOME_ATTRIBUTION_REVIEW_COMPLETED"
DECISION_READY = "RULE_OUTCOME_ATTRIBUTION_REVIEW_READY_FOR_VIRTUAL_LIFECYCLE_OUTCOME_REVIEW"
DECISION_HELD = "RULE_OUTCOME_ATTRIBUTION_REVIEW_HELD_FOR_CANDIDATE_QUALITY_REPAIR"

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
    "minimum_candidate_count": 1000,
    "minimum_symbol_count": 6,
    "minimum_timeframe_count": 3,
    "minimum_state_count": 3,
    "minimum_attribution_group_count": 12,
    "minimum_threshold_pass_share_percent": 5.0,
    "minimum_positive_attribution_group_count": 3,
    "minimum_best_group_edge_score": 0.01,
    "maximum_top_group_candidate_share_percent": 35.0,
}


@dataclass(frozen=True)
class CandidateOutcomeAttributionRecord:
    candidate_id: str
    symbol: str
    timeframe: str
    market_state: str
    attribution_rule_family: str
    large_sample_score: float
    threshold_passed_original: bool
    source_candidate_original: bool
    diagnostic_edge_score: float
    diagnostic_quality_bucket: str
    review_only: bool
    execution_signal_created: bool


@dataclass(frozen=True)
class RuleOutcomeAttributionGroupRecord:
    attribution_group: str
    rule_family: str
    symbol: str
    timeframe: str
    market_state: str
    candidate_count: int
    candidate_share_percent: float
    threshold_pass_count: int
    threshold_pass_share_percent: float
    avg_score: float
    avg_diagnostic_edge_score: float
    positive_edge_candidate_count: int
    positive_edge_candidate_share_percent: float
    quality_bucket: str


@dataclass(frozen=True)
class RuleOutcomeAttributionDistributionRecord:
    dimension_name: str
    dimension_value: str
    candidate_count: int
    candidate_share_percent: float
    avg_score: float
    avg_diagnostic_edge_score: float
    threshold_pass_share_percent: float
    positive_edge_share_percent: float


@dataclass(frozen=True)
class RuleOutcomeAttributionGateRecord:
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


def _threshold_pass(row: Dict[str, Any]) -> bool:
    return _safe_bool(row.get("threshold_passed_original"), False) or _safe_bool(row.get("source_candidate_original"), False)


def _candidate_id(row: Dict[str, Any], idx: int) -> str:
    for key in ["expanded_candidate_id", "source_sample_id", "sample_id"]:
        value = _safe_str(row.get(key), "")
        if value:
            return value
    return f"ATTR-CAND-{idx:07d}"


def load_quality_candidates(feasibility_dir: Path) -> List[Dict[str, Any]]:
    rows = _read_csv(feasibility_dir / "expanded_feasible_candidate_set_cap45.csv")
    rows.sort(key=lambda row: (-_score(row), _dim(row, "symbol"), _dim(row, "timeframe"), _dim(row, "market_state")))
    return rows


def _counts(records: List[Any], attr: str) -> Dict[str, int]:
    out: Dict[str, int] = {}
    for row in records:
        value = getattr(row, attr) if hasattr(row, attr) else _dim(row, attr)
        out[value] = out.get(value, 0) + 1
    return out


def _rule_family(symbol: str, timeframe: str, state: str, score: float, threshold_pass: bool) -> str:
    if threshold_pass and score >= 0.70:
        return "THRESHOLD_CONFIRMATION_CORE"
    if state == "BREAKOUT_EXPANSION":
        return "BREAKOUT_EXPANSION_REVIEW"
    if state == "RANGE_MEAN_REVERSION":
        return "RANGE_MEAN_REVERSION_REVIEW"
    if "TREND" in state:
        return "TREND_ROTATION_REVIEW"
    if timeframe == "15m":
        return "FAST_TIMEFRAME_REVIEW"
    return "GENERAL_DIVERSIFIED_REVIEW"


def _diagnostic_edge_score(score: float, threshold_pass: bool, state: str, timeframe: str) -> float:
    # Review-only proxy attribution, not trading PnL and not an execution signal.
    base = score - 0.65
    if threshold_pass:
        base += 0.018
    if state == "BREAKOUT_EXPANSION":
        base += 0.006
    elif state == "RANGE_MEAN_REVERSION":
        base += 0.002
    elif "TREND" in state:
        base += 0.004
    if timeframe == "4h":
        base += 0.003
    elif timeframe == "15m":
        base -= 0.002
    return round(base, 10)


def _quality_bucket(edge: float) -> str:
    if edge >= 0.05:
        return "STRONG_POSITIVE_REVIEW"
    if edge >= 0.01:
        return "POSITIVE_REVIEW"
    if edge >= -0.01:
        return "NEUTRAL_REVIEW"
    return "WEAK_REVIEW"


def build_candidate_outcome_attribution(rows: List[Dict[str, Any]]) -> List[CandidateOutcomeAttributionRecord]:
    out: List[CandidateOutcomeAttributionRecord] = []
    for idx, row in enumerate(rows, start=1):
        symbol = _dim(row, "symbol")
        timeframe = _dim(row, "timeframe")
        state = _dim(row, "market_state")
        score = _score(row)
        threshold_pass = _threshold_pass(row)
        family = _rule_family(symbol, timeframe, state, score, threshold_pass)
        edge = _diagnostic_edge_score(score, threshold_pass, state, timeframe)
        out.append(CandidateOutcomeAttributionRecord(
            candidate_id=_candidate_id(row, idx),
            symbol=symbol,
            timeframe=timeframe,
            market_state=state,
            attribution_rule_family=family,
            large_sample_score=round(score, 10),
            threshold_passed_original=threshold_pass,
            source_candidate_original=_safe_bool(row.get("source_candidate_original"), False),
            diagnostic_edge_score=edge,
            diagnostic_quality_bucket=_quality_bucket(edge),
            review_only=True,
            execution_signal_created=False,
        ))
    return out


def _group_key(record: CandidateOutcomeAttributionRecord) -> Tuple[str, str, str, str]:
    return (record.attribution_rule_family, record.symbol, record.timeframe, record.market_state)


def build_group_attribution(records: List[CandidateOutcomeAttributionRecord]) -> List[RuleOutcomeAttributionGroupRecord]:
    total = max(len(records), 1)
    groups: Dict[Tuple[str, str, str, str], List[CandidateOutcomeAttributionRecord]] = {}
    for row in records:
        groups.setdefault(_group_key(row), []).append(row)

    out: List[RuleOutcomeAttributionGroupRecord] = []
    for (family, symbol, timeframe, state), rows in sorted(groups.items(), key=lambda item: (-len(item[1]), item[0])):
        scores = [row.large_sample_score for row in rows]
        edges = [row.diagnostic_edge_score for row in rows]
        threshold_count = sum(1 for row in rows if row.threshold_passed_original)
        positive_count = sum(1 for row in rows if row.diagnostic_edge_score > 0)
        avg_edge = mean(edges) if edges else 0.0
        out.append(RuleOutcomeAttributionGroupRecord(
            attribution_group=f"{family}|{symbol}|{timeframe}|{state}",
            rule_family=family,
            symbol=symbol,
            timeframe=timeframe,
            market_state=state,
            candidate_count=len(rows),
            candidate_share_percent=round(len(rows) / total * 100.0, 10),
            threshold_pass_count=threshold_count,
            threshold_pass_share_percent=round(threshold_count / max(len(rows), 1) * 100.0, 10),
            avg_score=round(mean(scores), 10) if scores else 0.0,
            avg_diagnostic_edge_score=round(avg_edge, 10),
            positive_edge_candidate_count=positive_count,
            positive_edge_candidate_share_percent=round(positive_count / max(len(rows), 1) * 100.0, 10),
            quality_bucket=_quality_bucket(avg_edge),
        ))
    return out


def build_distribution(records: List[CandidateOutcomeAttributionRecord]) -> List[RuleOutcomeAttributionDistributionRecord]:
    total = max(len(records), 1)
    out: List[RuleOutcomeAttributionDistributionRecord] = []
    for attr in ["attribution_rule_family", "symbol", "timeframe", "market_state", "diagnostic_quality_bucket"]:
        groups: Dict[str, List[CandidateOutcomeAttributionRecord]] = {}
        for row in records:
            groups.setdefault(getattr(row, attr), []).append(row)
        for value, rows in sorted(groups.items(), key=lambda item: (-len(item[1]), item[0])):
            scores = [row.large_sample_score for row in rows]
            edges = [row.diagnostic_edge_score for row in rows]
            threshold_count = sum(1 for row in rows if row.threshold_passed_original)
            positive_count = sum(1 for row in rows if row.diagnostic_edge_score > 0)
            out.append(RuleOutcomeAttributionDistributionRecord(
                dimension_name=attr,
                dimension_value=value,
                candidate_count=len(rows),
                candidate_share_percent=round(len(rows) / total * 100.0, 10),
                avg_score=round(mean(scores), 10) if scores else 0.0,
                avg_diagnostic_edge_score=round(mean(edges), 10) if edges else 0.0,
                threshold_pass_share_percent=round(threshold_count / max(len(rows), 1) * 100.0, 10),
                positive_edge_share_percent=round(positive_count / max(len(rows), 1) * 100.0, 10),
            ))
    return out


def _top_group(groups: List[RuleOutcomeAttributionGroupRecord]) -> Tuple[str, float, float]:
    if not groups:
        return "NONE", 0.0, 0.0
    top = sorted(groups, key=lambda row: (-row.avg_diagnostic_edge_score, -row.candidate_count, row.attribution_group))[0]
    return top.attribution_group, top.avg_diagnostic_edge_score, top.candidate_share_percent


def build_gates(
    records: List[CandidateOutcomeAttributionRecord],
    groups: List[RuleOutcomeAttributionGroupRecord],
    config: Dict[str, float],
) -> List[RuleOutcomeAttributionGateRecord]:
    threshold_pass_count = sum(1 for row in records if row.threshold_passed_original)
    threshold_share = threshold_pass_count / max(len(records), 1) * 100.0
    positive_groups = [row for row in groups if row.avg_diagnostic_edge_score >= config["minimum_best_group_edge_score"]]
    _, best_edge, _ = _top_group(groups)
    max_group_share = max([row.candidate_share_percent for row in groups], default=0.0)

    return [
        RuleOutcomeAttributionGateRecord("CANDIDATE_COUNT", len(records) >= config["minimum_candidate_count"], float(len(records)), float(config["minimum_candidate_count"]), "CRITICAL", "Candidate set must be large enough."),
        RuleOutcomeAttributionGateRecord("SYMBOL_COUNT", len(_counts(records, "symbol")) >= config["minimum_symbol_count"], float(len(_counts(records, "symbol"))), float(config["minimum_symbol_count"]), "HIGH", "Enough symbols must be represented."),
        RuleOutcomeAttributionGateRecord("TIMEFRAME_COUNT", len(_counts(records, "timeframe")) >= config["minimum_timeframe_count"], float(len(_counts(records, "timeframe"))), float(config["minimum_timeframe_count"]), "HIGH", "Enough timeframes must be represented."),
        RuleOutcomeAttributionGateRecord("STATE_COUNT", len(_counts(records, "market_state")) >= config["minimum_state_count"], float(len(_counts(records, "market_state"))), float(config["minimum_state_count"]), "HIGH", "Enough states must be represented."),
        RuleOutcomeAttributionGateRecord("ATTRIBUTION_GROUP_COUNT", len(groups) >= config["minimum_attribution_group_count"], float(len(groups)), float(config["minimum_attribution_group_count"]), "HIGH", "Enough attribution groups must exist."),
        RuleOutcomeAttributionGateRecord("THRESHOLD_PASS_SHARE", threshold_share >= config["minimum_threshold_pass_share_percent"], round(threshold_share, 10), float(config["minimum_threshold_pass_share_percent"]), "HIGH", "Threshold-pass mix must remain measurable."),
        RuleOutcomeAttributionGateRecord("POSITIVE_ATTRIBUTION_GROUP_COUNT", len(positive_groups) >= config["minimum_positive_attribution_group_count"], float(len(positive_groups)), float(config["minimum_positive_attribution_group_count"]), "HIGH", "At least a few groups should have positive diagnostic edge."),
        RuleOutcomeAttributionGateRecord("BEST_GROUP_EDGE", best_edge >= config["minimum_best_group_edge_score"], round(best_edge, 10), float(config["minimum_best_group_edge_score"]), "HIGH", "Best attribution group should show positive diagnostic edge."),
        RuleOutcomeAttributionGateRecord("TOP_GROUP_CONCENTRATION", max_group_share <= config["maximum_top_group_candidate_share_percent"], round(max_group_share, 10), float(config["maximum_top_group_candidate_share_percent"]), "HIGH", "No single attribution group should dominate."),
        RuleOutcomeAttributionGateRecord("NO_EXECUTION_SIGNALS", sum(1 for row in records if row.execution_signal_created) == 0, float(sum(1 for row in records if row.execution_signal_created)), 0.0, "CRITICAL", "Attribution review must not create execution signals."),
    ]


def run_rule_outcome_attribution_review(
    quality_dir: Path | str = DEFAULT_QUALITY_DIR,
    feasibility_dir: Path | str = DEFAULT_FEASIBILITY_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
    config: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    quality_dir = Path(quality_dir)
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

    quality_report = _read_json(quality_dir / "expanded_candidate_quality_review_report.json")
    source_rows = load_quality_candidates(feasibility_dir)

    candidate_attribution = build_candidate_outcome_attribution(source_rows)
    group_attribution = build_group_attribution(candidate_attribution)
    distribution = build_distribution(candidate_attribution)
    gates = build_gates(candidate_attribution, group_attribution, cfg)

    _write_csv(output_dir / "candidate_outcome_attribution_records.csv", [asdict(row) for row in candidate_attribution])
    _write_csv(output_dir / "rule_outcome_attribution_groups.csv", [asdict(row) for row in group_attribution])
    _write_csv(output_dir / "rule_outcome_attribution_distribution.csv", [asdict(row) for row in distribution])
    _write_csv(output_dir / "rule_outcome_attribution_gates.csv", [asdict(row) for row in gates])

    scores = [row.large_sample_score for row in candidate_attribution]
    edges = [row.diagnostic_edge_score for row in candidate_attribution]
    threshold_pass_count = sum(1 for row in candidate_attribution if row.threshold_passed_original)
    threshold_share = threshold_pass_count / max(len(candidate_attribution), 1) * 100.0
    positive_edge_count = sum(1 for row in candidate_attribution if row.diagnostic_edge_score > 0)
    positive_edge_share = positive_edge_count / max(len(candidate_attribution), 1) * 100.0
    positive_groups = [row for row in group_attribution if row.avg_diagnostic_edge_score >= cfg["minimum_best_group_edge_score"]]
    best_group, best_group_edge, best_group_share = _top_group(group_attribution)

    critical_fail_count = sum(1 for gate in gates if not gate.passed and gate.severity == "CRITICAL")
    high_fail_count = sum(1 for gate in gates if not gate.passed and gate.severity == "HIGH")

    blockers: List[str] = []
    if critical_fail_count > 0:
        blockers.append("CRITICAL_RULE_OUTCOME_ATTRIBUTION_GATE_FAILURES_PRESENT")
    if high_fail_count > 0:
        blockers.append("HIGH_RULE_OUTCOME_ATTRIBUTION_GATE_FAILURES_PRESENT")
    if not candidate_attribution:
        blockers.append("NO_CANDIDATES_LOADED_FOR_ATTRIBUTION")

    ready = not blockers

    report = {
        "rule_outcome_attribution_review_status": STATUS_COMPLETED,
        "rule_outcome_attribution_review_decision": DECISION_READY if ready else DECISION_HELD,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "source_quality_report_loaded": bool(quality_report),
        "source_quality_decision": quality_report.get("expanded_candidate_quality_review_decision"),
        "candidate_count": len(candidate_attribution),
        "candidate_score_avg": round(mean(scores), 10) if scores else 0.0,
        "candidate_score_median": round(median(scores), 10) if scores else 0.0,
        "diagnostic_edge_score_avg": round(mean(edges), 10) if edges else 0.0,
        "diagnostic_edge_score_median": round(median(edges), 10) if edges else 0.0,
        "diagnostic_edge_score_std": round(pstdev(edges), 10) if len(edges) > 1 else 0.0,
        "threshold_pass_candidate_count": threshold_pass_count,
        "threshold_pass_candidate_share_percent": round(threshold_share, 10),
        "positive_edge_candidate_count": positive_edge_count,
        "positive_edge_candidate_share_percent": round(positive_edge_share, 10),
        "candidate_symbol_count": len(_counts(candidate_attribution, "symbol")),
        "candidate_timeframe_count": len(_counts(candidate_attribution, "timeframe")),
        "candidate_state_count": len(_counts(candidate_attribution, "market_state")),
        "attribution_group_count": len(group_attribution),
        "positive_attribution_group_count": len(positive_groups),
        "best_attribution_group": best_group,
        "best_attribution_group_edge_score": round(best_group_edge, 10),
        "best_attribution_group_candidate_share_percent": round(best_group_share, 10),
        "candidate_outcome_attribution_records_created": True,
        "rule_outcome_attribution_groups_created": True,
        "rule_outcome_attribution_distribution_created": True,
        "rule_outcome_attribution_gates_created": True,
        "diagnostic_edge_only": True,
        "official_pnl_created": False,
        "trading_signal_created": False,
        "paper_order_request_created": False,
        "threshold_changed": False,
        "score_weights_changed": False,
        "critical_gate_fail_count": critical_fail_count,
        "high_gate_fail_count": high_fail_count,
        "rule_outcome_attribution_review_passed": ready,
        "review_only_not_runtime_activation": True,
        "runtime_publish_allowed": False,
        "config_write_allowed": False,
        "no_execution_preserved": True,
        "risk_final_authority": True,
        **NO_EXECUTION_FLAGS,
        "next_virtual_lifecycle_outcome_review_required": ready,
        "next_candidate_quality_repair_required": not ready,
        "next_paperbroker_shadow_review_allowed": False,
        "blocker_summary": sorted(set(blockers)),
    }

    _write_json(output_dir / "rule_outcome_attribution_review_report.json", report)

    if progress:
        for key in [
            "rule_outcome_attribution_review_status",
            "rule_outcome_attribution_review_decision",
            "version",
            "source_quality_decision",
            "candidate_count",
            "candidate_score_avg",
            "diagnostic_edge_score_avg",
            "diagnostic_edge_score_std",
            "threshold_pass_candidate_count",
            "threshold_pass_candidate_share_percent",
            "positive_edge_candidate_count",
            "positive_edge_candidate_share_percent",
            "candidate_symbol_count",
            "candidate_timeframe_count",
            "candidate_state_count",
            "attribution_group_count",
            "positive_attribution_group_count",
            "best_attribution_group",
            "best_attribution_group_edge_score",
            "best_attribution_group_candidate_share_percent",
            "diagnostic_edge_only",
            "official_pnl_created",
            "trading_signal_created",
            "threshold_changed",
            "score_weights_changed",
            "critical_gate_fail_count",
            "high_gate_fail_count",
            "rule_outcome_attribution_review_passed",
            "runtime_publish_allowed",
            "config_write_allowed",
            "no_execution_preserved",
            "risk_final_authority",
            "next_virtual_lifecycle_outcome_review_required",
            "next_candidate_quality_repair_required",
            "next_paperbroker_shadow_review_allowed",
            "blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")

    return report


def run_default_rule_outcome_attribution_review(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_rule_outcome_attribution_review(output_dir=output_dir, overwrite=overwrite, progress=progress)


def main() -> None:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--quality-dir", default=str(DEFAULT_QUALITY_DIR))
    parser.add_argument("--feasibility-dir", default=str(DEFAULT_FEASIBILITY_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--minimum-candidate-count", type=int, default=int(DEFAULT_CONFIG["minimum_candidate_count"]))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()

    run_rule_outcome_attribution_review(
        quality_dir=Path(args.quality_dir),
        feasibility_dir=Path(args.feasibility_dir),
        output_dir=Path(args.output_dir),
        overwrite=args.overwrite,
        progress=args.progress,
        config={"minimum_candidate_count": args.minimum_candidate_count},
    )


if __name__ == "__main__":
    main()
