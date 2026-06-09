from __future__ import annotations

import argparse
import csv
import json
import math
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

VERSION = "0.45.6.12-r10-clean-restart"
STEP_NAME = "Step r10 — Smart Growth Orchestrator / Virtual Trader Decision Stack Integration Review"

DEFAULT_INPUT_DIRS = [
    Path("memory/rso_official_review_checkpoint"),
    Path("memory/rso_official_review_checkpoint/frozen_artifacts"),
    Path("memory/rso_final_integrity_audit"),
    Path("memory/rule_selection_objective_cmab"),
    Path("memory/professional_exit_rr_virtual_trader"),
    Path("memory/market_state_labeler_validation_diagnostics"),
    Path("memory/state_aware_selector_review"),
]
DEFAULT_OUTPUT_DIR = Path("memory/smart_growth_orchestrator_virtual_trader_review")

SKIP_PATH_PARTS = {
    ".git",
    ".venv",
    "venv",
    "env",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    "site-packages",
}


@dataclass(frozen=True)
class DecisionStackPolicy:
    paper_trade_threshold: float = 0.72
    watch_threshold: float = 0.55
    scale_threshold: float = 0.86
    max_risk_score_for_trade: float = 0.48
    min_exit_quality_for_trade: float = 0.50
    min_confidence_for_trade: float = 0.50
    max_decisions: int = 5000


@dataclass(frozen=True)
class CandidateRecord:
    candidate_id: str
    symbol: str
    timeframe: str
    source_file: str
    source_family: str
    opportunity_score: float
    market_context_score: float
    risk_score: float
    capital_score: float
    leverage_score: float
    exit_quality_score: float
    confidence: float
    expected_edge_score: float
    raw: Dict[str, Any]


@dataclass(frozen=True)
class DecisionStackRecord:
    candidate_id: str
    symbol: str
    timeframe: str
    source_family: str
    final_decision: str
    stack_score: float
    opportunity_score: float
    market_context_score: float
    risk_score: float
    capital_score: float
    leverage_score: float
    exit_quality_score: float
    confidence: float
    expected_edge_score: float
    paper_trade_review_only: bool
    watch_review_only: bool
    skip_review_only: bool
    scale_review_only: bool
    no_real_order_request_created: bool
    no_real_order_submitted: bool
    decision_reason: str


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _safe_float(value: Any, default: float = 0.0) -> float:
    if value is None:
        return default
    if isinstance(value, bool):
        return 1.0 if value else 0.0
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return default
    if math.isnan(parsed) or math.isinf(parsed):
        return default
    return parsed


def _clamp01(value: Any, default: float = 0.0) -> float:
    parsed = _safe_float(value, default)
    return max(0.0, min(1.0, parsed))


def _boolish(value: Any) -> Optional[bool]:
    if isinstance(value, bool):
        return value
    if value is None:
        return None
    text = str(value).strip().lower()
    if text in {"true", "1", "yes", "y", "pass", "passed", "ready", "ok"}:
        return True
    if text in {"false", "0", "no", "n", "fail", "failed", "held", "blocked"}:
        return False
    return None


def _first_present(mapping: Mapping[str, Any], names: Sequence[str], default: Any = None) -> Any:
    lower_lookup = {str(k).lower(): v for k, v in mapping.items()}
    for name in names:
        if name in mapping:
            return mapping[name]
        lowered = name.lower()
        if lowered in lower_lookup:
            return lower_lookup[lowered]
    return default


def _normalize_percent(value: Any, default: float = 0.0) -> float:
    parsed = _safe_float(value, default)
    if abs(parsed) > 1.0:
        parsed = parsed / 100.0
    return _clamp01(parsed, default)


def _normalize_signed_edge(value: Any, scale: float = 100.0, default: float = 0.0) -> float:
    parsed = _safe_float(value, default)
    if scale <= 0:
        scale = 100.0
    # Convert signed PnL/points/return into a conservative 0-1 score centered near 0.5.
    return _clamp01(0.5 + (parsed / (2.0 * scale)), 0.5)


def _looks_like_record(mapping: Mapping[str, Any]) -> bool:
    keys = {str(k).lower() for k in mapping.keys()}
    strong_keys = {
        "symbol", "timeframe", "rule_id", "rule", "candidate_id", "selected_trade_count",
        "net_pnl_points", "pnl_points", "selected_rule_net_pnl_points", "profit_factor",
        "win_rate_percent", "max_drawdown_percent", "market_state", "final_decision",
        "opportunity_score", "exit_quality_score", "confidence", "rule_name",
    }
    return bool(keys.intersection(strong_keys))


def _should_skip_path(path: Path) -> bool:
    return any(part in SKIP_PATH_PARTS for part in path.parts)


def _iter_dicts_from_json(payload: Any) -> Iterable[Mapping[str, Any]]:
    if isinstance(payload, list):
        for item in payload:
            if isinstance(item, Mapping):
                yield item
            elif isinstance(item, list):
                yield from _iter_dicts_from_json(item)
    elif isinstance(payload, Mapping):
        if _looks_like_record(payload):
            yield payload
        for key in ("records", "rows", "items", "candidates", "decisions", "selected_trades", "trades", "windows"):
            value = payload.get(key)
            if isinstance(value, (list, dict)):
                yield from _iter_dicts_from_json(value)
        # If no nested row list exists, the summary itself can still become a single record.
        if not any(isinstance(payload.get(k), (list, dict)) for k in ("records", "rows", "items", "candidates", "decisions", "selected_trades", "trades", "windows")):
            if _looks_like_record(payload):
                yield payload


def _read_json_records(path: Path) -> Iterable[Mapping[str, Any]]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return []
    return list(_iter_dicts_from_json(payload))


def _read_csv_records(path: Path) -> Iterable[Mapping[str, Any]]:
    try:
        with path.open("r", encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            return [row for row in reader if row]
    except Exception:
        return []


def _score_from_record(row: Mapping[str, Any], source_family: str) -> Tuple[float, float, float, float, float, float, float, float]:
    profit_factor = _safe_float(_first_present(row, ["profit_factor", "selected_profit_factor", "pf"], 1.0), 1.0)
    win_rate = _normalize_percent(_first_present(row, ["win_rate_percent", "selected_win_rate_percent", "win_rate"], 50.0), 0.50)
    net_pnl = _safe_float(_first_present(row, [
        "net_pnl_points", "selected_rule_net_pnl_points", "selected_pnl_sum_points", "pnl_points",
        "net_pnl_usd", "selected_rule_net_pnl_r", "selected_pnl_sum_r", "return_points",
    ], 0.0), 0.0)
    drawdown = _normalize_percent(_first_present(row, ["max_drawdown_percent", "drawdown_percent", "max_dd_percent"], 0.0), 0.0)
    false_entry = _normalize_percent(_first_present(row, ["false_entry_rate_percent", "false_direction_rate_percent", "false_advisory_rate_percent"], 0.0), 0.0)

    opportunity_direct = _first_present(row, ["opportunity_score", "candidate_score", "score", "stack_score"], None)
    if opportunity_direct is not None:
        opportunity_score = _normalize_percent(opportunity_direct, 0.50)
    else:
        pf_score = _clamp01(profit_factor / 3.0, 0.33)
        pnl_score = _normalize_signed_edge(net_pnl, scale=1000.0, default=0.50)
        opportunity_score = _clamp01((0.42 * pf_score) + (0.36 * win_rate) + (0.22 * pnl_score), 0.45)

    market_context_score = _normalize_percent(_first_present(row, [
        "market_context_score", "state_score", "regime_score", "market_state_score", "source_final_audit_blocker_count",
    ], 0.60), 0.60)
    # If blocker count was used as a market-context proxy, invert conservatively.
    blocker_count = _first_present(row, ["source_rso_blocker_count", "blocker_count", "source_final_audit_blocker_count"], None)
    if blocker_count is not None:
        market_context_score = _clamp01(1.0 - min(_safe_float(blocker_count, 0.0), 5.0) / 5.0, 0.60)

    risk_direct = _first_present(row, ["risk_score", "risk", "risk_penalty"], None)
    if risk_direct is not None:
        risk_score = _normalize_percent(risk_direct, 0.50)
    else:
        risk_score = _clamp01((0.58 * drawdown) + (0.42 * false_entry), 0.20)

    capital_score = _normalize_percent(_first_present(row, [
        "capital_score", "capital_efficiency_score", "capital_allocation_score", "time_concentration_passed",
    ], 0.55), 0.55)
    cap_bool = _boolish(_first_present(row, ["time_concentration_passed", "top_trade_concentration_passed"], None))
    if cap_bool is not None:
        capital_score = 0.75 if cap_bool else 0.25

    leverage_score = _normalize_percent(_first_present(row, [
        "leverage_score", "leverage_readiness_score", "leverage_allowed_score", "monte_carlo_integrity_passed",
    ], 0.40), 0.40)
    lev_bool = _boolish(_first_present(row, ["monte_carlo_integrity_passed"], None))
    if lev_bool is not None:
        leverage_score = 0.65 if lev_bool else 0.15

    exit_quality_score = _normalize_percent(_first_present(row, [
        "exit_quality_score", "exit_score", "rr_score", "reward_risk_score", "pnl_reconciliation_passed",
        "symbol_adjusted_diagnostic_only_passed",
    ], 0.55), 0.55)
    exit_bool = _boolish(_first_present(row, ["pnl_reconciliation_passed", "forward_window_reconciliation_passed"], None))
    if exit_bool is not None:
        exit_quality_score = 0.75 if exit_bool else 0.25

    confidence = _normalize_percent(_first_present(row, ["confidence", "model_confidence", "decision_confidence", "monte_carlo_pass_share_percent"], 0.50), 0.50)
    expected_edge_score = _normalize_percent(_first_present(row, ["expected_edge_score", "edge_score", "edge", "positive_time_window_share_percent"], opportunity_score), opportunity_score)

    return (
        opportunity_score,
        market_context_score,
        risk_score,
        capital_score,
        leverage_score,
        exit_quality_score,
        confidence,
        expected_edge_score,
    )


def _candidate_from_row(row: Mapping[str, Any], path: Path, index: int) -> CandidateRecord:
    source_family = path.parent.name or path.stem
    symbol = str(_first_present(row, ["symbol", "asset", "ticker"], "PORTFOLIO")).upper() or "PORTFOLIO"
    timeframe = str(_first_present(row, ["timeframe", "tf", "interval"], "PORTFOLIO")) or "PORTFOLIO"
    candidate_seed = _first_present(row, ["candidate_id", "trade_id", "rule_id", "rule", "rule_name", "window_id"], None)
    candidate_id = str(candidate_seed) if candidate_seed not in (None, "") else f"{path.stem}-{index:05d}"
    scores = _score_from_record(row, source_family)
    return CandidateRecord(
        candidate_id=candidate_id,
        symbol=symbol,
        timeframe=timeframe,
        source_file=str(path),
        source_family=source_family,
        opportunity_score=scores[0],
        market_context_score=scores[1],
        risk_score=scores[2],
        capital_score=scores[3],
        leverage_score=scores[4],
        exit_quality_score=scores[5],
        confidence=scores[6],
        expected_edge_score=scores[7],
        raw=dict(row),
    )


def load_candidate_records(input_dirs: Optional[Sequence[Path | str]] = None, max_records: int = 5000) -> List[CandidateRecord]:
    dirs = [Path(p) for p in (input_dirs or DEFAULT_INPUT_DIRS)]
    candidates: List[CandidateRecord] = []
    seen = set()
    for directory in dirs:
        if not directory.exists() or not directory.is_dir():
            continue
        for path in sorted(directory.rglob("*")):
            if len(candidates) >= max_records:
                break
            if not path.is_file() or _should_skip_path(path):
                continue
            if path.suffix.lower() not in {".json", ".csv"}:
                continue
            records: Iterable[Mapping[str, Any]]
            if path.suffix.lower() == ".json":
                records = _read_json_records(path)
            else:
                records = _read_csv_records(path)
            for idx, row in enumerate(records):
                if len(candidates) >= max_records:
                    break
                if not isinstance(row, Mapping) or not _looks_like_record(row):
                    continue
                candidate = _candidate_from_row(row, path, idx)
                dedupe_key = (candidate.candidate_id, candidate.symbol, candidate.timeframe, candidate.source_file)
                if dedupe_key in seen:
                    continue
                seen.add(dedupe_key)
                candidates.append(candidate)
        if len(candidates) >= max_records:
            break
    return candidates


def evaluate_candidate(candidate: CandidateRecord, policy: Optional[DecisionStackPolicy] = None) -> DecisionStackRecord:
    policy = policy or DecisionStackPolicy()
    stack_score = _clamp01(
        (0.28 * candidate.opportunity_score)
        + (0.18 * candidate.market_context_score)
        + (0.20 * (1.0 - candidate.risk_score))
        + (0.14 * candidate.capital_score)
        + (0.08 * candidate.leverage_score)
        + (0.12 * candidate.exit_quality_score),
        0.0,
    )
    trade_gate_ok = (
        candidate.risk_score <= policy.max_risk_score_for_trade
        and candidate.exit_quality_score >= policy.min_exit_quality_for_trade
        and candidate.confidence >= policy.min_confidence_for_trade
    )
    if stack_score >= policy.scale_threshold and trade_gate_ok:
        final_decision = "SCALE_REVIEW_ONLY"
        reason = "STACK_SCORE_AND_TRADE_GATES_ALLOW_SCALE_REVIEW_ONLY"
    elif stack_score >= policy.paper_trade_threshold and trade_gate_ok:
        final_decision = "PAPER_TRADE_REVIEW_ONLY"
        reason = "STACK_SCORE_AND_TRADE_GATES_ALLOW_PAPER_REVIEW_ONLY"
    elif stack_score >= policy.watch_threshold:
        final_decision = "WATCH_REVIEW_ONLY"
        reason = "STACK_SCORE_ALLOWED_WATCH_BUT_TRADE_GATES_NOT_CONFIRMED"
    else:
        final_decision = "SKIP_REVIEW_ONLY"
        reason = "STACK_SCORE_BELOW_WATCH_THRESHOLD"

    return DecisionStackRecord(
        candidate_id=candidate.candidate_id,
        symbol=candidate.symbol,
        timeframe=candidate.timeframe,
        source_family=candidate.source_family,
        final_decision=final_decision,
        stack_score=round(stack_score, 6),
        opportunity_score=round(candidate.opportunity_score, 6),
        market_context_score=round(candidate.market_context_score, 6),
        risk_score=round(candidate.risk_score, 6),
        capital_score=round(candidate.capital_score, 6),
        leverage_score=round(candidate.leverage_score, 6),
        exit_quality_score=round(candidate.exit_quality_score, 6),
        confidence=round(candidate.confidence, 6),
        expected_edge_score=round(candidate.expected_edge_score, 6),
        paper_trade_review_only=final_decision == "PAPER_TRADE_REVIEW_ONLY",
        watch_review_only=final_decision == "WATCH_REVIEW_ONLY",
        skip_review_only=final_decision == "SKIP_REVIEW_ONLY",
        scale_review_only=final_decision == "SCALE_REVIEW_ONLY",
        no_real_order_request_created=True,
        no_real_order_submitted=True,
        decision_reason=reason,
    )


def _write_json(path: Path, payload: Mapping[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False, sort_keys=True), encoding="utf-8")


def _write_csv(path: Path, records: Sequence[DecisionStackRecord]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = list(asdict(records[0]).keys()) if records else [
        "candidate_id", "symbol", "timeframe", "source_family", "final_decision", "stack_score"
    ]
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for record in records:
            writer.writerow(asdict(record))


def run_smart_growth_orchestrator_virtual_trader_review(
    input_dirs: Optional[Sequence[Path | str]] = None,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    policy: Optional[DecisionStackPolicy] = None,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    policy = policy or DecisionStackPolicy()
    output_dir = Path(output_dir)
    if output_dir.exists() and any(output_dir.iterdir()) and not overwrite:
        raise FileExistsError(f"output directory already exists: {output_dir}; pass overwrite=True")
    output_dir.mkdir(parents=True, exist_ok=True)

    candidates = load_candidate_records(input_dirs=input_dirs, max_records=policy.max_decisions)
    decisions = [evaluate_candidate(candidate, policy=policy) for candidate in candidates]

    paper_count = sum(1 for d in decisions if d.paper_trade_review_only)
    watch_count = sum(1 for d in decisions if d.watch_review_only)
    skip_count = sum(1 for d in decisions if d.skip_review_only)
    scale_count = sum(1 for d in decisions if d.scale_review_only)
    average_stack = round(sum(d.stack_score for d in decisions) / len(decisions), 6) if decisions else 0.0
    max_stack = round(max((d.stack_score for d in decisions), default=0.0), 6)

    blockers: List[str] = []
    if not candidates:
        blockers.append("NO_UPSTREAM_CANDIDATE_RECORDS_FOUND")

    ready = bool(candidates) and not blockers
    decision = (
        "SMART_GROWTH_ORCHESTRATOR_VIRTUAL_TRADER_REVIEW_READY_FOR_REVIEW"
        if ready
        else "SMART_GROWTH_ORCHESTRATOR_VIRTUAL_TRADER_REVIEW_HELD_FOR_UPSTREAM_INPUTS"
    )

    report: Dict[str, Any] = {
        "smart_growth_orchestrator_status": "SMART_GROWTH_ORCHESTRATOR_VIRTUAL_TRADER_REVIEW_COMPLETED",
        "smart_growth_orchestrator_decision": decision,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _utc_now(),
        "input_dirs_checked": [str(Path(p)) for p in (input_dirs or DEFAULT_INPUT_DIRS)],
        "input_candidate_count": len(candidates),
        "evaluated_decision_count": len(decisions),
        "paper_trade_review_count": paper_count,
        "watch_review_count": watch_count,
        "skip_review_count": skip_count,
        "scale_review_count": scale_count,
        "average_stack_score": average_stack,
        "max_stack_score": max_stack,
        "smart_growth_orchestrator_integrated": ready,
        "virtual_trader_decision_stack_integrated": ready,
        "next_virtual_trader_shadow_replay_required": ready,
        "next_paperbroker_activation_allowed": False,
        "next_live_readiness_allowed": False,
        "real_data_only": True,
        "virtual_trader_only": True,
        "paper_review_only": True,
        "no_real_money_execution": True,
        "api_key_required": False,
        "private_endpoint_used": False,
        "signed_request_used": False,
        "network_used": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading_enabled": False,
        "paper_trading_activation_allowed": False,
        "runtime_publish_allowed": False,
        "config_write_allowed": False,
        "blocker_summary": blockers,
        "output_dir": str(output_dir),
    }

    _write_json(output_dir / "smart_growth_orchestrator_virtual_trader_review_report.json", report)
    _write_json(output_dir / "smart_growth_orchestrator_virtual_trader_decisions.json", {"decisions": [asdict(d) for d in decisions]})
    _write_csv(output_dir / "smart_growth_orchestrator_virtual_trader_decisions.csv", decisions)
    _write_json(output_dir / "smart_growth_orchestrator_virtual_trader_artifact_manifest.json", {
        "version": VERSION,
        "created_utc": report["created_utc"],
        "artifacts": [
            "smart_growth_orchestrator_virtual_trader_review_report.json",
            "smart_growth_orchestrator_virtual_trader_decisions.json",
            "smart_growth_orchestrator_virtual_trader_decisions.csv",
            "smart_growth_orchestrator_virtual_trader_artifact_manifest.json",
        ],
        "governance": {
            "virtual_trader_only": True,
            "no_real_money_execution": True,
            "real_order_request_created": False,
            "real_order_submitted": False,
            "live_trading_enabled": False,
        },
    })

    if progress:
        for key in [
            "smart_growth_orchestrator_status",
            "smart_growth_orchestrator_decision",
            "version",
            "input_candidate_count",
            "evaluated_decision_count",
            "paper_trade_review_count",
            "watch_review_count",
            "skip_review_count",
            "scale_review_count",
            "average_stack_score",
            "max_stack_score",
            "smart_growth_orchestrator_integrated",
            "virtual_trader_decision_stack_integrated",
            "next_virtual_trader_shadow_replay_required",
            "next_paperbroker_activation_allowed",
            "next_live_readiness_allowed",
            "blocker_summary",
            "output_dir",
        ]:
            print(f"{key}={report[key]}")
    return report


# Stable alias for tests and command-line users.
def run_default_smart_growth_orchestrator_virtual_trader_review(**kwargs: Any) -> Dict[str, Any]:
    return run_smart_growth_orchestrator_virtual_trader_review(**kwargs)


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--input-dir", action="append", default=None, help="Optional input directory; can be repeated")
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args(argv)
    input_dirs = [Path(p) for p in args.input_dir] if args.input_dir else None
    report = run_smart_growth_orchestrator_virtual_trader_review(
        input_dirs=input_dirs,
        output_dir=Path(args.output_dir),
        overwrite=args.overwrite,
        progress=args.progress,
    )
    return 0 if not report.get("blocker_summary") else 1


if __name__ == "__main__":
    raise SystemExit(main())
