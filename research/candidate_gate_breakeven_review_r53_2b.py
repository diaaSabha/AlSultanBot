"""
AlSultanBot r53.2B - Candidate Gate Breakeven Review / No Activation.

Purpose:
    Review the six r53.2 train-only candidate rows before declaring the OHLCV-only
    path exhausted. r53.2 used a fixed train win-rate gate of 50.6%. After r53.0
    measured lower 1h cost geometry, the review checks whether any candidate was
    rejected only because it lives between the dynamic breakeven review threshold
    and the old fixed gate.

Scope:
    - Reads r53.2 candidate CSV/report and r53.0 cost report.
    - No network calls.
    - No HOLDOUT / OOS metrics.
    - No parameter publication, paper start, or order creation.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, List, Sequence, Tuple
import argparse
import csv
import json
import math

VERSION = "0.45.7.53-r53.2B"
STEP_NAME = "Candidate Gate Breakeven Review / No Activation"
DEFAULT_R53_2_SOURCE_DIR = "memory/fixed_signal_candidate_construction_r53_2"
DEFAULT_R53_0_SOURCE_DIR = "memory/label_first_signal_quality_rebuild_r53_0"
DEFAULT_OUTPUT_DIR = "memory/candidate_gate_breakeven_review_r53_2b"

FIXED_R53_2_WIN_RATE_GATE = 0.506
# Review reference from r53.0 1h cost geometry: median cost_r ~= 0.254R.
# This is a diagnostic review threshold, not an activation threshold.
DEFAULT_DYNAMIC_BREAKEVEN_REVIEW_GATE = 0.482
BREAKEVEN_REVIEW_BUFFER = 0.003
MIN_CANDIDATE_TRAIN_SAMPLES = 500

FORBIDDEN_BOUNDARIES: Dict[str, Any] = {
    "gate_review_only": True,
    "train_only_review": True,
    "holdout_metrics_calculated": False,
    "oos_validation_used": False,
    "walk_forward_validation_used": False,
    "parameter_tuning_on_oos": False,
    "public_network_requests_executed": False,
    "network_used": False,
    "requested_interval": "1h",
    "information_bars_used": False,
    "price_extension_signal_used": False,
    "r50_r51_signal_used": False,
    "runtime_candidate_activated": False,
    "edge_evidence_approved_for_activation": False,
    "paper_start_allowed": False,
    "runtime_parameters_published": False,
    "real_credentials_loaded": False,
    "api_key_required": False,
    "api_key_used": False,
    "private_endpoint_used": False,
    "signed_request_used": False,
    "account_endpoint_used": False,
    "order_endpoint_used": False,
    "withdrawal_endpoint_used": False,
    "paper_order_created": False,
    "real_order_created": False,
    "paper_trading_started": False,
    "live_trading": False,
}


@dataclass(frozen=True)
class GateReviewCandidateRow:
    candidate_id: str
    candidate_family: str
    train_sample_count: int
    train_win_rate: float
    train_average_net_r: float
    train_profit_factor_net: float
    train_average_cost_r: float
    train_symbol_count: int
    train_top_symbol_share: float
    original_oos_review_eligible: bool
    original_blocker_summary: str
    fixed_gate_win_rate: float
    dynamic_breakeven_review_gate: float
    above_dynamic_breakeven_gate: bool
    below_fixed_gate: bool
    between_dynamic_and_fixed_gate: bool
    net_edge_positive: bool
    pf_above_one: bool
    gate_recalibration_review_required: bool
    diagnostic_interpretation: str


@dataclass(frozen=True)
class R53_2B_Report:
    r53_2b_status: str
    r53_2b_decision: str
    version: str
    step_name: str
    source_r53_2_report_loaded: bool
    source_r53_2_decision: str
    source_r53_2_candidate_rows_loaded: bool
    source_r53_2_candidate_row_count: int
    source_r53_0_report_loaded: bool
    source_r53_0_median_cost_r_estimate: float
    fixed_r53_2_win_rate_gate: float
    dynamic_breakeven_review_gate: float
    breakeven_review_buffer: float
    max_candidate_train_win_rate: float
    best_candidate_id_by_win_rate: str
    candidates_between_dynamic_and_fixed_gate_count: int
    candidates_above_dynamic_gate_count: int
    candidates_above_dynamic_with_positive_net_count: int
    candidates_below_dynamic_gate_count: int
    gate_recalibration_required: bool
    ohlcv_ceiling_confirmed_by_r53_2_candidates: bool
    review_contract_passed: bool
    next_step_allowed: str
    blocker_summary: List[str]
    warning_summary: List[str]
    output_dir: str
    report_path: str
    candidate_review_path: str
    gate_review_only: bool
    train_only_review: bool
    holdout_metrics_calculated: bool
    oos_validation_used: bool
    walk_forward_validation_used: bool
    parameter_tuning_on_oos: bool
    runtime_candidate_activated: bool
    edge_evidence_approved_for_activation: bool
    paper_start_allowed: bool
    runtime_parameters_published: bool
    real_order_created: bool
    public_network_requests_executed: bool
    network_used: bool
    requested_interval: str
    information_bars_used: bool
    price_extension_signal_used: bool
    r50_r51_signal_used: bool
    real_credentials_loaded: bool
    api_key_required: bool
    api_key_used: bool
    private_endpoint_used: bool
    signed_request_used: bool
    account_endpoint_used: bool
    order_endpoint_used: bool
    withdrawal_endpoint_used: bool
    paper_order_created: bool
    paper_trading_started: bool
    live_trading: bool


def _round(value: Any, digits: int = 8) -> float:
    try:
        v = float(value)
        if math.isnan(v) or math.isinf(v):
            return 0.0
        return round(v, digits)
    except Exception:
        return 0.0


def _safe_int(value: Any, default: int = 0) -> int:
    try:
        return int(float(value))
    except Exception:
        return default


def _boolish(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"true", "1", "yes", "y"}


def _load_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def load_r53_2_report(source_dir: str | Path = DEFAULT_R53_2_SOURCE_DIR) -> Dict[str, Any]:
    return _load_json(Path(source_dir) / "r53_2_fixed_signal_candidate_construction_report.json")


def load_r53_0_report(source_dir: str | Path = DEFAULT_R53_0_SOURCE_DIR) -> Dict[str, Any]:
    return _load_json(Path(source_dir) / "r53_0_label_first_signal_quality_rebuild_report.json")


def load_r53_2_candidate_rows(source_dir: str | Path = DEFAULT_R53_2_SOURCE_DIR) -> List[Dict[str, str]]:
    path = Path(source_dir) / "r53_2_fixed_signal_candidates.csv"
    if not path.exists():
        return []
    with path.open("r", newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def _review_candidate_row(row: Dict[str, str], dynamic_gate: float) -> GateReviewCandidateRow:
    win_rate = _round(row.get("train_win_rate"), 10)
    avg_net = _round(row.get("train_average_net_r"), 10)
    pf = _round(row.get("train_profit_factor_net"), 10)
    n = _safe_int(row.get("train_sample_count"))
    above_dynamic = win_rate >= dynamic_gate
    below_fixed = win_rate < FIXED_R53_2_WIN_RATE_GATE
    between = above_dynamic and below_fixed
    net_pos = avg_net > 0.0
    pf_ok = pf >= 1.0
    gate_recal = bool(between and n >= MIN_CANDIDATE_TRAIN_SAMPLES)
    if gate_recal and net_pos and pf_ok:
        interp = "CANDIDATE_IN_DYNAMIC_BREAKEVEN_BAND_WITH_POSITIVE_NET_REVIEW_GATE_RECALIBRATION_REQUIRED"
    elif gate_recal:
        interp = "CANDIDATE_IN_DYNAMIC_BREAKEVEN_BAND_BUT_NET_OR_PF_STILL_WEAK_REVIEW_REQUIRED"
    elif above_dynamic:
        interp = "CANDIDATE_ABOVE_DYNAMIC_GATE_NOT_BLOCKED_BY_FIXED_WIN_RATE_ONLY"
    else:
        interp = "CANDIDATE_BELOW_DYNAMIC_BREAKEVEN_REVIEW_GATE"
    return GateReviewCandidateRow(
        candidate_id=row.get("candidate_id", "UNKNOWN"),
        candidate_family=row.get("candidate_family", "UNKNOWN"),
        train_sample_count=n,
        train_win_rate=_round(win_rate, 8),
        train_average_net_r=_round(avg_net, 8),
        train_profit_factor_net=_round(pf, 8),
        train_average_cost_r=_round(row.get("train_average_cost_r"), 8),
        train_symbol_count=_safe_int(row.get("train_symbol_count")),
        train_top_symbol_share=_round(row.get("train_top_symbol_share"), 8),
        original_oos_review_eligible=_boolish(row.get("oos_review_eligible")),
        original_blocker_summary=row.get("blocker_summary", ""),
        fixed_gate_win_rate=FIXED_R53_2_WIN_RATE_GATE,
        dynamic_breakeven_review_gate=_round(dynamic_gate, 8),
        above_dynamic_breakeven_gate=above_dynamic,
        below_fixed_gate=below_fixed,
        between_dynamic_and_fixed_gate=between,
        net_edge_positive=net_pos,
        pf_above_one=pf_ok,
        gate_recalibration_review_required=gate_recal,
        diagnostic_interpretation=interp,
    )


def _write_dataclass_csv(path: Path, rows: Sequence[Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    first = asdict(rows[0])
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(first.keys()))
        writer.writeheader()
        for row in rows:
            writer.writerow(asdict(row))


def run_candidate_gate_breakeven_review(
    r53_2_source_dir: str | Path = DEFAULT_R53_2_SOURCE_DIR,
    r53_0_source_dir: str | Path = DEFAULT_R53_0_SOURCE_DIR,
    output_dir: str | Path = DEFAULT_OUTPUT_DIR,
    overwrite_output: bool = False,
    progress: bool = False,
    dynamic_breakeven_review_gate: float = DEFAULT_DYNAMIC_BREAKEVEN_REVIEW_GATE,
) -> Dict[str, Any]:
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    report_path = out / "r53_2b_candidate_gate_breakeven_review_report.json"
    review_path = out / "r53_2b_candidate_gate_breakeven_review.csv"
    if report_path.exists() and not overwrite_output:
        return json.loads(report_path.read_text(encoding="utf-8"))

    r53_2_report = load_r53_2_report(r53_2_source_dir)
    r53_0_report = load_r53_0_report(r53_0_source_dir)
    candidate_rows = load_r53_2_candidate_rows(r53_2_source_dir)
    reviews = [_review_candidate_row(row, dynamic_breakeven_review_gate) for row in candidate_rows]
    reviews = sorted(reviews, key=lambda r: (-r.train_win_rate, -r.train_average_net_r, r.candidate_id))

    blockers: List[str] = []
    warnings: List[str] = []
    if not r53_2_report:
        blockers.append("SOURCE_R53_2_REPORT_NOT_LOADED")
    if not candidate_rows:
        blockers.append("SOURCE_R53_2_CANDIDATE_ROWS_NOT_LOADED")
    if r53_2_report and r53_2_report.get("version") != "0.45.7.53-r53.2":
        blockers.append("SOURCE_R53_2_VERSION_MISMATCH")
    if r53_2_report and r53_2_report.get("holdout_metrics_calculated") is not False:
        blockers.append("SOURCE_R53_2_HOLDOUT_METRICS_WERE_CALCULATED")
    if not r53_0_report:
        warnings.append("SOURCE_R53_0_REPORT_NOT_LOADED_COST_REFERENCE_DEFAULT_USED")

    median_cost = _round(r53_0_report.get("median_cost_r_estimate", 0.0), 8) if r53_0_report else 0.0
    if median_cost and not (0.20 <= median_cost <= 0.35):
        warnings.append("R53_0_MEDIAN_COST_R_OUTSIDE_EXPECTED_REVIEW_RANGE")

    between_count = sum(1 for r in reviews if r.between_dynamic_and_fixed_gate)
    above_dynamic_count = sum(1 for r in reviews if r.above_dynamic_breakeven_gate)
    below_dynamic_count = sum(1 for r in reviews if not r.above_dynamic_breakeven_gate)
    above_dynamic_positive_net_count = sum(1 for r in reviews if r.above_dynamic_breakeven_gate and r.net_edge_positive and r.pf_above_one)
    max_win = max((r.train_win_rate for r in reviews), default=0.0)
    best_id = reviews[0].candidate_id if reviews else ""
    gate_recalibration_required = between_count > 0
    ohlcv_ceiling_confirmed = bool(reviews and above_dynamic_count == 0)

    if blockers:
        decision = "CANDIDATE_GATE_BREAKEVEN_REVIEW_BLOCKED_SOURCE_MISSING_NO_ACTIVATION"
        next_step = "R53_2_SOURCE_REPAIR_REQUIRED_NO_ACTIVATION"
    elif gate_recalibration_required:
        decision = "CANDIDATE_GATE_BREAKEVEN_REVIEW_FOUND_DYNAMIC_GATE_BAND_CANDIDATE_NO_ACTIVATION"
        next_step = "R53_2C_DYNAMIC_BREAKEVEN_GATE_RECALIBRATION_NO_ACTIVATION"
    elif ohlcv_ceiling_confirmed:
        decision = "CANDIDATE_GATE_BREAKEVEN_REVIEW_CONFIRMED_ALL_CANDIDATES_BELOW_DYNAMIC_GATE_NO_ACTIVATION"
        next_step = "R54_0_PUBLIC_DERIVATIVES_FEATURE_EXPANSION_NO_ACTIVATION"
    else:
        decision = "CANDIDATE_GATE_BREAKEVEN_REVIEW_NO_FIXED_GATE_ERROR_DETECTED_NO_ACTIVATION"
        next_step = "R53_2A_SIGNAL_FEATURE_REBUILD_TRAIN_ONLY_REPAIR_NO_ACTIVATION"

    if progress:
        print(f"r53_2b_progress=candidate_rows_loaded:{len(candidate_rows)}")
        print(f"r53_2b_progress=max_candidate_train_win_rate:{_round(max_win, 8)}")
        print(f"r53_2b_progress=candidates_between_dynamic_and_fixed_gate:{between_count}")

    report = R53_2B_Report(
        r53_2b_status="CANDIDATE_GATE_BREAKEVEN_REVIEW_COMPLETED" if not blockers else "CANDIDATE_GATE_BREAKEVEN_REVIEW_BLOCKED",
        r53_2b_decision=decision,
        version=VERSION,
        step_name=STEP_NAME,
        source_r53_2_report_loaded=bool(r53_2_report),
        source_r53_2_decision=str(r53_2_report.get("r53_2_decision", "")) if r53_2_report else "",
        source_r53_2_candidate_rows_loaded=bool(candidate_rows),
        source_r53_2_candidate_row_count=len(candidate_rows),
        source_r53_0_report_loaded=bool(r53_0_report),
        source_r53_0_median_cost_r_estimate=median_cost,
        fixed_r53_2_win_rate_gate=FIXED_R53_2_WIN_RATE_GATE,
        dynamic_breakeven_review_gate=_round(dynamic_breakeven_review_gate, 8),
        breakeven_review_buffer=BREAKEVEN_REVIEW_BUFFER,
        max_candidate_train_win_rate=_round(max_win, 8),
        best_candidate_id_by_win_rate=best_id,
        candidates_between_dynamic_and_fixed_gate_count=between_count,
        candidates_above_dynamic_gate_count=above_dynamic_count,
        candidates_above_dynamic_with_positive_net_count=above_dynamic_positive_net_count,
        candidates_below_dynamic_gate_count=below_dynamic_count,
        gate_recalibration_required=gate_recalibration_required,
        ohlcv_ceiling_confirmed_by_r53_2_candidates=ohlcv_ceiling_confirmed,
        review_contract_passed=not blockers,
        next_step_allowed=next_step,
        blocker_summary=blockers,
        warning_summary=warnings,
        output_dir=str(out),
        report_path=str(report_path),
        candidate_review_path=str(review_path),
        **FORBIDDEN_BOUNDARIES,
    )
    _write_dataclass_csv(review_path, reviews)
    report_path.write_text(json.dumps(asdict(report), indent=2, sort_keys=True), encoding="utf-8")
    return asdict(report)


def main(argv: Sequence[str] | None = None) -> Dict[str, Any]:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--r53-2-source-dir", default=DEFAULT_R53_2_SOURCE_DIR)
    parser.add_argument("--r53-0-source-dir", default=DEFAULT_R53_0_SOURCE_DIR)
    parser.add_argument("--output-dir", default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--overwrite-output", action="store_true")
    parser.add_argument("--progress", action="store_true")
    parser.add_argument("--dynamic-breakeven-review-gate", type=float, default=DEFAULT_DYNAMIC_BREAKEVEN_REVIEW_GATE)
    args = parser.parse_args(argv)
    report = run_candidate_gate_breakeven_review(
        r53_2_source_dir=args.r53_2_source_dir,
        r53_0_source_dir=args.r53_0_source_dir,
        output_dir=args.output_dir,
        overwrite_output=args.overwrite_output,
        progress=args.progress,
        dynamic_breakeven_review_gate=args.dynamic_breakeven_review_gate,
    )
    print(f"r53_2b_status={report['r53_2b_status']}")
    print(f"r53_2b_decision={report['r53_2b_decision']}")
    print(f"version={report['version']}")
    print(f"source_r53_2_candidate_row_count={report['source_r53_2_candidate_row_count']}")
    print(f"source_r53_0_median_cost_r_estimate={report['source_r53_0_median_cost_r_estimate']}")
    print(f"fixed_r53_2_win_rate_gate={report['fixed_r53_2_win_rate_gate']}")
    print(f"dynamic_breakeven_review_gate={report['dynamic_breakeven_review_gate']}")
    print(f"max_candidate_train_win_rate={report['max_candidate_train_win_rate']}")
    print(f"best_candidate_id_by_win_rate={report['best_candidate_id_by_win_rate']}")
    print(f"candidates_between_dynamic_and_fixed_gate_count={report['candidates_between_dynamic_and_fixed_gate_count']}")
    print(f"candidates_above_dynamic_gate_count={report['candidates_above_dynamic_gate_count']}")
    print(f"gate_recalibration_required={report['gate_recalibration_required']}")
    print(f"ohlcv_ceiling_confirmed_by_r53_2_candidates={report['ohlcv_ceiling_confirmed_by_r53_2_candidates']}")
    print(f"next_step_allowed={report['next_step_allowed']}")
    print(f"paper_start_allowed={report['paper_start_allowed']}")
    print(f"real_order_created={report['real_order_created']}")
    print(f"runtime_parameters_published={report['runtime_parameters_published']}")
    print(f"blocker_summary={report['blocker_summary']}")
    print("--- CANDIDATE WIN RATE REVIEW ---")
    review_path = Path(report["candidate_review_path"])
    if review_path.exists() and review_path.stat().st_size > 0:
        with review_path.open("r", newline="", encoding="utf-8") as fh:
            for row in csv.DictReader(fh):
                print(
                    f"{row['candidate_id']}: win_rate={row['train_win_rate']} "
                    f"avg_net={row['train_average_net_r']} pf={row['train_profit_factor_net']} "
                    f"avg_cost={row['train_average_cost_r']} between_dynamic_and_fixed={row['between_dynamic_and_fixed_gate']} "
                    f"interpretation={row['diagnostic_interpretation']}"
                )
    return report


if __name__ == "__main__":
    main()
