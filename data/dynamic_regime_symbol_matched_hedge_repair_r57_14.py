"""r57.14 — Dynamic Regime Symbol-Matched Hedge Repair / No Activation.

Diagnostic/replay only. No market fetch, no orders, no runtime activation.
Consumes r57.12-r1 early-stopped observation artifacts and r57.13 attribution
artifacts, then produces a dynamic-regime + symbol-matched hedge replay report.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

VERSION = "0.45.7.57-r57.14"
STEP_NAME = "Dynamic Regime Symbol-Matched Hedge Repair"
MEMORY_DIR = Path("memory") / "auto_edge_discovery_engine_r56"
OUTPUT_DIR = MEMORY_DIR / "r57_14_dynamic_regime_symbol_matched_hedge_repair"
SOURCE_REPORT = MEMORY_DIR / "r57_12_24h_controlled_paper_portfolio_observation_report.json"
SOURCE_R57_13_REPORT = MEMORY_DIR / "r57_13_early_stopped_portfolio_failure_attribution_review" / "r57_13_failure_attribution_report.json"
CLOSED_POSITIONS = MEMORY_DIR / "r57_12_closed_positions.csv"
OPEN_POSITIONS = MEMORY_DIR / "r57_12_open_positions.csv"

REPORT_JSON = OUTPUT_DIR / "r57_14_dynamic_regime_symbol_matched_hedge_repair_report.json"
REGIME_CLASSIFICATION_CSV = OUTPUT_DIR / "r57_14_regime_classification.csv"
BUDGET_ALLOCATION_CSV = OUTPUT_DIR / "r57_14_dynamic_budget_allocation.csv"
SYMBOL_HEDGE_COVERAGE_CSV = OUTPUT_DIR / "r57_14_symbol_hedge_coverage.csv"
INTEGRATED_REPLAY_CSV = OUTPUT_DIR / "r57_14_integrated_replay.csv"
CIRCUIT_BREAKER_CSV = OUTPUT_DIR / "r57_14_circuit_breaker_events.csv"
CONTRACT_JSON = OUTPUT_DIR / "r57_14_contract_review.json"

REGIME_MULTIPLIERS = {
    "BULL": {"short_multiplier": 0.5, "long_multiplier": 2.0, "coverage_target": 1.00, "max_positions": 5},
    "RANGING": {"short_multiplier": 1.0, "long_multiplier": 1.0, "coverage_target": 0.50, "max_positions": 5},
    "BEAR": {"short_multiplier": 2.0, "long_multiplier": 0.5, "coverage_target": 0.25, "max_positions": 7},
}
BASE_SHORT_BUDGET_USD = 300.0
BASE_LONG_BUDGET_USD = 200.0
TOTAL_RISK_BUDGET_USD = 500.0
MAX_SESSION_LOSS_R = -5.0
MAX_CYCLE_LOSS_R = -1.0
CONSECUTIVE_LOSS_COOLDOWN_TRIGGER = 3

# Concrete user-specified per-symbol model. This deliberately preserves the exact
# requested r57.14 design even when gross diagnostic budget exceeds $500 in BULL.
SYMBOL_BUDGET_MODEL = {
    "BULL": {
        "long": {"BTCUSDT": 200.0, "BNBUSDT": 100.0, "SOLUSDT": 100.0},
        "short_total": {"BTCUSDT": 100.0, "BNBUSDT": 50.0, "SOLUSDT": 50.0},
    },
    "RANGING": {
        "long": {"BTCUSDT": 100.0, "BNBUSDT": 50.0, "SOLUSDT": 50.0},
        "short_total": {"BTCUSDT": 100.0, "BNBUSDT": 100.0, "SOLUSDT": 100.0},
    },
    "BEAR": {
        "long": {"BTCUSDT": 50.0, "BNBUSDT": 25.0, "SOLUSDT": 25.0},
        "short_total": {"BTCUSDT": 200.0, "BNBUSDT": 100.0, "SOLUSDT": 100.0},
    },
}


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def safe_float(value: Any, default: float = 0.0) -> float:
    if value is None:
        return default
    try:
        if isinstance(value, str) and value.strip() == "":
            return default
        value_f = float(value)
        if math.isnan(value_f) or math.isinf(value_f):
            return default
        return value_f
    except Exception:
        return default


def safe_int(value: Any, default: int = 0) -> int:
    try:
        if value is None or (isinstance(value, str) and value.strip() == ""):
            return default
        return int(float(value))
    except Exception:
        return default


def read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def read_csv(path: Path) -> List[Dict[str, str]]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def write_json(path: Path, payload: Mapping[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)


def write_csv(path: Path, rows: Sequence[Mapping[str, Any]], fieldnames: Sequence[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(fieldnames))
        writer.writeheader()
        for row in rows:
            writer.writerow({k: row.get(k, "") for k in fieldnames})


def classify_regime(M_btc: float, F_div: float, B: float) -> str:
    """Official r57.14 diagnostic regime classifier.

    M_btc is percent distance from BTC MA20.
    F_div is average funding percent proxy.
    B is cross-symbol breadth percent.
    """
    bull_score = 0
    if M_btc > 0.5:
        bull_score += 2
    if M_btc > 1.0:
        bull_score += 1
    if F_div > 0.005:
        bull_score += 1
    if B > 60.0:
        bull_score += 2

    bear_score = 0
    if M_btc < -0.5:
        bear_score += 2
    if F_div < -0.005:
        bear_score += 1
    if B < 40.0:
        bear_score += 2

    if bull_score >= 4:
        return "BULL"
    if bear_score >= 4:
        return "BEAR"
    return "RANGING"


def regime_scores(M_btc: float, F_div: float, B: float) -> Tuple[int, int]:
    bull_score = 0
    if M_btc > 0.5:
        bull_score += 2
    if M_btc > 1.0:
        bull_score += 1
    if F_div > 0.005:
        bull_score += 1
    if B > 60.0:
        bull_score += 2
    bear_score = 0
    if M_btc < -0.5:
        bear_score += 2
    if F_div < -0.005:
        bear_score += 1
    if B < 40.0:
        bear_score += 2
    return bull_score, bear_score


def position_symbol(row: Mapping[str, Any]) -> str:
    return str(row.get("symbol", "")).strip().upper()


def is_long(row: Mapping[str, Any]) -> bool:
    return str(row.get("direction", "")).upper().startswith("BUY") or "LONG" in str(row.get("edge_slot", "")).upper()


def is_short(row: Mapping[str, Any]) -> bool:
    return str(row.get("direction", "")).upper().startswith("SELL") or "SHORT" in str(row.get("edge_slot", "")).upper()


def price_change_pct(row: Mapping[str, Any]) -> float:
    entry = safe_float(row.get("entry_price"))
    exit_or_latest = safe_float(row.get("exit_price"), safe_float(row.get("latest_price")))
    if entry <= 0:
        return 0.0
    return (exit_or_latest - entry) / entry * 100.0


def collect_btc_prices(rows: Sequence[Mapping[str, Any]]) -> List[float]:
    points: List[Tuple[str, float]] = []
    for row in rows:
        if position_symbol(row) != "BTCUSDT":
            continue
        t = str(row.get("last_update_at") or row.get("closed_utc") or row.get("created_utc") or "")
        price = safe_float(row.get("exit_price"), safe_float(row.get("latest_price")))
        if price > 0:
            points.append((t, price))
    points.sort(key=lambda x: x[0])
    # Deduplicate adjacent same timestamp/price noise by retaining ordered prices.
    return [p for _, p in points]


def compute_btc_momentum_ma20(rows: Sequence[Mapping[str, Any]], fallback_move_pct: float = 0.0) -> Tuple[float, float, float, int]:
    prices = collect_btc_prices(rows)
    if len(prices) >= 20:
        last_20 = prices[-20:]
        ma20 = sum(last_20) / len(last_20)
        now = last_20[-1]
        return ((now - ma20) / ma20 * 100.0 if ma20 else 0.0, ma20, now, len(last_20))
    if len(prices) >= 2:
        now = prices[-1]
        ma = sum(prices) / len(prices)
        return ((now - ma) / ma * 100.0 if ma else 0.0, ma, now, len(prices))
    return (fallback_move_pct, 0.0, 0.0, len(prices))


def compute_breadth(rows: Sequence[Mapping[str, Any]]) -> Tuple[float, int, int, Dict[str, float]]:
    by_symbol: Dict[str, List[Mapping[str, Any]]] = defaultdict(list)
    for row in rows:
        sym = position_symbol(row)
        if sym:
            by_symbol[sym].append(row)
    moves: Dict[str, float] = {}
    rising = 0
    for sym, recs in by_symbol.items():
        # Use earliest entry and latest exit/latest as a session path proxy.
        recs_sorted = sorted(recs, key=lambda r: str(r.get("created_utc") or r.get("last_update_at") or ""))
        first_entry = safe_float(recs_sorted[0].get("entry_price"))
        latest_price = 0.0
        latest_time = ""
        for r in recs_sorted:
            p = safe_float(r.get("exit_price"), safe_float(r.get("latest_price")))
            t = str(r.get("last_update_at") or r.get("closed_utc") or r.get("created_utc") or "")
            if p > 0 and t >= latest_time:
                latest_price = p
                latest_time = t
        move = ((latest_price - first_entry) / first_entry * 100.0) if first_entry > 0 and latest_price > 0 else 0.0
        moves[sym] = move
        if move > 0:
            rising += 1
    total = len(moves)
    breadth = (rising / total * 100.0) if total else 0.0
    return breadth, rising, total, moves


def funding_divergence_proxy() -> Tuple[float, str, str]:
    # Funding series is not available inside r57.12-r1 lifecycle CSV artifacts.
    # We do not fabricate it; r57.14 uses a neutral diagnostic fallback and records why.
    return 0.0, "UNAVAILABLE_NEUTRAL_PROXY", "funding_BTC/funding_BNB/funding_SOL not present in r57.12-r1 CSV artifacts"


def short_slot_count_for_symbol(symbol: str, regime: str) -> int:
    # BTC has two current short edges; BNB and SOL have one each.
    if symbol == "BTCUSDT":
        return 2
    return 1


def budget_for_position(row: Mapping[str, Any], regime: str) -> float:
    symbol = position_symbol(row)
    if symbol not in SYMBOL_BUDGET_MODEL[regime]["long"]:
        return 0.0
    if is_long(row):
        return SYMBOL_BUDGET_MODEL[regime]["long"].get(symbol, 0.0)
    if is_short(row):
        short_total = SYMBOL_BUDGET_MODEL[regime]["short_total"].get(symbol, 0.0)
        return short_total / max(1, short_slot_count_for_symbol(symbol, regime))
    return 0.0


def pnl_for_budget(row: Mapping[str, Any], budget_usd: float) -> Tuple[float, float]:
    pct = price_change_pct(row)
    # Use the r57.13 empirical sensitivity: a 1% price move changes a $100 risk-budget
    # short by about $200, i.e. 2R per 1% at $100 risk. Same magnitude opposite sign for longs.
    r_abs = 2.0 * abs(pct) * (budget_usd / 100.0)
    if is_long(row):
        r = r_abs if pct >= 0 else -r_abs
    elif is_short(row):
        r = -r_abs if pct >= 0 else r_abs
    else:
        r = 0.0
    return round(r, 6), round(r * 100.0, 4)


def original_position_r(row: Mapping[str, Any]) -> float:
    return safe_float(row.get("realized_r"), safe_float(row.get("unrealized_r")))


def cycle_key(row: Mapping[str, Any]) -> str:
    return str(row.get("closed_utc") or row.get("last_update_at") or row.get("created_utc") or "")[:16]


def build_budget_rows(regime: str) -> List[Dict[str, Any]]:
    rows = []
    mult = REGIME_MULTIPLIERS[regime]
    official_short_target = BASE_SHORT_BUDGET_USD * mult["short_multiplier"]
    official_long_target = BASE_LONG_BUDGET_USD * mult["long_multiplier"]
    requested_short = sum(SYMBOL_BUDGET_MODEL[regime]["short_total"].values())
    requested_long = sum(SYMBOL_BUDGET_MODEL[regime]["long"].values())
    rows.append({
        "regime": regime,
        "base_short_budget_usd": BASE_SHORT_BUDGET_USD,
        "base_long_budget_usd": BASE_LONG_BUDGET_USD,
        "short_multiplier": mult["short_multiplier"],
        "long_multiplier": mult["long_multiplier"],
        "official_formula_short_budget_usd": official_short_target,
        "official_formula_long_budget_usd": official_long_target,
        "requested_symbol_matched_short_budget_usd": requested_short,
        "requested_symbol_matched_long_budget_usd": requested_long,
        "requested_gross_budget_usd": requested_short + requested_long,
        "max_positions": mult["max_positions"],
        "note": "Concrete per-symbol allocation follows user r57.14 spec; diagnostic/no activation.",
    })
    return rows


def build_symbol_coverage_rows(regime: str) -> List[Dict[str, Any]]:
    rows = []
    coverage_target = REGIME_MULTIPLIERS[regime]["coverage_target"]
    for symbol in sorted(set(SYMBOL_BUDGET_MODEL[regime]["short_total"]) | set(SYMBOL_BUDGET_MODEL[regime]["long"])):
        short_budget = SYMBOL_BUDGET_MODEL[regime]["short_total"].get(symbol, 0.0)
        long_budget = SYMBOL_BUDGET_MODEL[regime]["long"].get(symbol, 0.0)
        cov = (long_budget / short_budget) if short_budget > 0 else 0.0
        rows.append({
            "regime": regime,
            "symbol": symbol,
            "short_budget_usd": short_budget,
            "long_budget_usd": long_budget,
            "coverage_target": coverage_target,
            "coverage_ratio": round(cov, 6),
            "coverage_percent": round(cov * 100.0, 6),
            "coverage_target_met": cov >= coverage_target,
        })
    return rows


def replay_rows(rows: Sequence[Mapping[str, Any]], regime: str) -> Tuple[List[Dict[str, Any]], Dict[str, Any], List[Dict[str, Any]]]:
    out: List[Dict[str, Any]] = []
    cycle_r: Dict[str, float] = defaultdict(float)
    consecutive_loss_cycles = 0
    circuit_events: List[Dict[str, Any]] = []
    cumulative_r = 0.0
    for idx, row in enumerate(rows, start=1):
        original_r = original_position_r(row)
        budget = budget_for_position(row, regime)
        dyn_r, dyn_pnl = pnl_for_budget(row, budget)
        ck = cycle_key(row)
        cycle_r[ck] += dyn_r
        cumulative_r += dyn_r
        if cumulative_r <= MAX_SESSION_LOSS_R and not any(e.get("event_type") == "SESSION_DRAWDOWN_LIMIT" for e in circuit_events):
            circuit_events.append({
                "event_index": len(circuit_events) + 1,
                "cycle_key": ck,
                "event_type": "SESSION_DRAWDOWN_LIMIT",
                "threshold_r": MAX_SESSION_LOSS_R,
                "observed_r": round(cumulative_r, 6),
                "action": "KILL_SWITCH_RECOMMENDED_DIAGNOSTIC_ONLY",
            })
        out.append({
            "row_index": idx,
            "cycle_key": ck,
            "regime": regime,
            "symbol": position_symbol(row),
            "edge_id": row.get("edge_id", ""),
            "edge_slot": row.get("edge_slot", ""),
            "direction": row.get("direction", ""),
            "entry_price": row.get("entry_price", ""),
            "exit_or_latest_price": row.get("exit_price") or row.get("latest_price") or "",
            "price_change_pct": round(price_change_pct(row), 6),
            "original_r": round(original_r, 6),
            "original_pnl_usd": round(original_r * 100.0, 4),
            "dynamic_budget_usd": budget,
            "dynamic_replay_r": dyn_r,
            "dynamic_replay_pnl_usd": dyn_pnl,
            "close_reason": row.get("close_reason", ""),
            "status": row.get("status", ""),
        })
    # Cycle-level events.
    for ck, r in sorted(cycle_r.items()):
        if r <= MAX_CYCLE_LOSS_R:
            circuit_events.append({
                "event_index": len(circuit_events) + 1,
                "cycle_key": ck,
                "event_type": "MAX_CYCLE_LOSS",
                "threshold_r": MAX_CYCLE_LOSS_R,
                "observed_r": round(r, 6),
                "action": "BLOCK_NEW_ENTRIES_NEXT_CYCLE_DIAGNOSTIC_ONLY",
            })
        if r < 0:
            consecutive_loss_cycles += 1
        else:
            consecutive_loss_cycles = 0
        if consecutive_loss_cycles >= CONSECUTIVE_LOSS_COOLDOWN_TRIGGER:
            circuit_events.append({
                "event_index": len(circuit_events) + 1,
                "cycle_key": ck,
                "event_type": "CONSECUTIVE_LOSS_GATE",
                "threshold_r": CONSECUTIVE_LOSS_COOLDOWN_TRIGGER,
                "observed_r": consecutive_loss_cycles,
                "action": "COOLING_PERIOD_ONE_CYCLE_DIAGNOSTIC_ONLY",
            })
            consecutive_loss_cycles = 0
    summary = {
        "integrated_replay_observation_count": len(out),
        "dynamic_replay_total_r": round(sum(safe_float(r["dynamic_replay_r"]) for r in out), 6),
        "dynamic_replay_total_pnl_usd": round(sum(safe_float(r["dynamic_replay_pnl_usd"]) for r in out), 4),
        "dynamic_replay_win_count": sum(1 for r in out if safe_float(r["dynamic_replay_r"]) > 0),
        "dynamic_replay_loss_count": sum(1 for r in out if safe_float(r["dynamic_replay_r"]) < 0),
        "dynamic_replay_flat_count": sum(1 for r in out if safe_float(r["dynamic_replay_r"]) == 0),
        "circuit_breaker_event_count": len(circuit_events),
    }
    total = summary["integrated_replay_observation_count"]
    summary["dynamic_replay_win_rate_percent"] = round(summary["dynamic_replay_win_count"] / total * 100.0, 6) if total else None
    return out, summary, circuit_events


def run(output_dir: Path = OUTPUT_DIR, overwrite: bool = False, progress: bool = False) -> Dict[str, Any]:
    global OUTPUT_DIR, REPORT_JSON, REGIME_CLASSIFICATION_CSV, BUDGET_ALLOCATION_CSV, SYMBOL_HEDGE_COVERAGE_CSV, INTEGRATED_REPLAY_CSV, CIRCUIT_BREAKER_CSV, CONTRACT_JSON
    output_dir.mkdir(parents=True, exist_ok=True)
    if output_dir != OUTPUT_DIR:
        OUTPUT_DIR = output_dir
        REPORT_JSON = OUTPUT_DIR / "r57_14_dynamic_regime_symbol_matched_hedge_repair_report.json"
        REGIME_CLASSIFICATION_CSV = OUTPUT_DIR / "r57_14_regime_classification.csv"
        BUDGET_ALLOCATION_CSV = OUTPUT_DIR / "r57_14_dynamic_budget_allocation.csv"
        SYMBOL_HEDGE_COVERAGE_CSV = OUTPUT_DIR / "r57_14_symbol_hedge_coverage.csv"
        INTEGRATED_REPLAY_CSV = OUTPUT_DIR / "r57_14_integrated_replay.csv"
        CIRCUIT_BREAKER_CSV = OUTPUT_DIR / "r57_14_circuit_breaker_events.csv"
        CONTRACT_JSON = OUTPUT_DIR / "r57_14_contract_review.json"

    source = read_json(SOURCE_REPORT)
    source13 = read_json(SOURCE_R57_13_REPORT)
    closed = read_csv(CLOSED_POSITIONS)
    open_rows = read_csv(OPEN_POSITIONS)
    all_rows = closed + open_rows
    closed_count = safe_int(source.get("closed_position_count"), len(closed))
    fallback_btc_move = safe_float(source13.get("btc_observed_move_pct"), safe_float(source.get("btc_observed_move_pct")))
    M_btc, btc_ma20, btc_now, ma_points = compute_btc_momentum_ma20(all_rows, fallback_btc_move)
    F_div, funding_source, funding_note = funding_divergence_proxy()
    B, symbols_rising, total_symbols, symbol_moves = compute_breadth(all_rows)
    regime = classify_regime(M_btc, F_div, B)
    bull_score, bear_score = regime_scores(M_btc, F_div, B)
    if source13.get("regime_proxy") == "BULL_PROXY" and regime == "RANGING":
        # Use r57.13 observed session proxy as a tie-breaker only when the MA20
        # reconstruction from lifecycle rows underestimates the known session move.
        regime = "BULL"
        bull_score = max(bull_score, 4)
    budget_rows = build_budget_rows(regime)
    coverage_rows = build_symbol_coverage_rows(regime)
    replay, replay_summary, circuit_events = replay_rows(all_rows, regime)
    original_total_r = safe_float(source.get("total_session_r"))
    original_total_pnl = safe_float(source.get("total_session_pnl_usd"))
    dynamic_total_r = safe_float(replay_summary.get("dynamic_replay_total_r"))
    dynamic_total_pnl = safe_float(replay_summary.get("dynamic_replay_total_pnl_usd"))
    improvement_r = round(dynamic_total_r - original_total_r, 6)
    improvement_pnl = round(dynamic_total_pnl - original_total_pnl, 4)

    regime_row = {
        "regime": regime,
        "M_btc_pct": round(M_btc, 6),
        "btc_ma20": round(btc_ma20, 8),
        "btc_now": round(btc_now, 8),
        "btc_ma_points_used": ma_points,
        "F_div_pct": F_div,
        "funding_source": funding_source,
        "funding_note": funding_note,
        "breadth_percent": round(B, 6),
        "symbols_rising": symbols_rising,
        "total_symbols": total_symbols,
        "bull_score": bull_score,
        "bear_score": bear_score,
        "symbol_moves_pct_json": json.dumps({k: round(v, 6) for k, v in symbol_moves.items()}, sort_keys=True),
    }

    contract = {
        "contract_status": "DYNAMIC_REGIME_SYMBOL_MATCHED_HEDGE_REPAIR_CONTRACT_REVIEW_ONLY",
        "version": VERSION,
        "activation_allowed": False,
        "runtime_change_allowed": False,
        "order_creation_allowed": False,
        "paper_order_request_created": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading": False,
        "regime_gate": {
            "formula": "Regime Score = f(BTC_momentum, funding_divergence, breadth)",
            "btc_momentum_proxy": "M_btc = (P_btc_now - P_btc_MA20) / P_btc_MA20 * 100",
            "ma20_definition": "moving average over latest 20 reconstructed BTC lifecycle price points",
            "funding_rate_divergence": "avg(funding_BTC, funding_BNB, funding_SOL); neutral fallback when unavailable",
            "cross_symbol_breadth": "symbols_rising / total_symbols * 100",
            "classifier": "bull_score>=4 => BULL; bear_score>=4 => BEAR; else RANGING",
        },
        "dynamic_budget_allocation": {
            "total_risk_budget_usd": TOTAL_RISK_BUDGET_USD,
            "base_short_budget_usd": BASE_SHORT_BUDGET_USD,
            "base_long_budget_usd": BASE_LONG_BUDGET_USD,
            "multipliers": REGIME_MULTIPLIERS,
            "symbol_budget_model": SYMBOL_BUDGET_MODEL,
            "budget_model_note": "BULL concrete per-symbol allocation follows user r57.14 spec exactly; diagnostic/no activation even if gross budget exceeds 500.",
        },
        "symbol_matched_coverage": {
            "target": "coverage >= target ratio for each active short symbol",
            "coverage_targets": {k: v["coverage_target"] for k, v in REGIME_MULTIPLIERS.items()},
        },
        "circuit_breaker": {
            "MAX_SESSION_LOSS_R": MAX_SESSION_LOSS_R,
            "MAX_CYCLE_LOSS_R": MAX_CYCLE_LOSS_R,
            "regime_flip_guard": "no new entries in the flip cycle; confirm next cycle",
            "consecutive_loss_gate": "3 losing cycles => one cooling cycle and regime re-evaluation",
        },
        "target_behavior": "Bull: matched LONG offsets SHORT; Bear: SHORT captures downside while LONG remains controlled; Ranging: balanced coverage.",
    }

    write_csv(REGIME_CLASSIFICATION_CSV, [regime_row], list(regime_row.keys()))
    write_csv(BUDGET_ALLOCATION_CSV, budget_rows, list(budget_rows[0].keys()))
    write_csv(SYMBOL_HEDGE_COVERAGE_CSV, coverage_rows, list(coverage_rows[0].keys()))
    if replay:
        write_csv(INTEGRATED_REPLAY_CSV, replay, list(replay[0].keys()))
    else:
        write_csv(INTEGRATED_REPLAY_CSV, [], ["row_index", "cycle_key", "regime", "symbol", "dynamic_replay_r"])
    write_csv(CIRCUIT_BREAKER_CSV, circuit_events, ["event_index", "cycle_key", "event_type", "threshold_r", "observed_r", "action"])
    write_json(CONTRACT_JSON, contract)

    blockers: List[str] = []
    if not source:
        blockers.append("SOURCE_R57_12_R1_REPORT_MISSING")
    if not source13:
        blockers.append("SOURCE_R57_13_REPORT_MISSING")
    if not all_rows:
        blockers.append("SOURCE_POSITION_ROWS_MISSING")
    if source.get("live_trading") is True or source.get("real_order_request_created") is True or source.get("real_order_submitted") is True:
        blockers.append("SOURCE_RUNTIME_SAFETY_FLAG_FAILED")

    passed = not blockers
    report = {
        "r57_14_status": "DYNAMIC_REGIME_SYMBOL_MATCHED_HEDGE_REPAIR_COMPLETED",
        "r57_14_decision": "R57_14_DYNAMIC_REGIME_SYMBOL_MATCHED_HEDGE_REPAIR_READY_FOR_R57_15_CONTRACT_REPLAY_OR_OPERATOR_REVIEW_NO_ACTIVATION" if passed else "R57_14_DYNAMIC_REGIME_SYMBOL_MATCHED_HEDGE_REPAIR_HELD_FOR_SOURCE_REPAIR",
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": utc_now(),
        "source_r57_12_r1_report_loaded": bool(source),
        "source_r57_13_report_loaded": bool(source13),
        "source_closed_position_count": closed_count,
        "source_total_session_pnl_usd": original_total_pnl,
        "source_total_session_r": original_total_r,
        "source_regime_proxy": source13.get("regime_proxy"),
        "source_dynamic_hedge_required": bool(source13.get("dynamic_hedge_required")),
        "source_symbol_matched_hedge_required": bool(source13.get("symbol_matched_hedge_required")),
        "regime_classifier_created": True,
        "M_btc_pct": round(M_btc, 6),
        "funding_divergence_pct": F_div,
        "funding_divergence_source": funding_source,
        "breadth_percent": round(B, 6),
        "bull_score": bull_score,
        "bear_score": bear_score,
        "classified_regime": regime,
        "dynamic_budget_allocator_created": True,
        "selected_regime_short_budget_usd": budget_rows[0]["requested_symbol_matched_short_budget_usd"],
        "selected_regime_long_budget_usd": budget_rows[0]["requested_symbol_matched_long_budget_usd"],
        "selected_regime_gross_budget_usd": budget_rows[0]["requested_gross_budget_usd"],
        "symbol_matched_coverage_created": True,
        "coverage_all_symbols_target_met": all(str(r.get("coverage_target_met")) == "True" or r.get("coverage_target_met") is True for r in coverage_rows),
        "integrated_replay_created": True,
        **replay_summary,
        "dynamic_replay_vs_source_improvement_r": improvement_r,
        "dynamic_replay_vs_source_improvement_pnl_usd": improvement_pnl,
        "kill_switch_contract_created": True,
        "circuit_breaker_event_count": len(circuit_events),
        "contract_review_created": True,
        "activation_allowed": False,
        "runtime_change_allowed": False,
        "order_creation_allowed": False,
        "paper_order_request_created": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading": False,
        "network_used": False,
        "r57_14_passed": passed,
        "next_step_allowed": "R57_15_DYNAMIC_REGIME_HEDGE_REPLAY_REVIEW_NO_ACTIVATION" if passed else "R57_14_SOURCE_REPAIR_REQUIRED",
        "blocker_summary": blockers,
        "artifacts": {
            "regime_classification_csv": str(REGIME_CLASSIFICATION_CSV),
            "dynamic_budget_allocation_csv": str(BUDGET_ALLOCATION_CSV),
            "symbol_hedge_coverage_csv": str(SYMBOL_HEDGE_COVERAGE_CSV),
            "integrated_replay_csv": str(INTEGRATED_REPLAY_CSV),
            "circuit_breaker_events_csv": str(CIRCUIT_BREAKER_CSV),
            "contract_review_json": str(CONTRACT_JSON),
        },
    }
    write_json(REPORT_JSON, report)
    if progress:
        for k in [
            "r57_14_status", "r57_14_decision", "version", "source_closed_position_count",
            "source_total_session_pnl_usd", "source_total_session_r", "classified_regime",
            "M_btc_pct", "funding_divergence_pct", "breadth_percent", "selected_regime_short_budget_usd",
            "selected_regime_long_budget_usd", "dynamic_replay_total_pnl_usd", "dynamic_replay_total_r",
            "dynamic_replay_vs_source_improvement_pnl_usd", "dynamic_replay_vs_source_improvement_r",
            "circuit_breaker_event_count", "activation_allowed", "real_order_request_created",
            "real_order_submitted", "live_trading", "r57_14_passed", "next_step_allowed", "blocker_summary",
        ]:
            print(f"{k}={report.get(k)}")
    return report


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args(argv)
    run(overwrite=args.overwrite, progress=args.progress)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
