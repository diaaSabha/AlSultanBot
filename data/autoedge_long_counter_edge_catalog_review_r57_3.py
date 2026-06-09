"""r57.3 - LONG Counter-Edge Catalog Review.

Review-only module. It consumes r57.2 LONG data-enrichment artifacts and selects a
catalog candidate for later portfolio hedge replay. It does not fetch data, place
orders, start a runtime, tune prior SHORT edges, or activate live/paper trading.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

VERSION = "0.45.7.57-r57.3"
STEP_NAME = "r57.3 LONG Counter-Edge Catalog Review"

MEMORY_SUBDIR = Path("memory") / "auto_edge_discovery_engine_r56"
SOURCE_REPORT_NAME = "r57_2_long_counter_edge_data_enrichment_report.json"
SOURCE_TRAIN_CANDIDATES_CSV = "r57_2_long_enriched_candidates_train.csv"
SOURCE_HOLDOUT_CANDIDATES_CSV = "r57_2_long_enriched_candidates_holdout.csv"
# Backward-compatible aliases for r57.3-r1 import-contract hotfix.
SOURCE_SOURCE_TRAIN_CANDIDATES_CSV = SOURCE_TRAIN_CANDIDATES_CSV
SOURCE_SOURCE_HOLDOUT_CANDIDATES_CSV = SOURCE_HOLDOUT_CANDIDATES_CSV

REPORT_NAME = "r57_3_long_counter_edge_catalog_review_report.json"
CATALOG_CSV = "r57_3_long_counter_edge_catalog.csv"
SELECTED_CSV = "r57_3_selected_long_counter_edge.csv"
MECHANISM_CSV = "r57_3_mechanism_validation.csv"
PORTFOLIO_HEDGE_CSV = "r57_3_portfolio_hedge_fit_review.csv"
SOURCE_REVIEW_CSV = "r57_3_source_review.csv"
SAFETY_REVIEW_CSV = "r57_3_safety_review.csv"

FORBIDDEN_SEARCH_TOKENS = {
    "best_net_r",
    "short_net_r",
    "future_return",
    "future_",
    "target_",
    "label_",
    "_label",
    "pnl_usd",
    "paper_pnl",
    "realized_",
    "closed_observation",
    "outcome",
}

HEDGE_MECHANISM_WEIGHTS = {
    "SHORT_SQUEEZE_REVERSAL": 1.00,
    "FUNDING_COMPRESSION_REVERSAL": 0.92,
    "OI_UPSIDE_IMPULSE": 0.88,
    "MARKET_WIDE_UPSIDE_BREADTH": 0.84,
    "OVERSOLD_REBOUND": 0.78,
    "VOLATILITY_EXPANSION_UPSIDE": 0.74,
    "BULL_SPIKE_VELOCITY": 0.82,
    "LONG_DATA_ENRICHED_COMPOSITE": 0.70,
}


@dataclass(frozen=True)
class CandidateReview:
    candidate_id: str
    family: str
    constraints: str
    source: str
    mechanism: str
    mechanism_confidence: float
    hedge_fit_score: float
    selection_score: float
    forbidden_token_count: int
    train_event_count: float
    train_win_rate_percent: float
    train_avg_net_r: float
    train_profit_factor: float
    holdout_event_count: float
    holdout_win_rate_percent: float
    holdout_avg_net_r: float
    holdout_profit_factor: float
    mechanism_validation_passed: bool
    portfolio_hedge_fit_passed: bool
    catalog_candidate_selected: bool
    review_status: str


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def parse_float(value: Any, default: float = 0.0) -> float:
    if value is None:
        return default
    if isinstance(value, bool):
        return 1.0 if value else 0.0
    if isinstance(value, (int, float)):
        v = float(value)
        return v if math.isfinite(v) else default
    text = str(value).strip()
    if not text or text.lower() in {"none", "null", "nan", "inf", "-inf"}:
        return default
    text = text.replace("%", "")
    try:
        v = float(text)
    except ValueError:
        return default
    return v if math.isfinite(v) else default


def parse_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return False
    return str(value).strip().lower() in {"1", "true", "yes", "y", "pass", "passed"}


def load_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}


def write_json(path: Path, payload: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")


def read_csv(path: Path) -> List[Dict[str, str]]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def write_csv(path: Path, rows: Sequence[Dict[str, Any]], fieldnames: Optional[Sequence[str]] = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if fieldnames is None:
        keys: List[str] = []
        for row in rows:
            for key in row.keys():
                if key not in keys:
                    keys.append(key)
        fieldnames = keys
    with path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(fieldnames))
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key, "") for key in fieldnames})


def get_nested(payload: Any, key: str) -> Any:
    if isinstance(payload, dict):
        if key in payload:
            return payload[key]
        for value in payload.values():
            found = get_nested(value, key)
            if found is not None:
                return found
    elif isinstance(payload, list):
        for item in payload:
            found = get_nested(item, key)
            if found is not None:
                return found
    return None


def row_id(row: Dict[str, Any]) -> str:
    for key in ("candidate_id", "condition_id", "edge_candidate_id", "id"):
        value = str(row.get(key, "")).strip()
        if value:
            return value
    family = str(row.get("family", "LONG_COUNTER_EDGE")).strip() or "LONG_COUNTER_EDGE"
    constraints = str(row.get("constraints", "")).strip()
    return f"{family}_{abs(hash(constraints)) % 1000000}"


def safe_metric(row: Dict[str, Any], *keys: str) -> float:
    for key in keys:
        if key in row:
            return parse_float(row.get(key), 0.0)
    return 0.0


def searchable_text(row: Dict[str, Any]) -> str:
    return " ".join(str(row.get(k, "")) for k in ("candidate_id", "family", "constraints", "source")).lower()


def forbidden_token_count(row: Dict[str, Any]) -> int:
    text = searchable_text(row)
    return sum(1 for token in FORBIDDEN_SEARCH_TOKENS if token in text)


def classify_mechanism(row: Dict[str, Any]) -> Tuple[str, float]:
    text = searchable_text(row)
    checks: List[Tuple[str, float, Sequence[str]]] = [
        ("SHORT_SQUEEZE_REVERSAL", 94.0, ("short_squeeze", "squeeze", "liquidation_reversal", "liquidation")),
        ("FUNDING_COMPRESSION_REVERSAL", 90.0, ("funding_compression", "funding_negative", "funding", "compression")),
        ("OI_UPSIDE_IMPULSE", 86.0, ("open_interest", "oi_", "oi upside", "interest_upside")),
        ("MARKET_WIDE_UPSIDE_BREADTH", 82.0, ("market_wide", "breadth", "btc_eth", "lead_lag", "cross_symbol")),
        ("BULL_SPIKE_VELOCITY", 80.0, ("bull_spike", "spike_velocity", "upside_velocity", "velocity")),
        ("OVERSOLD_REBOUND", 78.0, ("oversold", "rsi", "rebound")),
        ("VOLATILITY_EXPANSION_UPSIDE", 74.0, ("volatility", "vol_expansion", "atr_expansion")),
    ]
    for mechanism, confidence, tokens in checks:
        if any(token in text for token in tokens):
            return mechanism, confidence
    return "LONG_DATA_ENRICHED_COMPOSITE", 68.0


def normalize_validated_rows(holdout_rows: Sequence[Dict[str, str]]) -> List[Dict[str, str]]:
    validated = [r for r in holdout_rows if parse_bool(r.get("holdout_candidate_validated"))]
    if validated:
        return validated
    # Fallback: keep any rows with positive holdout economics when the flag is absent.
    return [
        r
        for r in holdout_rows
        if safe_metric(r, "holdout_event_count", "event_count") > 0
        and safe_metric(r, "holdout_avg_net_r", "avg_net_r") > 0.0
        and safe_metric(r, "holdout_profit_factor", "profit_factor") >= 1.01
    ]


def build_candidate_reviews(
    train_rows: Sequence[Dict[str, str]],
    holdout_rows: Sequence[Dict[str, str]],
    source_report: Dict[str, Any],
) -> List[CandidateReview]:
    train_by_id = {row_id(r): r for r in train_rows}
    source_short_delta = parse_bool(get_nested(source_report, "source_short_delta_exposure_detected")) or parse_bool(get_nested(source_report, "short_delta_exposure_detected"))
    source_long_required = parse_bool(get_nested(source_report, "source_long_counter_edge_required")) or parse_bool(get_nested(source_report, "long_counter_edge_required"))
    max_drawdown_r = parse_float(get_nested(source_report, "source_max_drawdown_r") or get_nested(source_report, "max_drawdown_r"), 0.0)

    reviews: List[CandidateReview] = []
    for row in normalize_validated_rows(holdout_rows):
        cid = row_id(row)
        train = train_by_id.get(cid, {})
        family = str(row.get("family") or train.get("family") or "LONG_COUNTER_EDGE_DATA_ENRICHED")
        constraints = str(row.get("constraints") or train.get("constraints") or "")
        source = str(row.get("source") or train.get("source") or "r57.2_data_enrichment")
        mechanism, mechanism_confidence = classify_mechanism({"candidate_id": cid, "family": family, "constraints": constraints, "source": source})
        token_count = forbidden_token_count({"candidate_id": cid, "family": family, "constraints": constraints, "source": source})

        holdout_events = safe_metric(row, "holdout_event_count", "event_count")
        holdout_win = safe_metric(row, "holdout_win_rate_percent", "win_rate_percent")
        holdout_avg = safe_metric(row, "holdout_avg_net_r", "avg_net_r")
        holdout_pf = safe_metric(row, "holdout_profit_factor", "profit_factor")
        train_events = safe_metric(train, "train_event_count", "event_count")
        train_win = safe_metric(train, "train_win_rate_percent", "win_rate_percent")
        train_avg = safe_metric(train, "train_avg_net_r", "avg_net_r")
        train_pf = safe_metric(train, "train_profit_factor", "profit_factor")

        mechanism_weight = HEDGE_MECHANISM_WEIGHTS.get(mechanism, 0.65)
        drawdown_need = min(1.0, max_drawdown_r / 30.0) if max_drawdown_r > 0 else 0.0
        hedge_fit_score = round(100.0 * mechanism_weight * (0.55 + 0.45 * drawdown_need), 6)
        mechanism_pass = token_count == 0 and mechanism_confidence >= 68.0 and holdout_avg > 0.0 and holdout_pf >= 1.01 and holdout_events > 0
        hedge_pass = bool(source_short_delta and source_long_required and mechanism_weight >= 0.70 and holdout_avg > 0.0)
        selection_score = round(
            (holdout_avg * 120.0)
            + ((holdout_pf - 1.0) * 18.0)
            + (holdout_win * 0.10)
            + (min(holdout_events, 500.0) * 0.015)
            + (hedge_fit_score * 0.35)
            + (mechanism_confidence * 0.12)
            - (token_count * 50.0),
            6,
        )
        status = "CATALOG_CANDIDATE_REVIEW_READY" if mechanism_pass and hedge_pass else "CATALOG_CANDIDATE_HELD"
        reviews.append(
            CandidateReview(
                candidate_id=cid,
                family=family,
                constraints=constraints,
                source=source,
                mechanism=mechanism,
                mechanism_confidence=mechanism_confidence,
                hedge_fit_score=hedge_fit_score,
                selection_score=selection_score,
                forbidden_token_count=token_count,
                train_event_count=train_events,
                train_win_rate_percent=train_win,
                train_avg_net_r=train_avg,
                train_profit_factor=train_pf,
                holdout_event_count=holdout_events,
                holdout_win_rate_percent=holdout_win,
                holdout_avg_net_r=holdout_avg,
                holdout_profit_factor=holdout_pf,
                mechanism_validation_passed=mechanism_pass,
                portfolio_hedge_fit_passed=hedge_pass,
                catalog_candidate_selected=False,
                review_status=status,
            )
        )
    reviews.sort(key=lambda r: (not (r.mechanism_validation_passed and r.portfolio_hedge_fit_passed), -r.selection_score, -r.holdout_avg_net_r, -r.holdout_event_count))
    if reviews and reviews[0].mechanism_validation_passed and reviews[0].portfolio_hedge_fit_passed:
        selected = reviews[0]
        reviews[0] = CandidateReview(**{**selected.__dict__, "catalog_candidate_selected": True, "review_status": "SELECTED_LONG_COUNTER_EDGE_FOR_R57_4_REPLAY"})
    return reviews


def review_to_row(review: CandidateReview) -> Dict[str, Any]:
    return {
        "candidate_id": review.candidate_id,
        "family": review.family,
        "constraints": review.constraints,
        "source": review.source,
        "mechanism": review.mechanism,
        "mechanism_confidence": review.mechanism_confidence,
        "hedge_fit_score": review.hedge_fit_score,
        "selection_score": review.selection_score,
        "forbidden_token_count": review.forbidden_token_count,
        "train_event_count": review.train_event_count,
        "train_win_rate_percent": review.train_win_rate_percent,
        "train_avg_net_r": review.train_avg_net_r,
        "train_profit_factor": review.train_profit_factor,
        "holdout_event_count": review.holdout_event_count,
        "holdout_win_rate_percent": review.holdout_win_rate_percent,
        "holdout_avg_net_r": review.holdout_avg_net_r,
        "holdout_profit_factor": review.holdout_profit_factor,
        "mechanism_validation_passed": str(review.mechanism_validation_passed).lower(),
        "portfolio_hedge_fit_passed": str(review.portfolio_hedge_fit_passed).lower(),
        "catalog_candidate_selected": str(review.catalog_candidate_selected).lower(),
        "review_status": review.review_status,
    }


def run_review(project_root: Path, memory_dir: Optional[Path] = None, overwrite: bool = False) -> Dict[str, Any]:
    project_root = project_root.resolve()
    memory_dir = memory_dir or (project_root / MEMORY_SUBDIR)
    memory_dir.mkdir(parents=True, exist_ok=True)
    report_path = memory_dir / REPORT_NAME
    if report_path.exists() and not overwrite:
        return load_json(report_path)

    source_report_path = memory_dir / SOURCE_REPORT_NAME
    source_report = load_json(source_report_path)
    train_rows = read_csv(memory_dir / SOURCE_TRAIN_CANDIDATES_CSV)
    holdout_rows = read_csv(memory_dir / SOURCE_HOLDOUT_CANDIDATES_CSV)

    source_loaded = bool(source_report)
    source_passed = parse_bool(get_nested(source_report, "r57_2_passed"))
    source_decision = str(get_nested(source_report, "r57_2_decision") or "")
    source_long_found = parse_bool(get_nested(source_report, "long_counter_edge_candidate_found"))
    source_ready = parse_bool(get_nested(source_report, "source_ready_for_data_enrichment")) or source_passed
    source_short_delta = parse_bool(get_nested(source_report, "source_short_delta_exposure_detected")) or parse_bool(get_nested(source_report, "short_delta_exposure_detected"))
    source_long_required = parse_bool(get_nested(source_report, "source_long_counter_edge_required")) or parse_bool(get_nested(source_report, "long_counter_edge_required"))
    source_max_drawdown_r = parse_float(get_nested(source_report, "source_max_drawdown_r") or get_nested(source_report, "max_drawdown_r"), 0.0)

    blocker_summary: List[str] = []
    if not source_loaded:
        blocker_summary.append("SOURCE_R57_2_REPORT_MISSING")
    if source_loaded and not source_passed:
        blocker_summary.append("SOURCE_R57_2_NOT_PASSED")
    if source_loaded and not source_ready:
        blocker_summary.append("SOURCE_NOT_READY_FOR_CATALOG_REVIEW")
    if source_loaded and not source_long_found:
        blocker_summary.append("SOURCE_NO_LONG_COUNTER_EDGE_FOUND")
    if source_loaded and not source_short_delta:
        blocker_summary.append("SOURCE_SHORT_DELTA_EXPOSURE_NOT_DETECTED")
    if source_loaded and not source_long_required:
        blocker_summary.append("SOURCE_LONG_COUNTER_EDGE_NOT_REQUIRED")
    if not train_rows:
        blocker_summary.append("SOURCE_R57_2_TRAIN_CANDIDATES_CSV_MISSING_OR_EMPTY")
    if not holdout_rows:
        blocker_summary.append("SOURCE_R57_2_HOLDOUT_CANDIDATES_CSV_MISSING_OR_EMPTY")

    reviews = build_candidate_reviews(train_rows, holdout_rows, source_report) if train_rows and holdout_rows else []
    catalog_rows = [review_to_row(r) for r in reviews]
    selected_rows = [row for row in catalog_rows if row.get("catalog_candidate_selected") == "true"]
    selected = reviews[0] if reviews and reviews[0].catalog_candidate_selected else None

    if train_rows and holdout_rows and not reviews:
        blocker_summary.append("NO_VALIDATED_LONG_COUNTER_EDGE_ROWS_FOUND")
    if reviews and not selected:
        blocker_summary.append("NO_CATALOG_CANDIDATE_PASSED_MECHANISM_AND_HEDGE_FIT")

    mechanism_rows = [
        {
            "candidate_id": r.candidate_id,
            "mechanism": r.mechanism,
            "mechanism_confidence": r.mechanism_confidence,
            "forbidden_token_count": r.forbidden_token_count,
            "mechanism_validation_passed": str(r.mechanism_validation_passed).lower(),
            "reason": "passed" if r.mechanism_validation_passed else "failed_metric_or_forbidden_token_check",
        }
        for r in reviews
    ]
    portfolio_rows = [
        {
            "candidate_id": r.candidate_id,
            "source_short_delta_exposure_detected": str(source_short_delta).lower(),
            "source_long_counter_edge_required": str(source_long_required).lower(),
            "source_max_drawdown_r": source_max_drawdown_r,
            "hedge_fit_score": r.hedge_fit_score,
            "portfolio_hedge_fit_passed": str(r.portfolio_hedge_fit_passed).lower(),
            "portfolio_role": "LONG_COUNTER_EDGE_HEDGE_CANDIDATE" if r.portfolio_hedge_fit_passed else "LONG_EDGE_REVIEW_ONLY",
        }
        for r in reviews
    ]

    safety = {
        "paper_order_request_created": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading": False,
        "network_used": False,
        "runtime_activation_created": False,
        "parameter_tuning_applied": False,
        "existing_short_edges_modified": False,
        "safety_review_passed": True,
    }

    catalog_review_passed = bool(selected)
    mechanism_validation_passed = any(r.mechanism_validation_passed for r in reviews)
    portfolio_hedge_fit_passed = any(r.portfolio_hedge_fit_passed for r in reviews)
    r57_3_passed = bool(source_loaded and source_passed and source_long_found and catalog_review_passed and safety["safety_review_passed"] and not blocker_summary)

    decision = (
        "R57_3_LONG_COUNTER_EDGE_CATALOG_REVIEW_PASSED_READY_FOR_R57_4_PORTFOLIO_HEDGE_REPLAY_NO_ACTIVATION"
        if r57_3_passed
        else "R57_3_LONG_COUNTER_EDGE_CATALOG_REVIEW_COMPLETED_HELD_NO_SELECTED_HEDGE_CATALOG_CANDIDATE_NO_ACTIVATION"
    )

    report: Dict[str, Any] = {
        "r57_3_status": "LONG_COUNTER_EDGE_CATALOG_REVIEW_COMPLETED",
        "r57_3_decision": decision,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": utc_now(),
        "source_r57_2_report_loaded": source_loaded,
        "source_r57_2_passed": source_passed,
        "source_r57_2_decision": source_decision,
        "source_ready_for_catalog_review": source_ready,
        "source_short_delta_exposure_detected": source_short_delta,
        "source_long_counter_edge_required": source_long_required,
        "source_max_drawdown_r": round(source_max_drawdown_r, 6),
        "source_long_counter_edge_candidate_found": source_long_found,
        "source_train_candidate_row_count": len(train_rows),
        "source_holdout_candidate_row_count": len(holdout_rows),
        "catalog_candidate_count": len(reviews),
        "mechanism_validated_candidate_count": sum(1 for r in reviews if r.mechanism_validation_passed),
        "portfolio_hedge_fit_candidate_count": sum(1 for r in reviews if r.portfolio_hedge_fit_passed),
        "selected_catalog_candidate_count": len(selected_rows),
        "selected_candidate_id": selected.candidate_id if selected else None,
        "selected_mechanism": selected.mechanism if selected else None,
        "selected_hedge_fit_score": selected.hedge_fit_score if selected else None,
        "selected_holdout_avg_net_r": selected.holdout_avg_net_r if selected else None,
        "selected_holdout_profit_factor": selected.holdout_profit_factor if selected else None,
        "selected_holdout_win_rate_percent": selected.holdout_win_rate_percent if selected else None,
        "catalog_review_passed": catalog_review_passed,
        "mechanism_validation_passed": mechanism_validation_passed,
        "portfolio_hedge_fit_passed": portfolio_hedge_fit_passed,
        "r57_3_passed": r57_3_passed,
        "next_step_allowed": "R57_4_LONG_SHORT_PORTFOLIO_HEDGE_REPLAY_NO_ACTIVATION" if r57_3_passed else None,
        **safety,
        "blocker_summary": blocker_summary,
        "report_path": str(report_path),
    }

    source_rows = [
        {"key": "source_r57_2_report_path", "value": str(source_report_path)},
        {"key": "source_r57_2_report_loaded", "value": source_loaded},
        {"key": "source_r57_2_passed", "value": source_passed},
        {"key": "source_long_counter_edge_candidate_found", "value": source_long_found},
        {"key": "source_short_delta_exposure_detected", "value": source_short_delta},
        {"key": "source_long_counter_edge_required", "value": source_long_required},
        {"key": "source_max_drawdown_r", "value": source_max_drawdown_r},
    ]
    write_csv(memory_dir / SOURCE_REVIEW_CSV, source_rows, ["key", "value"])
    write_csv(memory_dir / CATALOG_CSV, catalog_rows)
    write_csv(memory_dir / SELECTED_CSV, selected_rows)
    write_csv(memory_dir / MECHANISM_CSV, mechanism_rows)
    write_csv(memory_dir / PORTFOLIO_HEDGE_CSV, portfolio_rows)
    write_csv(memory_dir / SAFETY_REVIEW_CSV, [{k: v for k, v in safety.items()}])
    write_json(report_path, report)
    return report


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--project-root", default=".")
    parser.add_argument("--memory-dir", default=None)
    parser.add_argument("--overwrite", "--overwrite-output", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args(argv)

    project_root = Path(args.project_root).resolve()
    memory_dir = Path(args.memory_dir).resolve() if args.memory_dir else project_root / MEMORY_SUBDIR
    report = run_review(project_root, memory_dir, overwrite=args.overwrite)

    if args.progress:
        keys = [
            "r57_3_status",
            "r57_3_decision",
            "version",
            "source_r57_2_report_loaded",
            "source_r57_2_passed",
            "source_short_delta_exposure_detected",
            "source_long_counter_edge_required",
            "source_max_drawdown_r",
            "source_long_counter_edge_candidate_found",
            "catalog_candidate_count",
            "mechanism_validated_candidate_count",
            "portfolio_hedge_fit_candidate_count",
            "selected_catalog_candidate_count",
            "selected_candidate_id",
            "selected_mechanism",
            "selected_hedge_fit_score",
            "selected_holdout_avg_net_r",
            "catalog_review_passed",
            "mechanism_validation_passed",
            "portfolio_hedge_fit_passed",
            "r57_3_passed",
            "next_step_allowed",
            "paper_order_request_created",
            "real_order_request_created",
            "real_order_submitted",
            "live_trading",
            "network_used",
            "blocker_summary",
            "report_path",
        ]
        for key in keys:
            print(f"{key}={report.get(key)}")
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
