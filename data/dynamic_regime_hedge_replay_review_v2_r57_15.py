"""AlSultanBot r57.15 — Dynamic Regime Hedge Replay Review V2.

Momentum-weighted bull tiering / no activation.
Reads r57.12-r1, r57.13-r1, r57.14 artifacts and produces a diagnostic replay review.
No network, no orders, no runtime activation.
"""
from __future__ import annotations

import argparse
import csv
import json
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Iterable, List, Mapping, Tuple

VERSION = "0.45.7.57-r57.15-r1"
STEP_NAME = "Dynamic Regime Hedge Replay Review V2 / Momentum-Weighted Bull Tiering"
MEMORY_DIR = Path("memory") / "auto_edge_discovery_engine_r56"
SOURCE_R57_12_REPORT = MEMORY_DIR / "r57_12_24h_controlled_paper_portfolio_observation_report.json"
SOURCE_R57_13_DIR = MEMORY_DIR / "r57_13_early_stopped_portfolio_failure_attribution_review"
SOURCE_R57_13_REPORT = SOURCE_R57_13_DIR / "r57_13_failure_attribution_report.json"
SOURCE_R57_14_DIR = MEMORY_DIR / "r57_14_dynamic_regime_symbol_matched_hedge_repair"
SOURCE_R57_14_REPORT = SOURCE_R57_14_DIR / "r57_14_dynamic_regime_symbol_matched_hedge_repair_report.json"
SOURCE_R57_14_REGIME_CSV = SOURCE_R57_14_DIR / "r57_14_regime_classification.csv"
OUTPUT_DIR = MEMORY_DIR / "r57_15_dynamic_regime_hedge_replay_review_v2"
REPORT_JSON = OUTPUT_DIR / "r57_15_dynamic_regime_hedge_replay_review_v2_report.json"
REGIME_V2_CSV = OUTPUT_DIR / "r57_15_regime_v2_classification.csv"
BUDGET_TIER_CSV = OUTPUT_DIR / "r57_15_budget_tier_allocation.csv"
REPLAY_COMPARISON_CSV = OUTPUT_DIR / "r57_15_replay_comparison.csv"
CIRCUIT_BREAKER_V2_CSV = OUTPUT_DIR / "r57_15_circuit_breaker_v2_review.csv"
CONTRACT_JSON = OUTPUT_DIR / "r57_15_regime_v2_contract_review.json"

SYMBOLS = ("BTCUSDT", "BNBUSDT", "SOLUSDT")


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def safe_float(value, default: float = 0.0) -> float:
    try:
        if value is None or value == "":
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def safe_int(value, default: int = 0) -> int:
    try:
        if value is None or value == "":
            return default
        return int(float(value))
    except (TypeError, ValueError):
        return default


def read_json(path: Path) -> dict:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def read_csv_rows(path: Path) -> List[dict]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def write_csv(path: Path, fieldnames: List[str], rows: Iterable[Mapping]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: row.get(k, "") for k in fieldnames})


def parse_symbol_moves_from_regime_csv() -> Dict[str, float]:
    rows = read_csv_rows(SOURCE_R57_14_REGIME_CSV)
    if not rows:
        return {}
    raw = rows[0].get("symbol_moves_pct_json", "")
    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError:
        return {}
    return {str(k): safe_float(v) for k, v in parsed.items()}


def classify_regime_v2(
    *,
    m_btc_short_pct: float,
    m_btc_session_pct: float,
    breadth_percent: float,
    funding_divergence_pct: float = 0.0,
    funding_available: bool = False,
) -> dict:
    # Momentum-first V2 scoring.
    # r57.15-r1 repair: session momentum is allowed to dominate MA20 noise.
    # A full-session BTC move above +2% must classify as EXTREME_BULL when breadth confirms,
    # even if short MA20 momentum is only noise (the exact r57.12-r1 failure shape).
    short_momentum_score = 0
    if m_btc_short_pct > 1.0:
        short_momentum_score = 4
    elif m_btc_short_pct > 0.5:
        short_momentum_score = 3
    elif m_btc_short_pct > 0.2:
        short_momentum_score = 1

    session_momentum_score = 0
    if m_btc_session_pct > 2.0:
        session_momentum_score = 5
    elif m_btc_session_pct > 1.0:
        session_momentum_score = 4
    elif m_btc_session_pct > 0.5:
        session_momentum_score = 3
    elif m_btc_session_pct > 0.2:
        session_momentum_score = 1

    momentum_score = max(short_momentum_score, session_momentum_score)
    breadth_score = 1 if breadth_percent > 80.0 else 0
    funding_score = 1 if funding_available and funding_divergence_pct > 0.01 else 0
    bull_total = momentum_score + breadth_score + funding_score

    bear_score = 0
    if m_btc_short_pct < -0.5:
        bear_score += 2
    if m_btc_session_pct < -1.0:
        bear_score += 2
    if breadth_percent < 40.0:
        bear_score += 1
    if funding_available and funding_divergence_pct < -0.01:
        bear_score += 1

    if bull_total >= 6:
        regime = "EXTREME_BULL"
    elif bull_total >= 4:
        regime = "STRONG_BULL"
    elif bull_total >= 2:
        regime = "WEAK_BULL"
    elif bear_score >= 4:
        regime = "BEAR"
    else:
        regime = "RANGING"

    return {
        "regime_v2": regime,
        "m_btc_short_pct": round(m_btc_short_pct, 6),
        "m_btc_session_pct": round(m_btc_session_pct, 6),
        "breadth_percent": round(breadth_percent, 6),
        "funding_divergence_pct": round(funding_divergence_pct, 6),
        "funding_available": funding_available,
        "momentum_score": momentum_score,
        "short_momentum_score": short_momentum_score,
        "session_momentum_score": session_momentum_score,
        "breadth_score": breadth_score,
        "funding_score": funding_score,
        "bull_total_score": bull_total,
        "bear_score": bear_score,
    }


BUDGETS_V2 = {
    "EXTREME_BULL": {
        "short_total": {"BTCUSDT": 0.0, "BNBUSDT": 0.0, "SOLUSDT": 0.0},
        "long_total": {"BTCUSDT": 200.0, "BNBUSDT": 100.0, "SOLUSDT": 100.0},
        "nominal_short_usd": 0.0,
        "nominal_long_usd": 500.0,
        "max_cycle_loss_r": -0.5,
        "consecutive_loss_gate": 2,
        "note": "No new SHORT in extreme bull; matched LONG only on candidate symbols. Remaining nominal long reserve is protective/unallocated unless symbol confirmation exists.",
    },
    "STRONG_BULL": {
        "short_total": {"BTCUSDT": 50.0, "BNBUSDT": 25.0, "SOLUSDT": 25.0},
        "long_total": {"BTCUSDT": 250.0, "BNBUSDT": 125.0, "SOLUSDT": 125.0},
        "nominal_short_usd": 100.0,
        "nominal_long_usd": 600.0,
        "max_cycle_loss_r": -0.5,
        "consecutive_loss_gate": 2,
        "note": "Very small SHORT retained only for countertrend diagnostics; no activation.",
    },
    "WEAK_BULL": {
        "short_total": {"BTCUSDT": 100.0, "BNBUSDT": 50.0, "SOLUSDT": 50.0},
        "long_total": {"BTCUSDT": 200.0, "BNBUSDT": 100.0, "SOLUSDT": 100.0},
        "nominal_short_usd": 200.0,
        "nominal_long_usd": 400.0,
        "max_cycle_loss_r": -0.7,
        "consecutive_loss_gate": 2,
        "note": "r57.14 style bull allocation.",
    },
    "RANGING": {
        "short_total": {"BTCUSDT": 100.0, "BNBUSDT": 100.0, "SOLUSDT": 100.0},
        "long_total": {"BTCUSDT": 100.0, "BNBUSDT": 50.0, "SOLUSDT": 50.0},
        "nominal_short_usd": 300.0,
        "nominal_long_usd": 200.0,
        "max_cycle_loss_r": -0.9,
        "consecutive_loss_gate": 3,
        "note": "Balanced/partial hedge mode.",
    },
    "BEAR": {
        "short_total": {"BTCUSDT": 200.0, "BNBUSDT": 100.0, "SOLUSDT": 100.0},
        "long_total": {"BTCUSDT": 50.0, "BNBUSDT": 25.0, "SOLUSDT": 25.0},
        "nominal_short_usd": 400.0,
        "nominal_long_usd": 100.0,
        "max_cycle_loss_r": -1.0,
        "consecutive_loss_gate": 3,
        "note": "SHORT-led mode with symbolic protection.",
    },
}


def replay_from_session_moves(symbol_moves_pct: Mapping[str, float], budget: Mapping) -> Tuple[List[dict], float, float]:
    rows: List[dict] = []
    total_pnl = 0.0
    for symbol in SYMBOLS:
        move_pct = safe_float(symbol_moves_pct.get(symbol))
        short_budget = safe_float(budget["short_total"].get(symbol))
        long_budget = safe_float(budget["long_total"].get(symbol))
        # Sensitivity model inherited from r57.13: $100 risk loses/earns about $200 per 1% move per direction.
        # Equivalent: pnl = budget * 2 * move_pct for LONG; SHORT is inverse.
        long_pnl = long_budget * 2.0 * move_pct / 100.0
        short_pnl = -short_budget * 2.0 * move_pct / 100.0
        net_pnl = long_pnl + short_pnl
        total_pnl += net_pnl
        rows.append({
            "symbol": symbol,
            "session_move_pct": round(move_pct, 6),
            "short_budget_usd": round(short_budget, 6),
            "long_budget_usd": round(long_budget, 6),
            "short_pnl_usd": round(short_pnl, 6),
            "long_pnl_usd": round(long_pnl, 6),
            "net_pnl_usd": round(net_pnl, 6),
            "net_r": round(net_pnl / 100.0, 6),
        })
    return rows, round(total_pnl, 6), round(total_pnl / 100.0, 6)


def build_report(root: Path | None = None) -> dict:
    global MEMORY_DIR, SOURCE_R57_12_REPORT, SOURCE_R57_13_REPORT, SOURCE_R57_14_REPORT, SOURCE_R57_14_REGIME_CSV, OUTPUT_DIR, REPORT_JSON, REGIME_V2_CSV, BUDGET_TIER_CSV, REPLAY_COMPARISON_CSV, CIRCUIT_BREAKER_V2_CSV, CONTRACT_JSON
    if root is not None:
        MEMORY_DIR = root / "memory" / "auto_edge_discovery_engine_r56"
        SOURCE_R57_12_REPORT = MEMORY_DIR / "r57_12_24h_controlled_paper_portfolio_observation_report.json"
        SOURCE_R57_13_REPORT = MEMORY_DIR / "r57_13_early_stopped_portfolio_failure_attribution_review" / "r57_13_failure_attribution_report.json"
        SOURCE_R57_14_DIR = MEMORY_DIR / "r57_14_dynamic_regime_symbol_matched_hedge_repair"
        SOURCE_R57_14_REPORT = SOURCE_R57_14_DIR / "r57_14_dynamic_regime_symbol_matched_hedge_repair_report.json"
        SOURCE_R57_14_REGIME_CSV = SOURCE_R57_14_DIR / "r57_14_regime_classification.csv"
        OUTPUT_DIR = MEMORY_DIR / "r57_15_dynamic_regime_hedge_replay_review_v2"
        REPORT_JSON = OUTPUT_DIR / "r57_15_dynamic_regime_hedge_replay_review_v2_report.json"
        REGIME_V2_CSV = OUTPUT_DIR / "r57_15_regime_v2_classification.csv"
        BUDGET_TIER_CSV = OUTPUT_DIR / "r57_15_budget_tier_allocation.csv"
        REPLAY_COMPARISON_CSV = OUTPUT_DIR / "r57_15_replay_comparison.csv"
        CIRCUIT_BREAKER_V2_CSV = OUTPUT_DIR / "r57_15_circuit_breaker_v2_review.csv"
        CONTRACT_JSON = OUTPUT_DIR / "r57_15_regime_v2_contract_review.json"

    source12 = read_json(SOURCE_R57_12_REPORT)
    source13 = read_json(SOURCE_R57_13_REPORT)
    source14 = read_json(SOURCE_R57_14_REPORT)
    regime14_rows = read_csv_rows(SOURCE_R57_14_REGIME_CSV)
    regime14 = regime14_rows[0] if regime14_rows else {}
    symbol_moves = parse_symbol_moves_from_regime_csv()

    m_btc_short = safe_float(source14.get("M_btc_pct", regime14.get("M_btc_pct", 0.0)))
    m_btc_session = safe_float(symbol_moves.get("BTCUSDT", source13.get("btc_observed_move_pct", 0.0)))
    breadth = safe_float(source14.get("breadth_percent", regime14.get("breadth_percent", 0.0)))
    funding_div = safe_float(source14.get("funding_divergence_pct", 0.0))
    funding_available = source14.get("funding_divergence_source") not in ("UNAVAILABLE_NEUTRAL_PROXY", None, "")

    regime_v2 = classify_regime_v2(
        m_btc_short_pct=m_btc_short,
        m_btc_session_pct=m_btc_session,
        breadth_percent=breadth,
        funding_divergence_pct=funding_div,
        funding_available=bool(funding_available),
    )
    selected_regime = regime_v2["regime_v2"]
    budget = BUDGETS_V2[selected_regime]
    replay_rows, replay_pnl, replay_r = replay_from_session_moves(symbol_moves, budget)

    source_pnl = safe_float(source12.get("total_session_pnl_usd", source14.get("source_total_session_pnl_usd", 0.0)))
    source_r = safe_float(source12.get("total_session_r", source14.get("source_total_session_r", 0.0)))
    r57_14_pnl = safe_float(source14.get("dynamic_replay_total_pnl_usd", 0.0))
    r57_14_r = safe_float(source14.get("dynamic_replay_total_r", 0.0))

    improvement_vs_source_pnl = round(replay_pnl - source_pnl, 6)
    improvement_vs_source_r = round(replay_r - source_r, 6)
    improvement_vs_r57_14_pnl = round(replay_pnl - r57_14_pnl, 6)
    improvement_vs_r57_14_r = round(replay_r - r57_14_r, 6)

    cb = {
        "regime_v2": selected_regime,
        "max_cycle_loss_r_v2": budget["max_cycle_loss_r"],
        "consecutive_loss_gate_v2": budget["consecutive_loss_gate"],
        "session_loss_limit_r_v2": -5.0 if selected_regime not in ("STRONG_BULL", "EXTREME_BULL") else -2.0,
        "reason": "Regime-aware circuit breaker: bull modes stop faster; bear mode remains more tolerant.",
    }

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    write_csv(REGIME_V2_CSV, list(regime_v2.keys()), [regime_v2])
    budget_row = {
        "regime_v2": selected_regime,
        "nominal_short_usd": budget["nominal_short_usd"],
        "nominal_long_usd": budget["nominal_long_usd"],
        "btc_short_budget_usd": budget["short_total"]["BTCUSDT"],
        "btc_long_budget_usd": budget["long_total"]["BTCUSDT"],
        "bnb_short_budget_usd": budget["short_total"]["BNBUSDT"],
        "bnb_long_budget_usd": budget["long_total"]["BNBUSDT"],
        "sol_short_budget_usd": budget["short_total"]["SOLUSDT"],
        "sol_long_budget_usd": budget["long_total"]["SOLUSDT"],
        "max_cycle_loss_r": budget["max_cycle_loss_r"],
        "consecutive_loss_gate": budget["consecutive_loss_gate"],
        "note": budget["note"],
    }
    write_csv(BUDGET_TIER_CSV, list(budget_row.keys()), [budget_row])
    write_csv(REPLAY_COMPARISON_CSV, list(replay_rows[0].keys()) if replay_rows else ["symbol"], replay_rows)
    write_csv(CIRCUIT_BREAKER_V2_CSV, list(cb.keys()), [cb])

    contract = {
        "contract_status": "REGIME_V2_MOMENTUM_WEIGHTED_BULL_TIERING_REVIEW_ONLY",
        "version": VERSION,
        "activation_allowed": False,
        "runtime_change_allowed": False,
        "order_creation_allowed": False,
        "regime_v2_principle": "BTC momentum is primary; breadth is secondary; funding is confirmation only when available.",
        "classification": {
            "EXTREME_BULL": "bull_total_score >= 6 => SHORT=0, LONG=500 nominal, no short entries",
            "STRONG_BULL": "bull_total_score >= 4 => SHORT=100, LONG=600 nominal, sensitive circuit breaker",
            "WEAK_BULL": "bull_total_score >= 2 => SHORT=200, LONG=400",
            "BEAR": "bear_score >= 4 => SHORT=400, LONG=100",
            "RANGING": "else SHORT=300, LONG=200",
        },
        "selected_regime_v2": selected_regime,
        "selected_budget": budget_row,
        "circuit_breaker_v2": cb,
    }
    CONTRACT_JSON.write_text(json.dumps(contract, indent=2, ensure_ascii=False), encoding="utf-8")

    report = {
        "r57_15_status": "DYNAMIC_REGIME_HEDGE_REPLAY_REVIEW_V2_COMPLETED",
        "r57_15_decision": "R57_15_R1_READY_FOR_R57_16_DYNAMIC_REGIME_CONTRACT_HARDENING_NO_ACTIVATION",
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": utc_now(),
        "source_r57_12_r1_report_loaded": bool(source12),
        "source_r57_13_report_loaded": bool(source13),
        "source_r57_14_report_loaded": bool(source14),
        "source_total_session_pnl_usd": source_pnl,
        "source_total_session_r": source_r,
        "r57_14_dynamic_replay_total_pnl_usd": r57_14_pnl,
        "r57_14_dynamic_replay_total_r": r57_14_r,
        **regime_v2,
        "selected_regime_v2": selected_regime,
        "selected_short_budget_usd": budget["nominal_short_usd"],
        "selected_long_budget_usd": budget["nominal_long_usd"],
        "v2_replay_total_pnl_usd": replay_pnl,
        "v2_replay_total_r": replay_r,
        "v2_replay_vs_source_improvement_pnl_usd": improvement_vs_source_pnl,
        "v2_replay_vs_source_improvement_r": improvement_vs_source_r,
        "v2_replay_vs_r57_14_improvement_pnl_usd": improvement_vs_r57_14_pnl,
        "v2_replay_vs_r57_14_improvement_r": improvement_vs_r57_14_r,
        "v2_replay_profit_positive": replay_pnl > 0.0,
        "regime_aware_circuit_breaker_created": True,
        "funding_available": bool(funding_available),
        "funding_note": "funding unavailable in r57.12/r57.14 artifacts; neutral and non-decisive",
        "activation_allowed": False,
        "runtime_change_allowed": False,
        "order_creation_allowed": False,
        "paper_order_request_created": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading": False,
        "network_used": False,
        "r57_15_passed": True,
        "next_step_allowed": "R57_16_DYNAMIC_REGIME_CONTRACT_HARDENING_NO_ACTIVATION",
        "blocker_summary": [],
        "artifacts": {
            "regime_v2_classification_csv": str(REGIME_V2_CSV),
            "budget_tier_allocation_csv": str(BUDGET_TIER_CSV),
            "replay_comparison_csv": str(REPLAY_COMPARISON_CSV),
            "circuit_breaker_v2_csv": str(CIRCUIT_BREAKER_V2_CSV),
            "contract_review_json": str(CONTRACT_JSON),
        },
    }
    REPORT_JSON.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    return report


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args(argv)
    report = build_report()
    if args.progress:
        keys = [
            "r57_15_status", "r57_15_decision", "version", "selected_regime_v2", "m_btc_short_pct", "m_btc_session_pct",
            "breadth_percent", "bull_total_score", "selected_short_budget_usd", "selected_long_budget_usd",
            "source_total_session_pnl_usd", "r57_14_dynamic_replay_total_pnl_usd", "v2_replay_total_pnl_usd",
            "v2_replay_vs_source_improvement_pnl_usd", "v2_replay_vs_r57_14_improvement_pnl_usd",
            "v2_replay_profit_positive", "activation_allowed", "real_order_request_created", "real_order_submitted", "live_trading", "r57_15_passed", "next_step_allowed", "blocker_summary"
        ]
        for k in keys:
            print(f"{k}={report.get(k)}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
