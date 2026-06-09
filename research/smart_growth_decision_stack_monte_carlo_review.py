"""Step r10.4 — Decision Stack Monte Carlo / Noise Robustness Review.

Real Data Only / Virtual Trader Only / No Paper Execution / No Orders.

This module reviews robustness of the Smart Growth Decision Stack under
small deterministic noise perturbations. It reads local review outputs only and
never creates paper orders, real orders, private endpoint calls, or live-trading
state.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import random
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

VERSION = "0.45.6.15-r10.4"
STEP_NAME = "Decision Stack Monte Carlo / Noise Robustness Review"

COMPLETED_STATUS = "DECISION_STACK_MONTE_CARLO_REVIEW_COMPLETED"
READY_DECISION = "DECISION_STACK_MONTE_CARLO_REVIEW_READY_FOR_RISK_CAPITAL_LAYER"
HELD_DECISION = "DECISION_STACK_MONTE_CARLO_REVIEW_HELD_FOR_DECISION_STACK_REMEDIATION"

DEFAULT_SOURCE_DIR = Path("memory/smart_growth_orchestrator_virtual_trader_review")
DEFAULT_WALK_FORWARD_DIR = Path("memory/smart_growth_decision_stack_walk_forward_review")
DEFAULT_OUTPUT_DIR = Path("memory/smart_growth_decision_stack_monte_carlo_review")

OUTPUT_REPORT = "decision_stack_monte_carlo_review_report.json"
OUTPUT_RUNS = "decision_stack_monte_carlo_runs.csv"
OUTPUT_DECISIONS = "decision_stack_monte_carlo_decision_samples.csv"

MIN_MONTE_CARLO_RUN_COUNT = 64
DEFAULT_MONTE_CARLO_RUN_COUNT = 64
MAX_ACCEPTABLE_DECISION_FLIP_PERCENT = 35.0
MIN_ACCEPTABLE_MONTE_CARLO_PASS_SHARE_PERCENT = 80.0
MIN_CANDIDATE_SURVIVAL_RATE_PERCENT = 50.0
MAX_ACCEPTABLE_AVERAGE_DEGRADATION_PERCENT = 35.0
MAX_ACCEPTABLE_MAX_DEGRADATION_PERCENT = 80.0

PAPER_CANDIDATE_ACTIONS = {"PAPER_TRADE_CANDIDATE", "PAPER_CANDIDATE", "TRADE_CANDIDATE"}
WATCH_ACTIONS = {"WATCH", "WATCH_REVIEW", "WATCH_ONLY"}
SKIP_PREFIXES = ("SKIP", "BLOCK", "REJECT")

SCORE_COLUMNS = [
    "stack_score",
    "decision_stack_score",
    "composite_score",
    "opportunity_score",
    "rso_score",
    "mfe_mae_score",
]
DECISION_COLUMNS = ["decision", "decision_action", "orchestrator_decision", "review_action"]
SYMBOL_COLUMNS = ["symbol", "asset", "pair"]
TIMEFRAME_COLUMNS = ["timeframe", "tf", "interval"]
REASON_COLUMNS = ["blocked_reason", "block_reason", "decision_reason", "reason"]

FORBIDDEN_RUNTIME_TOKENS = [
    "requests" + ".",
    "httpx" + ".",
    "Client" + "(",
    "AsyncClient" + "(",
    "futures" + "_create",
    "margin" + "_create",
    "new" + "_order",
    "submit" + "_order",
    "send" + "_order",
    "place" + "_order",
]

POST_TRADE_COLUMN_TOKENS = [
    "future",
    "label",
    "target",
    "realized",
    "actual",
    "pnl",
    "profit",
    "loss",
    "outcome",
    "win",
    "mfe",
    "mae",
]


@dataclass(frozen=True)
class DecisionRecord:
    row_id: int
    symbol: str
    timeframe: str
    decision: str
    score: float
    reason: str


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None:
            return default
        out = float(value)
        if not math.isfinite(out):
            return default
        return out
    except Exception:
        return default


def _read_json(path: Path) -> Dict[str, Any]:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _write_json(path: Path, payload: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")


def _find_first_existing(directory: Path, names: Sequence[str]) -> Optional[Path]:
    for name in names:
        path = directory / name
        if path.exists():
            return path
    return None


def _first_present(row: Dict[str, Any], candidates: Sequence[str], default: Any = None) -> Any:
    lower_to_key = {str(k).lower(): k for k in row.keys()}
    for candidate in candidates:
        key = lower_to_key.get(candidate.lower())
        if key is not None:
            value = row.get(key)
            if value not in (None, ""):
                return value
    return default


def _read_csv_records(path: Optional[Path]) -> List[Dict[str, Any]]:
    if path is None or not path.exists():
        return []
    try:
        with path.open("r", encoding="utf-8-sig", newline="") as handle:
            return list(csv.DictReader(handle))
    except Exception:
        return []


def _discover_decision_records(source_dir: Path) -> Tuple[Optional[Path], List[DecisionRecord]]:
    candidates = [
        "smart_growth_orchestrator_decisions.csv",
        "smart_growth_virtual_trader_decisions.csv",
        "decision_stack_decisions.csv",
        "orchestrator_decisions.csv",
    ]
    path = _find_first_existing(source_dir, candidates)
    if path is None:
        csvs = sorted(source_dir.glob("*.csv"), key=lambda p: p.stat().st_size if p.exists() else 0, reverse=True)
        for candidate in csvs:
            rows = _read_csv_records(candidate)
            if rows and any(_first_present(r, DECISION_COLUMNS) is not None for r in rows[:25]):
                path = candidate
                break
    rows = _read_csv_records(path)
    records: List[DecisionRecord] = []
    for idx, row in enumerate(rows):
        decision = str(_first_present(row, DECISION_COLUMNS, "WATCH")).upper()
        score = _safe_float(_first_present(row, SCORE_COLUMNS, 0.0), 0.0)
        symbol = str(_first_present(row, SYMBOL_COLUMNS, "UNKNOWN_SYMBOL"))
        timeframe = str(_first_present(row, TIMEFRAME_COLUMNS, "UNKNOWN_TIMEFRAME"))
        reason = str(_first_present(row, REASON_COLUMNS, "NONE"))
        records.append(DecisionRecord(idx, symbol, timeframe, decision, score, reason))
    return path, records


def _source_report(source_dir: Path) -> Dict[str, Any]:
    path = _find_first_existing(source_dir, [
        "smart_growth_orchestrator_virtual_trader_review_report.json",
        "smart_growth_orchestrator_report.json",
        "decision_stack_report.json",
    ])
    return _read_json(path) if path else {}


def _walk_forward_report(walk_forward_dir: Path) -> Dict[str, Any]:
    path = _find_first_existing(walk_forward_dir, [
        "decision_stack_walk_forward_review_report.json",
        "smart_growth_decision_stack_walk_forward_review_report.json",
    ])
    if path:
        return _read_json(path)
    reports = sorted(walk_forward_dir.glob("*.json"), key=lambda p: p.stat().st_size if p.exists() else 0, reverse=True)
    return _read_json(reports[0]) if reports else {}


def _classify(score: float, baseline_decision: str) -> str:
    baseline = baseline_decision.upper()
    if score >= 0.72:
        return "PAPER_TRADE_CANDIDATE"
    if score >= 0.56:
        return "WATCH"
    if baseline in PAPER_CANDIDATE_ACTIONS and score >= 0.50:
        return "WATCH"
    return "SKIP_NO_EDGE"


def _noise_for(run_id: int, record: DecisionRecord) -> float:
    seed_text = f"r10.4|{run_id}|{record.row_id}|{record.symbol}|{record.timeframe}|{record.score:.10f}"
    seed = int(hashlib.sha256(seed_text.encode("utf-8")).hexdigest()[:16], 16)
    rng = random.Random(seed)
    return rng.uniform(-0.035, 0.035)


def _decision_weight(decision: str) -> float:
    d = decision.upper()
    if d in PAPER_CANDIDATE_ACTIONS:
        return 1.0
    if d in WATCH_ACTIONS:
        return 0.35
    if d.startswith(SKIP_PREFIXES):
        return 0.0
    return 0.2


def _run_monte_carlo(records: Sequence[DecisionRecord], run_count: int) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    baseline_weight = sum(_decision_weight(r.decision) for r in records) or 1.0
    baseline_candidate_count = sum(1 for r in records if r.decision.upper() in PAPER_CANDIDATE_ACTIONS)
    runs: List[Dict[str, Any]] = []
    samples: List[Dict[str, Any]] = []
    for run_id in range(run_count):
        flips = 0
        candidates = 0
        weighted_score = 0.0
        sampled = 0
        for record in records:
            noisy_score = max(0.0, min(1.0, record.score + _noise_for(run_id, record)))
            noisy_decision = _classify(noisy_score, record.decision)
            if noisy_decision != record.decision.upper():
                flips += 1
            if noisy_decision in PAPER_CANDIDATE_ACTIONS:
                candidates += 1
            weighted_score += _decision_weight(noisy_decision)
            if sampled < 25 and run_id < 3:
                samples.append({
                    "run_id": run_id,
                    "row_id": record.row_id,
                    "symbol": record.symbol,
                    "timeframe": record.timeframe,
                    "baseline_decision": record.decision,
                    "baseline_score": round(record.score, 8),
                    "noisy_score": round(noisy_score, 8),
                    "noisy_decision": noisy_decision,
                    "decision_flipped": noisy_decision != record.decision.upper(),
                })
                sampled += 1
        flip_percent = (flips / len(records) * 100.0) if records else 100.0
        degradation_percent = max(0.0, (baseline_weight - weighted_score) / baseline_weight * 100.0)
        survival_rate = (candidates / baseline_candidate_count * 100.0) if baseline_candidate_count else 100.0
        run_passed = (
            flip_percent <= MAX_ACCEPTABLE_DECISION_FLIP_PERCENT
            and degradation_percent <= MAX_ACCEPTABLE_MAX_DEGRADATION_PERCENT
            and survival_rate >= MIN_CANDIDATE_SURVIVAL_RATE_PERCENT
        )
        runs.append({
            "run_id": run_id,
            "decision_flip_percent": flip_percent,
            "candidate_count": candidates,
            "candidate_survival_rate_percent": survival_rate,
            "weighted_decision_degradation_percent": degradation_percent,
            "run_passed": run_passed,
        })
    return runs, samples


def _write_csv(path: Path, rows: Sequence[Dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    fieldnames = list(rows[0].keys())
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def run_decision_stack_monte_carlo_review(
    source_dir: Path = DEFAULT_SOURCE_DIR,
    walk_forward_dir: Path = DEFAULT_WALK_FORWARD_DIR,
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
    monte_carlo_runs: int = DEFAULT_MONTE_CARLO_RUN_COUNT,
) -> Dict[str, Any]:
    output_dir.mkdir(parents=True, exist_ok=True)
    if overwrite:
        for name in [OUTPUT_REPORT, OUTPUT_RUNS, OUTPUT_DECISIONS]:
            target = output_dir / name
            if target.exists():
                target.unlink()

    source_report = _source_report(source_dir)
    walk_report = _walk_forward_report(walk_forward_dir)
    decision_path, records = _discover_decision_records(source_dir)

    blockers: List[str] = []
    source_ready = str(source_report.get("smart_growth_orchestrator_decision", source_report.get("decision", ""))).endswith("READY_FOR_REVIEW") or bool(source_report.get("smart_growth_orchestrator_integrated"))
    walk_forward_ready = str(walk_report.get("decision_stack_walk_forward_decision", walk_report.get("decision", ""))).endswith("READY_FOR_MONTE_CARLO") or bool(walk_report.get("decision_stability_passed"))
    if not source_ready:
        blockers.append("SOURCE_SMART_GROWTH_REPORT_NOT_READY")
    if not walk_forward_ready:
        blockers.append("SOURCE_WALK_FORWARD_REPORT_NOT_READY")
    if not records:
        blockers.append("NO_DECISION_RECORDS_FOUND")
    if monte_carlo_runs < MIN_MONTE_CARLO_RUN_COUNT:
        blockers.append("MONTE_CARLO_RUN_COUNT_BELOW_MINIMUM")

    runs: List[Dict[str, Any]] = []
    samples: List[Dict[str, Any]] = []
    if not blockers:
        runs, samples = _run_monte_carlo(records, monte_carlo_runs)

    pass_count = sum(1 for r in runs if bool(r.get("run_passed")))
    pass_share = (pass_count / len(runs) * 100.0) if runs else 0.0
    avg_flip = sum(_safe_float(r.get("decision_flip_percent")) for r in runs) / len(runs) if runs else 100.0
    max_flip = max((_safe_float(r.get("decision_flip_percent")) for r in runs), default=100.0)
    avg_degradation = sum(_safe_float(r.get("weighted_decision_degradation_percent")) for r in runs) / len(runs) if runs else 100.0
    max_degradation = max((_safe_float(r.get("weighted_decision_degradation_percent")) for r in runs), default=100.0)
    avg_survival = sum(_safe_float(r.get("candidate_survival_rate_percent")) for r in runs) / len(runs) if runs else 0.0
    min_survival = min((_safe_float(r.get("candidate_survival_rate_percent")) for r in runs), default=0.0)

    if pass_share < MIN_ACCEPTABLE_MONTE_CARLO_PASS_SHARE_PERCENT:
        blockers.append("MONTE_CARLO_PASS_SHARE_BELOW_THRESHOLD")
    if avg_flip > MAX_ACCEPTABLE_DECISION_FLIP_PERCENT:
        blockers.append("AVERAGE_DECISION_FLIP_ABOVE_THRESHOLD")
    if avg_degradation > MAX_ACCEPTABLE_AVERAGE_DEGRADATION_PERCENT:
        blockers.append("AVERAGE_DEGRADATION_ABOVE_THRESHOLD")
    if min_survival < MIN_CANDIDATE_SURVIVAL_RATE_PERCENT:
        blockers.append("CANDIDATE_SURVIVAL_BELOW_THRESHOLD")

    decision = READY_DECISION if not blockers else HELD_DECISION
    report: Dict[str, Any] = {
        "decision_stack_monte_carlo_status": COMPLETED_STATUS,
        "decision_stack_monte_carlo_decision": decision,
        "version": VERSION,
        "step_name": STEP_NAME,
        "real_data_only": True,
        "virtual_trader_only": True,
        "paper_execution_enabled": False,
        "paper_order_request_created": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading_enabled": False,
        "api_key_required": False,
        "private_endpoint_used": False,
        "signed_request_used": False,
        "network_used": False,
        "source_smart_growth_ready": bool(source_ready),
        "source_walk_forward_ready": bool(walk_forward_ready),
        "source_decision_csv_path": str(decision_path) if decision_path else None,
        "evaluated_decision_count": len(records),
        "monte_carlo_run_count": len(runs),
        "monte_carlo_pass_count": pass_count,
        "monte_carlo_pass_share_percent": round(pass_share, 6),
        "average_decision_flip_percent": round(avg_flip, 6),
        "maximum_decision_flip_percent": round(max_flip, 6),
        "average_weighted_decision_degradation_percent": round(avg_degradation, 6),
        "maximum_weighted_decision_degradation_percent": round(max_degradation, 6),
        "average_candidate_survival_rate_percent": round(avg_survival, 6),
        "minimum_candidate_survival_rate_percent": round(min_survival, 6),
        "candidate_survival_rate_created": True,
        "noise_robustness_review_created": True,
        "decision_flip_review_created": True,
        "degradation_review_created": True,
        "decision_stack_monte_carlo_review_passed": not blockers,
        "next_risk_capital_layer_review_required": not blockers,
        "next_paperbroker_activation_allowed": False,
        "next_live_readiness_allowed": False,
        "blocker_summary": sorted(set(blockers)),
        "output_files": {
            "report": str(output_dir / OUTPUT_REPORT),
            "runs": str(output_dir / OUTPUT_RUNS),
            "decision_samples": str(output_dir / OUTPUT_DECISIONS),
        },
    }
    _write_csv(output_dir / OUTPUT_RUNS, runs)
    _write_csv(output_dir / OUTPUT_DECISIONS, samples)
    _write_json(output_dir / OUTPUT_REPORT, report)

    if progress:
        for key in [
            "decision_stack_monte_carlo_status",
            "decision_stack_monte_carlo_decision",
            "version",
            "source_smart_growth_ready",
            "source_walk_forward_ready",
            "evaluated_decision_count",
            "monte_carlo_run_count",
            "monte_carlo_pass_share_percent",
            "average_decision_flip_percent",
            "maximum_decision_flip_percent",
            "average_weighted_decision_degradation_percent",
            "minimum_candidate_survival_rate_percent",
            "candidate_survival_rate_created",
            "noise_robustness_review_created",
            "next_risk_capital_layer_review_required",
            "next_paperbroker_activation_allowed",
            "next_live_readiness_allowed",
            "blocker_summary",
            "output_dir",
        ]:
            value = str(output_dir) if key == "output_dir" else report.get(key)
            print(f"{key}={value}")
    return report


def run_default_decision_stack_monte_carlo_review(**kwargs: Any) -> Dict[str, Any]:
    return run_decision_stack_monte_carlo_review(**kwargs)


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--source-dir", default=str(DEFAULT_SOURCE_DIR))
    parser.add_argument("--walk-forward-dir", default=str(DEFAULT_WALK_FORWARD_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    parser.add_argument("--monte-carlo-runs", type=int, default=DEFAULT_MONTE_CARLO_RUN_COUNT)
    args = parser.parse_args(argv)
    run_decision_stack_monte_carlo_review(
        source_dir=Path(args.source_dir),
        walk_forward_dir=Path(args.walk_forward_dir),
        output_dir=Path(args.output_dir),
        overwrite=args.overwrite,
        progress=args.progress,
        monte_carlo_runs=args.monte_carlo_runs,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
