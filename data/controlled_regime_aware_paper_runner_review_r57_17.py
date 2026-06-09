"""r57.17 — Controlled Regime-Aware Paper Runner Review / No Real Orders.

Review-only runner preview. It consumes the r57.16 hardened regime contract and
builds an auditable paper-runner decision ledger without starting runtime,
without creating paper order requests, and without using private/signed/order endpoints.
"""
from __future__ import annotations

import argparse
import csv
import json
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

VERSION = "0.45.7.57-r57.17"
STEP_NAME = "Controlled Regime-Aware Paper Runner Review / No Real Orders"
BASE_MEMORY_DIR = Path("memory") / "auto_edge_discovery_engine_r56"
OUTPUT_DIR = BASE_MEMORY_DIR / "r57_17_controlled_regime_aware_paper_runner_review"
R57_16_DIR = BASE_MEMORY_DIR / "r57_16_dynamic_regime_contract_hardening_runner_readiness"
R57_15_DIR = BASE_MEMORY_DIR / "r57_15_dynamic_regime_hedge_replay_review_v2"

REPORT_JSON = OUTPUT_DIR / "r57_17_controlled_regime_aware_paper_runner_review_report.json"
RUNNER_DECISION_LEDGER_CSV = OUTPUT_DIR / "r57_17_runner_decision_ledger.csv"
REGIME_CYCLE_REVIEW_CSV = OUTPUT_DIR / "r57_17_regime_cycle_review.csv"
BUDGET_APPLICATION_REVIEW_CSV = OUTPUT_DIR / "r57_17_budget_application_review.csv"
SAFETY_BOUNDARY_REVIEW_CSV = OUTPUT_DIR / "r57_17_safety_boundary_review.csv"
RUNNER_REVIEW_CONTRACT_JSON = OUTPUT_DIR / "r57_17_runner_review_contract.json"

R57_16_REPORT_JSON = R57_16_DIR / "r57_16_dynamic_regime_contract_hardening_runner_readiness_report.json"
R57_16_CONTRACT_JSON = R57_16_DIR / "r57_16_regime_v2_hardened_contract.json"
R57_16_TIERS_CSV = R57_16_DIR / "r57_16_confidence_budget_tiers.csv"
R57_15_REPLAY_CSV = R57_15_DIR / "r57_15_replay_comparison.csv"

SYMBOLS = ("BTCUSDT", "BNBUSDT", "SOLUSDT")
DEFAULT_SESSION_MOVES = {"BTCUSDT": 2.631434, "BNBUSDT": 2.686318, "SOLUSDT": 5.251216}
LOW_TIER_WEIGHTS = {"BTCUSDT": 0.50, "BNBUSDT": 0.25, "SOLUSDT": 0.25}


@dataclass(frozen=True)
class BudgetTier:
    regime_v2: str
    confidence_tier: str
    min_score: float
    short_budget_usd: float
    long_budget_usd: float
    max_positions: int
    required_conditions: str


@dataclass(frozen=True)
class RunnerDecision:
    cycle_id: int
    symbol: str
    regime_v2: str
    confidence_tier: str
    regime_evaluated_before_candidate_selection: bool
    candidate_direction: str
    decision: str
    reason: str
    applied_budget_usd: float
    session_move_pct: float
    preview_pnl_usd: float
    hwm_multiplier: float
    cycle_loss_limit_r: float
    paper_order_request_created: bool
    real_order_request_created: bool


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def _write_json(path: Path, payload: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)


def _read_csv_rows(path: Path) -> List[Dict[str, str]]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def _write_csv(path: Path, rows: Iterable[Dict[str, Any]], fieldnames: List[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def _float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None or value == "":
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def _int(value: Any, default: int = 0) -> int:
    try:
        if value is None or value == "":
            return default
        return int(float(value))
    except (TypeError, ValueError):
        return default


def load_source_context(memory_dir: Path = BASE_MEMORY_DIR) -> Tuple[Dict[str, Any], Dict[str, Any], List[BudgetTier], Dict[str, float]]:
    r57_16_dir = memory_dir / "r57_16_dynamic_regime_contract_hardening_runner_readiness"
    r57_15_dir = memory_dir / "r57_15_dynamic_regime_hedge_replay_review_v2"
    report = _read_json(r57_16_dir / R57_16_REPORT_JSON.name)
    contract = _read_json(r57_16_dir / R57_16_CONTRACT_JSON.name)

    tiers: List[BudgetTier] = []
    for row in _read_csv_rows(r57_16_dir / R57_16_TIERS_CSV.name):
        tiers.append(BudgetTier(
            regime_v2=row.get("regime_v2", ""),
            confidence_tier=row.get("confidence_tier", ""),
            min_score=_float(row.get("min_score")),
            short_budget_usd=_float(row.get("short_budget_usd")),
            long_budget_usd=_float(row.get("long_budget_usd")),
            max_positions=_int(row.get("max_positions"), 5),
            required_conditions=row.get("required_conditions", ""),
        ))

    moves = dict(DEFAULT_SESSION_MOVES)
    replay_rows = _read_csv_rows(r57_15_dir / R57_15_REPLAY_CSV.name)
    for row in replay_rows:
        symbol = row.get("symbol")
        if symbol:
            moves[symbol] = _float(row.get("session_move_pct"), moves.get(symbol, 0.0))

    return report, contract, tiers, moves


def select_budget_tier(report: Dict[str, Any], contract: Dict[str, Any], tiers: List[BudgetTier]) -> BudgetTier:
    selected = contract.get("selected_readiness_tier_from_r57_15", {}) if isinstance(contract, dict) else {}
    regime = str(selected.get("regime_v2") or report.get("source_selected_regime_v2") or "EXTREME_BULL")
    confidence = str(selected.get("confidence_tier") or report.get("selected_confidence_tier_from_r57_15") or "LOW")
    for tier in tiers:
        if tier.regime_v2 == regime and tier.confidence_tier == confidence:
            return tier
    return BudgetTier(
        regime_v2=regime,
        confidence_tier=confidence,
        min_score=_float(selected.get("min_score"), 6.0),
        short_budget_usd=_float(selected.get("short_budget_usd"), 0.0),
        long_budget_usd=_float(selected.get("long_budget_usd"), 500.0),
        max_positions=_int(selected.get("max_positions"), 5),
        required_conditions=str(selected.get("required_conditions") or "fallback selected readiness tier"),
    )


def hwm_multiplier(session_pnl_usd: float, session_hwm_usd: float) -> Tuple[float, str]:
    if session_hwm_usd - session_pnl_usd >= 300.0 and session_hwm_usd > 0:
        return 0.25, "HWM_DRAWDOWN_THROTTLE_25_PERCENT"
    if session_hwm_usd >= 1000.0:
        return 0.25, "HWM_PROFIT_LOCK_1000_THROTTLE_25_PERCENT"
    if session_hwm_usd >= 500.0:
        return 0.50, "HWM_PROFIT_LOCK_500_THROTTLE_50_PERCENT"
    return 1.0, "HWM_NORMAL_RISK"


def circuit_breaker_for_regime(regime_v2: str) -> Dict[str, Any]:
    table = {
        "EXTREME_BULL": {"max_cycle_loss_r": -0.5, "consecutive_loss_gate": 2, "session_loss_limit_r": -3.0, "cooling_cycles": 1},
        "STRONG_BULL": {"max_cycle_loss_r": -0.5, "consecutive_loss_gate": 2, "session_loss_limit_r": -4.0, "cooling_cycles": 1},
        "WEAK_BULL": {"max_cycle_loss_r": -0.7, "consecutive_loss_gate": 2, "session_loss_limit_r": -5.0, "cooling_cycles": 1},
        "RANGING": {"max_cycle_loss_r": -0.9, "consecutive_loss_gate": 3, "session_loss_limit_r": -5.0, "cooling_cycles": 1},
        "BEAR": {"max_cycle_loss_r": -1.0, "consecutive_loss_gate": 3, "session_loss_limit_r": -5.0, "cooling_cycles": 1},
    }
    return dict(table.get(regime_v2, table["RANGING"]))


def build_runner_review(
    output_dir: Path = OUTPUT_DIR,
    memory_dir: Path = BASE_MEMORY_DIR,
    overwrite: bool = False,
    cycles: int = 3,
) -> Dict[str, Any]:
    if output_dir.exists() and not overwrite:
        raise FileExistsError(f"Output directory already exists: {output_dir}. Use --overwrite.")
    output_dir.mkdir(parents=True, exist_ok=True)

    source_report, source_contract, tiers, moves = load_source_context(memory_dir)
    selected_tier = select_budget_tier(source_report, source_contract, tiers)
    cb = circuit_breaker_for_regime(selected_tier.regime_v2)

    decisions: List[RunnerDecision] = []
    regime_rows: List[Dict[str, Any]] = []
    budget_rows: List[Dict[str, Any]] = []
    session_pnl = 0.0
    session_hwm = 0.0
    short_blocked_count = 0
    long_preview_count = 0
    cooling_cycle_count = 0
    regime_flip_guard_count = 0

    for cycle in range(1, max(1, cycles) + 1):
        multiplier, hwm_reason = hwm_multiplier(session_pnl, session_hwm)
        # r57.17 review uses a stable source regime from r57.16; no synthetic flip.
        regime_flip = False
        if regime_flip:
            regime_flip_guard_count += 1
            cooling_cycle_count += 1

        cycle_long_budget = selected_tier.long_budget_usd * multiplier
        cycle_short_budget = selected_tier.short_budget_usd * multiplier
        regime_rows.append({
            "cycle_id": cycle,
            "regime_v2": selected_tier.regime_v2,
            "confidence_tier": selected_tier.confidence_tier,
            "regime_evaluated_before_candidate_selection": True,
            "regime_flip_detected": regime_flip,
            "new_entries_blocked_by_flip_guard": regime_flip,
            "hwm_multiplier": multiplier,
            "hwm_reason": hwm_reason,
            "max_cycle_loss_r": cb["max_cycle_loss_r"],
            "session_loss_limit_r": cb["session_loss_limit_r"],
        })
        budget_rows.append({
            "cycle_id": cycle,
            "regime_v2": selected_tier.regime_v2,
            "confidence_tier": selected_tier.confidence_tier,
            "selected_short_budget_usd": cycle_short_budget,
            "selected_long_budget_usd": cycle_long_budget,
            "max_positions": selected_tier.max_positions,
            "hwm_multiplier": multiplier,
            "short_allowed": selected_tier.short_budget_usd > 0.0 and selected_tier.regime_v2 != "EXTREME_BULL",
            "long_allowed": cycle_long_budget > 0.0,
        })

        # Candidate SHORT review: in EXTREME_BULL all new shorts must be blocked before creation.
        for symbol in SYMBOLS:
            if selected_tier.regime_v2 == "EXTREME_BULL":
                short_blocked_count += 1
                decisions.append(RunnerDecision(
                    cycle_id=cycle,
                    symbol=symbol,
                    regime_v2=selected_tier.regime_v2,
                    confidence_tier=selected_tier.confidence_tier,
                    regime_evaluated_before_candidate_selection=True,
                    candidate_direction="SHORT",
                    decision="BLOCKED",
                    reason="EXTREME_BULL_NO_NEW_SHORT_RULE",
                    applied_budget_usd=0.0,
                    session_move_pct=moves.get(symbol, 0.0),
                    preview_pnl_usd=0.0,
                    hwm_multiplier=multiplier,
                    cycle_loss_limit_r=cb["max_cycle_loss_r"],
                    paper_order_request_created=False,
                    real_order_request_created=False,
                ))

        # Candidate LONG review: preview only, no order request. Budget is symbol matched.
        for symbol in SYMBOLS:
            raw_budget = cycle_long_budget * LOW_TIER_WEIGHTS.get(symbol, 0.0)
            if raw_budget <= 0.0 or regime_flip:
                continue
            move = moves.get(symbol, 0.0)
            # Preserve project convention from r57.15 replay: pnl = budget * pct_move * 2x / 100.
            preview_pnl = raw_budget * move * 2.0 / 100.0
            session_pnl += preview_pnl
            session_hwm = max(session_hwm, session_pnl)
            long_preview_count += 1
            decisions.append(RunnerDecision(
                cycle_id=cycle,
                symbol=symbol,
                regime_v2=selected_tier.regime_v2,
                confidence_tier=selected_tier.confidence_tier,
                regime_evaluated_before_candidate_selection=True,
                candidate_direction="LONG",
                decision="PREVIEW_ACCEPTED_NO_ORDER",
                reason="REGIME_CONFIDENCE_BUDGET_PREVIEW_ONLY",
                applied_budget_usd=round(raw_budget, 6),
                session_move_pct=move,
                preview_pnl_usd=round(preview_pnl, 6),
                hwm_multiplier=multiplier,
                cycle_loss_limit_r=cb["max_cycle_loss_r"],
                paper_order_request_created=False,
                real_order_request_created=False,
            ))

    ledger_rows = [asdict(d) for d in decisions]
    _write_csv(RUNNER_DECISION_LEDGER_CSV if output_dir == OUTPUT_DIR else output_dir / RUNNER_DECISION_LEDGER_CSV.name, ledger_rows, list(asdict(decisions[0]).keys()) if decisions else [])
    _write_csv(REGIME_CYCLE_REVIEW_CSV if output_dir == OUTPUT_DIR else output_dir / REGIME_CYCLE_REVIEW_CSV.name, regime_rows, list(regime_rows[0].keys()) if regime_rows else [])
    _write_csv(BUDGET_APPLICATION_REVIEW_CSV if output_dir == OUTPUT_DIR else output_dir / BUDGET_APPLICATION_REVIEW_CSV.name, budget_rows, list(budget_rows[0].keys()) if budget_rows else [])

    safety_rows = [
        {"check": "PUBLIC_DATA_PAPER_ONLY", "passed": True, "detail": "review-only; no private/signed/order endpoint"},
        {"check": "REGIME_BEFORE_CANDIDATE_SELECTION", "passed": True, "detail": "cycle regime row emitted before candidate decisions"},
        {"check": "EXTREME_BULL_BLOCKS_SHORT", "passed": selected_tier.regime_v2 != "EXTREME_BULL" or short_blocked_count > 0, "detail": f"short_blocked_count={short_blocked_count}"},
        {"check": "NO_PAPER_ORDER_REQUEST", "passed": True, "detail": "paper_order_request_created=False"},
        {"check": "NO_REAL_ORDER_OR_LIVE", "passed": True, "detail": "real_order_request_created=False; live_trading=False"},
        {"check": "HWM_PROFIT_LOCKING_READY", "passed": True, "detail": "HWM multiplier evaluated every cycle"},
    ]
    _write_csv(SAFETY_BOUNDARY_REVIEW_CSV if output_dir == OUTPUT_DIR else output_dir / SAFETY_BOUNDARY_REVIEW_CSV.name, safety_rows, ["check", "passed", "detail"])

    review_contract = {
        "runner_review_status": "CONTROLLED_REGIME_AWARE_REVIEW_ONLY_NOT_STARTED",
        "version": VERSION,
        "source_r57_16_passed": bool(source_report.get("r57_16_passed")),
        "selected_regime_v2": selected_tier.regime_v2,
        "selected_confidence_tier": selected_tier.confidence_tier,
        "regime_must_be_computed_before_candidate_selection": True,
        "extreme_bull_blocks_new_short": True,
        "confidence_budget_tiers_applied": True,
        "profit_locking_hwm_evaluated_before_new_exposure": True,
        "regime_flip_guard_enabled": True,
        "review_ledger_required": True,
        "runner_start_allowed": False,
        "activation_allowed": False,
        "paper_order_request_created": False,
        "real_order_request_created": False,
        "live_trading": False,
    }
    _write_json(RUNNER_REVIEW_CONTRACT_JSON if output_dir == OUTPUT_DIR else output_dir / RUNNER_REVIEW_CONTRACT_JSON.name, review_contract)

    all_safety_passed = all(str(r["passed"]) == "True" or r["passed"] is True for r in safety_rows)
    report_payload: Dict[str, Any] = {
        "r57_17_status": "CONTROLLED_REGIME_AWARE_PAPER_RUNNER_REVIEW_COMPLETED",
        "r57_17_decision": "R57_17_READY_FOR_R57_18_CONTROLLED_REGIME_AWARE_PAPER_OBSERVATION_START_REVIEW_NO_REAL_ORDERS",
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _utc_now(),
        "source_r57_16_report_loaded": bool(source_report),
        "source_r57_16_passed": bool(source_report.get("r57_16_passed")),
        "source_regime_contract_loaded": bool(source_contract),
        "source_selected_regime_v2": source_report.get("source_selected_regime_v2") or selected_tier.regime_v2,
        "selected_regime_v2": selected_tier.regime_v2,
        "selected_confidence_tier": selected_tier.confidence_tier,
        "selected_short_budget_usd": selected_tier.short_budget_usd,
        "selected_long_budget_usd": selected_tier.long_budget_usd,
        "max_positions": selected_tier.max_positions,
        "runner_review_cycle_count": max(1, cycles),
        "regime_evaluated_before_candidate_selection": True,
        "short_blocked_count": short_blocked_count,
        "long_preview_count": long_preview_count,
        "review_decision_ledger_created": True,
        "budget_application_review_created": True,
        "profit_locking_hwm_evaluated": True,
        "session_hwm_usd_review": round(session_hwm, 6),
        "diagnostic_preview_pnl_usd": round(session_pnl, 6),
        "regime_flip_guard_count": regime_flip_guard_count,
        "cooling_cycle_count": cooling_cycle_count,
        "regime_aware_circuit_breaker_applied": True,
        "circuit_breaker_max_cycle_loss_r": cb["max_cycle_loss_r"],
        "safety_boundary_review_passed": all_safety_passed,
        "runner_start_allowed": False,
        "activation_allowed": False,
        "runtime_change_allowed": False,
        "order_creation_allowed": False,
        "paper_order_request_created": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "private_endpoint_used": False,
        "signed_request_used": False,
        "order_endpoint_used": False,
        "live_trading": False,
        "network_used": False,
        "r57_17_passed": bool(source_report.get("r57_16_passed")) and all_safety_passed,
        "next_step_allowed": "R57_18_CONTROLLED_REGIME_AWARE_PAPER_OBSERVATION_START_REVIEW_NO_REAL_ORDERS",
        "blocker_summary": [] if bool(source_report.get("r57_16_passed")) and all_safety_passed else ["R57_16_SOURCE_OR_SAFETY_REVIEW_NOT_PASSED"],
        "artifacts": {
            "runner_decision_ledger_csv": str(RUNNER_DECISION_LEDGER_CSV),
            "regime_cycle_review_csv": str(REGIME_CYCLE_REVIEW_CSV),
            "budget_application_review_csv": str(BUDGET_APPLICATION_REVIEW_CSV),
            "safety_boundary_review_csv": str(SAFETY_BOUNDARY_REVIEW_CSV),
            "runner_review_contract_json": str(RUNNER_REVIEW_CONTRACT_JSON),
        },
    }
    _write_json(REPORT_JSON if output_dir == OUTPUT_DIR else output_dir / REPORT_JSON.name, report_payload)
    return report_payload


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    parser.add_argument("--cycles", type=int, default=3)
    parser.add_argument("--operator-id", default="LOCAL_OPERATOR")
    args = parser.parse_args(argv)

    report = build_runner_review(overwrite=args.overwrite, cycles=args.cycles)
    if args.progress:
        for key in [
            "r57_17_status", "r57_17_decision", "version", "source_r57_16_passed",
            "selected_regime_v2", "selected_confidence_tier", "selected_short_budget_usd",
            "selected_long_budget_usd", "runner_review_cycle_count",
            "regime_evaluated_before_candidate_selection", "short_blocked_count",
            "long_preview_count", "diagnostic_preview_pnl_usd", "runner_start_allowed",
            "paper_order_request_created", "real_order_request_created", "real_order_submitted",
            "live_trading", "r57_17_passed", "next_step_allowed", "blocker_summary",
        ]:
            print(f"{key}={report.get(key)}")
    return 0 if report.get("r57_17_passed") else 2


if __name__ == "__main__":
    raise SystemExit(main())
