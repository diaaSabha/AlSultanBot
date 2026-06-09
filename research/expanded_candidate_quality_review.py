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


VERSION = "0.45.6.54-r13.20"
STEP_NAME = "Expanded Candidate Quality Review / Cap45 Feasible Set"

DEFAULT_FEASIBILITY_DIR = Path("memory/expanded_candidate_feasibility_rerun")
DEFAULT_OUTPUT_DIR = Path("memory/expanded_candidate_quality_review")

STATUS_COMPLETED = "EXPANDED_CANDIDATE_QUALITY_REVIEW_COMPLETED"
DECISION_READY = "EXPANDED_CANDIDATE_QUALITY_REVIEW_READY_FOR_RULE_OUTCOME_ATTRIBUTION_REVIEW"
DECISION_HELD = "EXPANDED_CANDIDATE_QUALITY_REVIEW_HELD_FOR_CANDIDATE_SOURCE_REPAIR"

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
    "maximum_top_symbol_share_percent": 45.0,
    "maximum_top_timeframe_share_percent": 45.0,
    "maximum_top_state_share_percent": 70.0,
    "minimum_threshold_pass_share_percent": 5.0,
    "minimum_average_score": 0.62,
    "minimum_score_std": 0.01,
    "minimum_score_range": 0.05,
}


@dataclass(frozen=True)
class QualityDistributionRecord:
    dimension_name: str
    dimension_value: str
    candidate_count: int
    candidate_share_percent: float
    threshold_pass_count: int
    threshold_pass_share_percent: float
    avg_score: float
    median_score: float
    min_score: float
    max_score: float


@dataclass(frozen=True)
class QualityScoreBandRecord:
    score_band: str
    candidate_count: int
    candidate_share_percent: float
    threshold_pass_count: int
    threshold_pass_share_percent: float
    symbol_count: int
    timeframe_count: int
    state_count: int


@dataclass(frozen=True)
class QualityGateRecord:
    gate_name: str
    passed: bool
    observed_value: float
    required_value: float
    severity: str
    detail: str


@dataclass(frozen=True)
class QualityFindingRecord:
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


def _dim(row: Dict[str, Any], field: str) -> str:
    return _safe_str(row.get(field), f"UNKNOWN_{field.upper()}")


def _threshold_pass(row: Dict[str, Any]) -> bool:
    return _safe_bool(row.get("threshold_passed_original"), False) or _safe_bool(row.get("source_candidate_original"), False)


def load_feasible_candidates(feasibility_dir: Path) -> List[Dict[str, Any]]:
    rows = _read_csv(feasibility_dir / "expanded_feasible_candidate_set_cap45.csv")
    rows.sort(key=lambda row: (-_score(row), _dim(row, "symbol"), _dim(row, "timeframe"), _dim(row, "market_state")))
    return rows


def _counts(rows: List[Dict[str, Any]], field: str) -> Dict[str, int]:
    out: Dict[str, int] = {}
    for row in rows:
        value = _dim(row, field)
        out[value] = out.get(value, 0) + 1
    return out


def _top_share(rows: List[Dict[str, Any]], field: str) -> Tuple[str, int, float]:
    if not rows:
        return "NONE", 0, 0.0
    counts = _counts(rows, field)
    value, count = max(counts.items(), key=lambda item: (item[1], item[0]))
    return value, count, count / len(rows) * 100.0


def build_distribution(rows: List[Dict[str, Any]]) -> List[QualityDistributionRecord]:
    total = max(len(rows), 1)
    output: List[QualityDistributionRecord] = []
    for field in ["symbol", "timeframe", "market_state"]:
        groups: Dict[str, List[Dict[str, Any]]] = {}
        for row in rows:
            groups.setdefault(_dim(row, field), []).append(row)
        for value, group_rows in sorted(groups.items(), key=lambda item: (-len(item[1]), item[0])):
            scores = [_score(row) for row in group_rows]
            threshold_count = sum(1 for row in group_rows if _threshold_pass(row))
            output.append(QualityDistributionRecord(
                dimension_name=field,
                dimension_value=value,
                candidate_count=len(group_rows),
                candidate_share_percent=round(len(group_rows) / total * 100.0, 10),
                threshold_pass_count=threshold_count,
                threshold_pass_share_percent=round(threshold_count / max(len(group_rows), 1) * 100.0, 10),
                avg_score=round(mean(scores), 10) if scores else 0.0,
                median_score=round(median(scores), 10) if scores else 0.0,
                min_score=round(min(scores), 10) if scores else 0.0,
                max_score=round(max(scores), 10) if scores else 0.0,
            ))
    return output


def _band(score: float) -> str:
    if score >= 0.70:
        return "SCORE_GE_0_70"
    if score >= 0.66:
        return "SCORE_0_66_TO_0_6999"
    if score >= 0.62:
        return "SCORE_0_62_TO_0_6599"
    return "SCORE_LT_0_62"


def build_score_bands(rows: List[Dict[str, Any]]) -> List[QualityScoreBandRecord]:
    total = max(len(rows), 1)
    groups: Dict[str, List[Dict[str, Any]]] = {}
    for row in rows:
        groups.setdefault(_band(_score(row)), []).append(row)
    out: List[QualityScoreBandRecord] = []
    order = ["SCORE_GE_0_70", "SCORE_0_66_TO_0_6999", "SCORE_0_62_TO_0_6599", "SCORE_LT_0_62"]
    for band_name in order:
        group_rows = groups.get(band_name, [])
        threshold_count = sum(1 for row in group_rows if _threshold_pass(row))
        out.append(QualityScoreBandRecord(
            score_band=band_name,
            candidate_count=len(group_rows),
            candidate_share_percent=round(len(group_rows) / total * 100.0, 10),
            threshold_pass_count=threshold_count,
            threshold_pass_share_percent=round(threshold_count / max(len(group_rows), 1) * 100.0, 10),
            symbol_count=len(_counts(group_rows, "symbol")),
            timeframe_count=len(_counts(group_rows, "timeframe")),
            state_count=len(_counts(group_rows, "market_state")),
        ))
    return out


def build_gates(rows: List[Dict[str, Any]], config: Dict[str, float]) -> List[QualityGateRecord]:
    scores = [_score(row) for row in rows]
    avg_score = mean(scores) if scores else 0.0
    score_std = pstdev(scores) if len(scores) > 1 else 0.0
    score_range = (max(scores) - min(scores)) if scores else 0.0
    threshold_pass_count = sum(1 for row in rows if _threshold_pass(row))
    threshold_pass_share = threshold_pass_count / max(len(rows), 1) * 100.0
    _, _, top_symbol_share = _top_share(rows, "symbol")
    _, _, top_timeframe_share = _top_share(rows, "timeframe")
    _, _, top_state_share = _top_share(rows, "market_state")

    return [
        QualityGateRecord("CANDIDATE_COUNT", len(rows) >= config["minimum_candidate_count"], float(len(rows)), float(config["minimum_candidate_count"]), "CRITICAL", "Feasible candidate set must be large enough."),
        QualityGateRecord("SYMBOL_COUNT", len(_counts(rows, "symbol")) >= config["minimum_symbol_count"], float(len(_counts(rows, "symbol"))), float(config["minimum_symbol_count"]), "HIGH", "Enough symbols must be represented."),
        QualityGateRecord("TIMEFRAME_COUNT", len(_counts(rows, "timeframe")) >= config["minimum_timeframe_count"], float(len(_counts(rows, "timeframe"))), float(config["minimum_timeframe_count"]), "HIGH", "Enough timeframes must be represented."),
        QualityGateRecord("STATE_COUNT", len(_counts(rows, "market_state")) >= config["minimum_state_count"], float(len(_counts(rows, "market_state"))), float(config["minimum_state_count"]), "HIGH", "Enough states must be represented."),
        QualityGateRecord("TOP_SYMBOL_CONCENTRATION", top_symbol_share <= config["maximum_top_symbol_share_percent"], round(top_symbol_share, 10), float(config["maximum_top_symbol_share_percent"]), "HIGH", "Top symbol concentration must be controlled."),
        QualityGateRecord("TOP_TIMEFRAME_CONCENTRATION", top_timeframe_share <= config["maximum_top_timeframe_share_percent"], round(top_timeframe_share, 10), float(config["maximum_top_timeframe_share_percent"]), "HIGH", "Top timeframe concentration must be controlled."),
        QualityGateRecord("TOP_STATE_CONCENTRATION", top_state_share <= config["maximum_top_state_share_percent"], round(top_state_share, 10), float(config["maximum_top_state_share_percent"]), "HIGH", "Top state concentration must be controlled."),
        QualityGateRecord("THRESHOLD_PASS_SHARE", threshold_pass_share >= config["minimum_threshold_pass_share_percent"], round(threshold_pass_share, 10), float(config["minimum_threshold_pass_share_percent"]), "HIGH", "Feasible candidate set must contain true threshold-pass candidates."),
        QualityGateRecord("AVERAGE_SCORE", avg_score >= config["minimum_average_score"], round(avg_score, 10), float(config["minimum_average_score"]), "HIGH", "Average candidate score must be high enough for review."),
        QualityGateRecord("SCORE_STD", score_std >= config["minimum_score_std"], round(score_std, 10), float(config["minimum_score_std"]), "WARNING", "Score variance must not be fully compressed."),
        QualityGateRecord("SCORE_RANGE", score_range >= config["minimum_score_range"], round(score_range, 10), float(config["minimum_score_range"]), "WARNING", "Score range must not be fully compressed."),
    ]


def build_findings(rows: List[Dict[str, Any]]) -> List[QualityFindingRecord]:
    findings: List[QualityFindingRecord] = []
    scores = [_score(row) for row in rows]
    threshold_pass_count = sum(1 for row in rows if _threshold_pass(row))
    threshold_share = threshold_pass_count / max(len(rows), 1) * 100.0
    top_symbol, _, top_symbol_share = _top_share(rows, "symbol")
    top_tf, _, top_tf_share = _top_share(rows, "timeframe")
    top_state, _, top_state_share = _top_share(rows, "market_state")

    findings.append(QualityFindingRecord(
        "THRESHOLD_PASS_MIX",
        "PASS" if threshold_share >= 5.0 else "WARN",
        "HIGH",
        f"{threshold_pass_count}/{len(rows)} ({threshold_share:.4f}%)",
        "Candidate pool contains a measurable but minority share of original threshold-pass candidates.",
    ))
    findings.append(QualityFindingRecord(
        "TOP_SYMBOL_DIVERSITY",
        "PASS" if top_symbol_share <= 45.0 else "FAIL",
        "HIGH",
        f"{top_symbol}={top_symbol_share:.4f}%",
        "Top symbol concentration should remain below cap45.",
    ))
    findings.append(QualityFindingRecord(
        "TOP_TIMEFRAME_DIVERSITY",
        "PASS" if top_tf_share <= 45.0 else "FAIL",
        "HIGH",
        f"{top_tf}={top_tf_share:.4f}%",
        "Top timeframe concentration should remain below cap45.",
    ))
    findings.append(QualityFindingRecord(
        "SCORE_DISTRIBUTION",
        "PASS" if scores and (max(scores) - min(scores)) >= 0.05 else "WARN",
        "WARNING",
        f"min={min(scores) if scores else 0.0:.6f};max={max(scores) if scores else 0.0:.6f}",
        "Review set should preserve enough score spread for later attribution.",
    ))
    return findings


def run_expanded_candidate_quality_review(
    feasibility_dir: Path | str = DEFAULT_FEASIBILITY_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
    config: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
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

    source_report = _read_json(feasibility_dir / "expanded_candidate_feasibility_rerun_report.json")
    rows = load_feasible_candidates(feasibility_dir)
    distribution = build_distribution(rows)
    score_bands = build_score_bands(rows)
    gates = build_gates(rows, cfg)
    findings = build_findings(rows)

    _write_csv(output_dir / "expanded_candidate_quality_distribution.csv", [asdict(row) for row in distribution])
    _write_csv(output_dir / "expanded_candidate_quality_score_bands.csv", [asdict(row) for row in score_bands])
    _write_csv(output_dir / "expanded_candidate_quality_gates.csv", [asdict(row) for row in gates])
    _write_csv(output_dir / "expanded_candidate_quality_findings.csv", [asdict(row) for row in findings])

    scores = [_score(row) for row in rows]
    threshold_pass_count = sum(1 for row in rows if _threshold_pass(row))
    threshold_share = threshold_pass_count / max(len(rows), 1) * 100.0
    top_symbol, _, top_symbol_share = _top_share(rows, "symbol")
    top_tf, _, top_tf_share = _top_share(rows, "timeframe")
    top_state, _, top_state_share = _top_share(rows, "market_state")

    critical_fail_count = sum(1 for gate in gates if not gate.passed and gate.severity == "CRITICAL")
    high_fail_count = sum(1 for gate in gates if not gate.passed and gate.severity == "HIGH")
    warning_count = sum(1 for gate in gates if not gate.passed and gate.severity == "WARNING")

    blockers: List[str] = []
    if critical_fail_count > 0:
        blockers.append("CRITICAL_CANDIDATE_QUALITY_GATE_FAILURES_PRESENT")
    if high_fail_count > 0:
        blockers.append("HIGH_CANDIDATE_QUALITY_GATE_FAILURES_PRESENT")
    if not rows:
        blockers.append("NO_FEASIBLE_CANDIDATES_LOADED")

    ready = not blockers

    report = {
        "expanded_candidate_quality_review_status": STATUS_COMPLETED,
        "expanded_candidate_quality_review_decision": DECISION_READY if ready else DECISION_HELD,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "source_feasibility_report_loaded": bool(source_report),
        "source_feasibility_decision": source_report.get("expanded_candidate_feasibility_rerun_decision"),
        "candidate_count": len(rows),
        "candidate_score_avg": round(mean(scores), 10) if scores else 0.0,
        "candidate_score_median": round(median(scores), 10) if scores else 0.0,
        "candidate_score_std": round(pstdev(scores), 10) if len(scores) > 1 else 0.0,
        "candidate_score_min": round(min(scores), 10) if scores else 0.0,
        "candidate_score_max": round(max(scores), 10) if scores else 0.0,
        "candidate_score_range": round((max(scores) - min(scores)), 10) if scores else 0.0,
        "threshold_pass_candidate_count": threshold_pass_count,
        "threshold_pass_candidate_share_percent": round(threshold_share, 10),
        "candidate_symbol_count": len(_counts(rows, "symbol")),
        "candidate_timeframe_count": len(_counts(rows, "timeframe")),
        "candidate_state_count": len(_counts(rows, "market_state")),
        "dominant_symbol": top_symbol,
        "top_symbol_share_percent": round(top_symbol_share, 10),
        "dominant_timeframe": top_tf,
        "top_timeframe_share_percent": round(top_tf_share, 10),
        "dominant_state": top_state,
        "top_state_share_percent": round(top_state_share, 10),
        "quality_distribution_created": True,
        "quality_score_bands_created": True,
        "quality_gates_created": True,
        "quality_findings_created": True,
        "threshold_changed": False,
        "score_weights_changed": False,
        "critical_gate_fail_count": critical_fail_count,
        "high_gate_fail_count": high_fail_count,
        "warning_count": warning_count,
        "expanded_candidate_quality_review_passed": ready,
        "review_only_not_runtime_activation": True,
        "runtime_publish_allowed": False,
        "config_write_allowed": False,
        "no_execution_preserved": True,
        "risk_final_authority": True,
        **NO_EXECUTION_FLAGS,
        "next_rule_outcome_attribution_review_required": ready,
        "next_candidate_source_repair_required": not ready,
        "next_paperbroker_shadow_review_allowed": False,
        "blocker_summary": sorted(set(blockers)),
    }

    _write_json(output_dir / "expanded_candidate_quality_review_report.json", report)

    if progress:
        for key in [
            "expanded_candidate_quality_review_status",
            "expanded_candidate_quality_review_decision",
            "version",
            "source_feasibility_decision",
            "candidate_count",
            "candidate_score_avg",
            "candidate_score_std",
            "candidate_score_range",
            "threshold_pass_candidate_count",
            "threshold_pass_candidate_share_percent",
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
            "critical_gate_fail_count",
            "high_gate_fail_count",
            "warning_count",
            "expanded_candidate_quality_review_passed",
            "runtime_publish_allowed",
            "config_write_allowed",
            "no_execution_preserved",
            "risk_final_authority",
            "next_rule_outcome_attribution_review_required",
            "next_candidate_source_repair_required",
            "next_paperbroker_shadow_review_allowed",
            "blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")

    return report


def run_default_expanded_candidate_quality_review(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_expanded_candidate_quality_review(output_dir=output_dir, overwrite=overwrite, progress=progress)


def main() -> None:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--feasibility-dir", default=str(DEFAULT_FEASIBILITY_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--minimum-candidate-count", type=int, default=int(DEFAULT_CONFIG["minimum_candidate_count"]))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()

    run_expanded_candidate_quality_review(
        feasibility_dir=Path(args.feasibility_dir),
        output_dir=Path(args.output_dir),
        overwrite=args.overwrite,
        progress=args.progress,
        config={"minimum_candidate_count": args.minimum_candidate_count},
    )


if __name__ == "__main__":
    main()
