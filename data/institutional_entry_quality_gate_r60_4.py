
from __future__ import annotations

"""
r60.4 — Entry Quality Gate v2 / Institutional Entry Approval

No Runtime / No Orders

Purpose:
- Consume r60.1 market snapshot, r60.2 regime snapshot, r60.3 signal scores.
- Convert raw signal strength into institutional entry approval decisions.
- Do NOT start a runner.
- Do NOT open paper positions.
- Do NOT create paper or real order requests.
- Do NOT use private endpoints, signed requests, account endpoints, or API keys.

This gate is stricter than r60.3:
- A strong signal can still be blocked if there are signal blockers.
- A strong signal can still be blocked by overbought/chasing, spread, book pressure, taker pressure, or regime mismatch.
"""

import argparse
import csv
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List

VERSION = "0.45.7.60-r60.4"
STEP_NAME = "Entry Quality Gate v2 / Institutional Entry Approval"

R60_ROOT = Path("memory/institutional_runner_v2")
MARKET_SNAPSHOT_PATH = R60_ROOT / "r60_1_market_snapshot_latest.json"
REGIME_SNAPSHOT_PATH = R60_ROOT / "r60_2_regime_snapshot_latest.json"
SIGNAL_SCORES_PATH = R60_ROOT / "r60_3_signal_scores_latest.json"
ENTRY_GATE_JSON_PATH = R60_ROOT / "r60_4_entry_gate_latest.json"
ENTRY_GATE_CSV_PATH = R60_ROOT / "r60_4_entry_gate_latest.csv"
ENTRY_GATE_HISTORY_CSV_PATH = R60_ROOT / "r60_4_entry_gate_history.csv"
SOURCE_OF_TRUTH_PATH = R60_ROOT / "r60_4_source_of_truth.json"

BULL_REGIMES = {"BULL", "EXTREME_BULL"}
BEAR_REGIMES = {"BEAR", "EXTREME_BEAR"}

ENTRY_APPROVAL_MIN_SCORE = 6
MAX_SPREAD_BPS_BY_EDGE = {
    "TREND_BULL_LONG": 2.5,
    "VOLATILITY_PULLBACK": 3.0,
    "FUNDING_SHORT": 2.5,
}
MAX_RSI_LONG = 82.0
MIN_RSI_LONG = 38.0
MAX_RSI_PULLBACK = 84.0
MIN_RSI_PULLBACK = 40.0
MIN_RSI_SHORT = 20.0
MAX_RSI_SHORT = 60.0
MAX_CHASE_1M_LONG_PERCENT = 0.75
MAX_CHASE_1M_PULLBACK_PERCENT = 0.90
MAX_CHASE_1M_SHORT_PERCENT = 0.75
MIN_BOOK_LONG = 0.45
MIN_BOOK_TREND_LONG = 0.50
MAX_BOOK_SHORT = 0.55
MIN_TAKER_LONG = 0.50
MIN_TAKER_PULLBACK = 0.55
MAX_TAKER_SHORT = 0.50
MIN_REWARD_ROOM_COST_MULTIPLE = 2.0
REFERENCE_ROUND_TRIP_COST_BPS = 11.0


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def governance_locks() -> Dict[str, object]:
    return {
        "public_data_only": True,
        "paper_only": True,
        "api_key_required": False,
        "api_key_used": False,
        "real_credentials_loaded": False,
        "private_endpoint_used": False,
        "signed_request_used": False,
        "account_endpoint_used": False,
        "order_endpoint_used": False,
        "withdrawal_endpoint_used": False,
        "paper_order_request_created": False,
        "paper_position_created": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading": False,
        "budget_expansion_allowed_now": False,
        "leverage_enabled": False,
        "runtime_publish_allowed": False,
        "runner_execution_started": False,
        "paper_runtime_started": False,
        "r60_runtime_start_allowed": False,
        "network_used": False,
    }


def _read_json(path: Path) -> dict:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _write_json(path: Path, payload: Dict[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")


def _f(value, default: float = 0.0) -> float:
    try:
        if value is None:
            return default
        return float(value)
    except Exception:
        return default


def _indicator(edge_score: dict, key: str, default: float = 0.0) -> float:
    return _f((edge_score.get("indicator_snapshot") or {}).get(key), default)


def _market_feature(market: dict, symbol: str, key: str, default: float = 0.0) -> float:
    return _f(
        market.get("symbol_snapshots", {})
        .get(symbol, {})
        .get("feature_summary", {})
        .get(key),
        default,
    )


def _add_block(condition: bool, code: str, blocks: List[str]) -> None:
    if condition:
        blocks.append(code)


def _add_pass(condition: bool, code: str, passes: List[str]) -> None:
    if condition:
        passes.append(code)


def reward_room_bps(edge_score: dict, market: dict) -> float:
    symbol = edge_score.get("symbol")
    edge_type = edge_score.get("edge_type")
    direction = edge_score.get("direction")
    last_price = _market_feature(market, symbol, "last_price", 0.0)
    # r60.1 feature summary does not expose high/low directly. Use NATR and multi-TF return as conservative room proxy.
    natr_1h = _indicator(edge_score, "natr_1h_percent", _market_feature(market, symbol, "natr_1h_percent", 0.0))
    natr_5m = _indicator(edge_score, "natr_5m_percent", _market_feature(market, symbol, "natr_5m_percent", 0.0))
    r15m = abs(_indicator(edge_score, "return_15m_window_percent"))
    r1h = abs(_indicator(edge_score, "return_1h_window_percent"))
    room_percent = max(natr_1h * 0.40, natr_5m * 1.5, r15m * 0.35, r1h * 0.20)
    return room_percent * 100.0


def evaluate_entry(edge_score: dict, market: dict, regime: dict) -> dict:
    symbol = edge_score.get("symbol")
    edge_type = edge_score.get("edge_type")
    direction = edge_score.get("direction")
    resolved_regime = regime.get("resolved_regime", "UNKNOWN")
    signal_score = int(edge_score.get("signal_score", 0) or 0)
    signal_tier = edge_score.get("signal_tier", "WEAK")
    signal_blockers = list(edge_score.get("signal_blocker_codes", []) or [])

    rsi = _indicator(edge_score, "rsi_proxy", 50.0)
    macd = _indicator(edge_score, "macd_hist_proxy", 0.0)
    bb = _indicator(edge_score, "bollinger_position_proxy", 0.5)
    r1m = _indicator(edge_score, "return_1m_window_percent", 0.0)
    r5m = _indicator(edge_score, "return_5m_window_percent", 0.0)
    r15m = _indicator(edge_score, "return_15m_window_percent", 0.0)
    r1h = _indicator(edge_score, "return_1h_window_percent", 0.0)
    spread_bps = _indicator(edge_score, "spread_bps", 999.0)
    book_imbalance = _indicator(edge_score, "book_imbalance", 0.5)
    taker_buy_ratio = _indicator(edge_score, "taker_buy_ratio", 0.5)
    rs_btc = _indicator(edge_score, "relative_strength_vs_btc_24h", 0.0)
    room_bps = reward_room_bps(edge_score, market)
    max_spread_bps = MAX_SPREAD_BPS_BY_EDGE.get(edge_type, 2.5)
    min_room_bps = REFERENCE_ROUND_TRIP_COST_BPS * MIN_REWARD_ROOM_COST_MULTIPLE

    hard_blocks: List[str] = []
    soft_blocks: List[str] = []
    pass_codes: List[str] = []

    _add_pass(signal_score >= ENTRY_APPROVAL_MIN_SCORE, "SIGNAL_SCORE_MIN_PASSED", pass_codes)
    _add_block(signal_score < ENTRY_APPROVAL_MIN_SCORE, "WEAK_SIGNAL_SCORE", hard_blocks)

    _add_pass(spread_bps <= max_spread_bps, "SPREAD_GATE_PASSED", pass_codes)
    _add_block(spread_bps > max_spread_bps, "SPREAD_TOO_HIGH", hard_blocks)

    _add_pass(room_bps >= min_room_bps, "REWARD_ROOM_COVERS_COST", pass_codes)
    _add_block(room_bps < min_room_bps, "REWARD_ROOM_TOO_SMALL_VS_COST", hard_blocks)

    if signal_blockers:
        hard_blocks.extend([f"SIGNAL_BLOCKER:{x}" for x in signal_blockers])

    if edge_type == "TREND_BULL_LONG":
        _add_pass(resolved_regime in BULL_REGIMES, "REGIME_GATE_BULL_LONG_PASSED", pass_codes)
        _add_block(resolved_regime not in BULL_REGIMES, "REGIME_NOT_BULL_FOR_TREND_LONG", hard_blocks)
        _add_pass(MIN_RSI_LONG <= rsi <= MAX_RSI_LONG, "RSI_LONG_RANGE_PASSED", pass_codes)
        _add_block(rsi > MAX_RSI_LONG, "LONG_CHASING_OVERBOUGHT_RSI", hard_blocks)
        _add_block(rsi < MIN_RSI_LONG, "LONG_RSI_TOO_WEAK", soft_blocks)
        _add_pass(r1m <= MAX_CHASE_1M_LONG_PERCENT, "ANTI_CHASE_1M_PASSED", pass_codes)
        _add_block(r1m > MAX_CHASE_1M_LONG_PERCENT, "CHASING_SPIKE_1M", hard_blocks)
        _add_pass(book_imbalance >= MIN_BOOK_TREND_LONG, "BOOK_GATE_LONG_PASSED", pass_codes)
        _add_block(book_imbalance < MIN_BOOK_TREND_LONG, "BOOK_NOT_SUPPORTING_TREND_LONG", hard_blocks)
        _add_pass(taker_buy_ratio >= MIN_TAKER_LONG, "TAKER_GATE_LONG_PASSED", pass_codes)
        _add_block(taker_buy_ratio < MIN_TAKER_LONG, "TAKER_PRESSURE_NOT_SUPPORTING_LONG", hard_blocks)
        _add_pass(r15m > 0 and r1h > 0, "MTF_DIRECTION_LONG_PASSED", pass_codes)
        _add_block(not (r15m > 0 and r1h > 0), "MTF_DIRECTION_NOT_LONG", hard_blocks)
        _add_block(r5m < -0.75 and r1m < 0.0, "PULLBACK_STILL_FALLING", hard_blocks)

    elif edge_type == "VOLATILITY_PULLBACK":
        _add_pass(resolved_regime in BULL_REGIMES or resolved_regime == "HIGH_VOLATILITY", "REGIME_GATE_PULLBACK_PASSED", pass_codes)
        _add_block(resolved_regime not in BULL_REGIMES and resolved_regime != "HIGH_VOLATILITY", "REGIME_NOT_VALID_FOR_PULLBACK", hard_blocks)
        _add_pass(MIN_RSI_PULLBACK <= rsi <= MAX_RSI_PULLBACK, "RSI_PULLBACK_RANGE_PASSED", pass_codes)
        _add_block(rsi > MAX_RSI_PULLBACK, "PULLBACK_LONG_TOO_OVERBOUGHT", hard_blocks)
        _add_block(rsi < MIN_RSI_PULLBACK, "PULLBACK_RSI_TOO_WEAK", soft_blocks)
        _add_pass(r1m <= MAX_CHASE_1M_PULLBACK_PERCENT, "ANTI_CHASE_PULLBACK_PASSED", pass_codes)
        _add_block(r1m > MAX_CHASE_1M_PULLBACK_PERCENT, "PULLBACK_CHASING_SPIKE_1M", hard_blocks)
        _add_pass(book_imbalance >= MIN_BOOK_LONG, "BOOK_GATE_PULLBACK_PASSED", pass_codes)
        _add_block(book_imbalance < MIN_BOOK_LONG, "BOOK_FAVORS_SELL_PULLBACK_BLOCK", hard_blocks)
        _add_pass(taker_buy_ratio >= MIN_TAKER_PULLBACK, "TAKER_GATE_PULLBACK_PASSED", pass_codes)
        _add_block(taker_buy_ratio < MIN_TAKER_PULLBACK, "TAKER_PRESSURE_NOT_SUPPORTING_PULLBACK", hard_blocks)
        _add_pass(r1h > 0 and r15m > 0 and r5m < 0 and r1m > 0, "PULLBACK_RECOVERY_CONFIRMED", pass_codes)
        _add_block(not (r1h > 0 and r15m > 0 and r5m < 0 and r1m > 0), "PULLBACK_RECOVERY_NOT_CONFIRMED", hard_blocks)
        _add_pass(rs_btc >= 0.70, "RELATIVE_STRENGTH_PULLBACK_PASSED", pass_codes)
        _add_block(rs_btc < 0.70, "RELATIVE_STRENGTH_PULLBACK_TOO_WEAK", hard_blocks)

    elif edge_type == "FUNDING_SHORT":
        _add_pass(resolved_regime == "SIDEWAYS" or resolved_regime in BEAR_REGIMES, "REGIME_GATE_SHORT_PASSED", pass_codes)
        _add_block(resolved_regime in BULL_REGIMES, "SHORT_BLOCKED_IN_BULL_REGIME", hard_blocks)
        _add_block(resolved_regime not in {"SIDEWAYS", "BEAR", "EXTREME_BEAR"}, "REGIME_NOT_VALID_FOR_SHORT", hard_blocks)
        _add_pass(MIN_RSI_SHORT <= rsi <= MAX_RSI_SHORT, "RSI_SHORT_RANGE_PASSED", pass_codes)
        _add_block(rsi > MAX_RSI_SHORT, "SHORT_RSI_TOO_BULLISH", hard_blocks)
        _add_pass(r1m >= -MAX_CHASE_1M_SHORT_PERCENT, "ANTI_CHASE_SHORT_PASSED", pass_codes)
        _add_block(r1m < -MAX_CHASE_1M_SHORT_PERCENT, "CHASING_DUMP_1M", hard_blocks)
        _add_pass(book_imbalance <= MAX_BOOK_SHORT, "BOOK_GATE_SHORT_PASSED", pass_codes)
        _add_block(book_imbalance > MAX_BOOK_SHORT, "BOOK_FAVORS_BUY_SHORT_BLOCK", hard_blocks)
        _add_pass(taker_buy_ratio <= MAX_TAKER_SHORT, "TAKER_GATE_SHORT_PASSED", pass_codes)
        _add_block(taker_buy_ratio > MAX_TAKER_SHORT, "TAKER_BUY_PRESSURE_SHORT_BLOCK", hard_blocks)
        _add_block(r1h > 0 and r15m > 0, "UPTREND_AGAINST_SHORT", hard_blocks)

    else:
        hard_blocks.append("UNKNOWN_EDGE_TYPE")

    approved = len(hard_blocks) == 0
    decision = "ENTRY_APPROVED_REVIEW_ONLY" if approved else "ENTRY_BLOCKED_REVIEW_ONLY"
    gate_score = max(0, min(100, (signal_score * 10) + (len(pass_codes) * 3) - (len(hard_blocks) * 12) - (len(soft_blocks) * 4)))

    out = dict(edge_score)
    out.update({
        "entry_gate_executed": True,
        "entry_approved_review_only": approved,
        "entry_decision": decision,
        "entry_gate_score": gate_score,
        "entry_pass_codes": pass_codes,
        "entry_hard_block_codes": hard_blocks,
        "entry_soft_block_codes": soft_blocks,
        "round_trip_cost_bps_reference": REFERENCE_ROUND_TRIP_COST_BPS,
        "estimated_reward_room_bps": round(room_bps, 6),
        "minimum_reward_room_bps": min_room_bps,
        "max_allowed_spread_bps": max_spread_bps,
        "paper_position_created": False,
        "paper_order_request_created": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading": False,
    })
    return out


def build_entry_gate() -> Dict[str, object]:
    market = _read_json(MARKET_SNAPSHOT_PATH)
    regime = _read_json(REGIME_SNAPSHOT_PATH)
    signals = _read_json(SIGNAL_SCORES_PATH)

    blockers = []
    if not market:
        blockers.append("SOURCE_R60_1_MARKET_SNAPSHOT_MISSING")
    if not market.get("r60_1_passed"):
        blockers.append("SOURCE_R60_1_NOT_PASSED")
    if not regime:
        blockers.append("SOURCE_R60_2_REGIME_SNAPSHOT_MISSING")
    if not regime.get("r60_2_passed"):
        blockers.append("SOURCE_R60_2_NOT_PASSED")
    if not signals:
        blockers.append("SOURCE_R60_3_SIGNAL_SCORES_MISSING")
    if not signals.get("r60_3_passed"):
        blockers.append("SOURCE_R60_3_NOT_PASSED")

    gate_results = []
    if not blockers:
        for edge_score in signals.get("edge_scores", []):
            gate_results.append(evaluate_entry(edge_score, market, regime))

    approved_count = sum(1 for x in gate_results if x.get("entry_approved_review_only"))
    blocked_count = sum(1 for x in gate_results if not x.get("entry_approved_review_only"))
    top_approved = None
    approved = [x for x in gate_results if x.get("entry_approved_review_only")]
    if approved:
        top_approved = sorted(approved, key=lambda x: (x.get("entry_gate_score", 0), x.get("signal_score", 0)), reverse=True)[0]

    payload = {
        "step_name": STEP_NAME,
        "version": VERSION,
        "timestamp_utc": utc_now(),
        "source_r60_1_market_snapshot_loaded": bool(market),
        "source_r60_1_passed": bool(market.get("r60_1_passed")),
        "source_r60_2_regime_snapshot_loaded": bool(regime),
        "source_r60_2_passed": bool(regime.get("r60_2_passed")),
        "source_r60_3_signal_scores_loaded": bool(signals),
        "source_r60_3_passed": bool(signals.get("r60_3_passed")),
        "resolved_regime": regime.get("resolved_regime", signals.get("resolved_regime", "UNKNOWN")),
        "regime_confidence": regime.get("regime_confidence", signals.get("regime_confidence")),
        "entry_quality_gate_status": "ENTRY_QUALITY_GATE_V2_COMPLETED",
        "entry_quality_gate_decision": "ENTRY_QUALITY_GATE_V2_READY_FOR_R60_5_PORTFOLIO_RISK_MANAGER_NO_RUNTIME",
        "entry_gate_result_count": len(gate_results),
        "entry_approved_review_only_count": approved_count,
        "entry_blocked_review_only_count": blocked_count,
        "top_approved_entry": top_approved,
        "entry_gate_results": gate_results,
        "entry_approval_review_only": True,
        "portfolio_risk_executed": False,
        "position_manager_executed": False,
        "dashboard_compatible": True,
        "dashboard_rebuild_required": False,
        "next_step_allowed": "r60.5_PORTFOLIO_RISK_MANAGER_V2_NO_RUNTIME",
        "blocker_summary": blockers,
        "r60_4_passed": len(blockers) == 0 and len(gate_results) > 0,
        **governance_locks(),
    }
    return payload


def write_outputs(payload: Dict[str, object]) -> None:
    R60_ROOT.mkdir(parents=True, exist_ok=True)
    _write_json(ENTRY_GATE_JSON_PATH, payload)
    _write_json(SOURCE_OF_TRUTH_PATH, {
        "step_name": "r60.4 Source of Truth",
        "version": VERSION,
        "timestamp_utc": utc_now(),
        "official_runtime_family": "r60_institutional_runner_v2",
        "official_runtime_status": "ENTRY_GATE_LAYER_ONLY_NO_RUNTIME",
        "entry_gate_path": str(ENTRY_GATE_JSON_PATH),
        "entry_gate_csv_path": str(ENTRY_GATE_CSV_PATH),
        "source_signal_scores_path": str(SIGNAL_SCORES_PATH),
        "next_implementation_step": "r60.5 Portfolio Risk Manager v2 / Correlation + Budget + Exposure Guard",
        "resolved_regime": payload.get("resolved_regime"),
        "entry_approved_review_only_count": payload.get("entry_approved_review_only_count"),
        "entry_blocked_review_only_count": payload.get("entry_blocked_review_only_count"),
        "r60_4_passed": payload.get("r60_4_passed"),
        **governance_locks(),
    })

    fields = [
        "timestamp_utc", "edge_id", "edge_name", "edge_type", "symbol", "direction",
        "resolved_regime", "regime_confidence", "signal_score", "signal_tier",
        "entry_decision", "entry_approved_review_only", "entry_gate_score",
        "entry_pass_codes", "entry_hard_block_codes", "entry_soft_block_codes",
        "estimated_reward_room_bps", "minimum_reward_room_bps", "round_trip_cost_bps_reference",
        "max_allowed_spread_bps", "spread_bps", "book_imbalance", "taker_buy_ratio",
        "rsi_proxy", "return_1m_window_percent", "return_5m_window_percent", "return_15m_window_percent", "return_1h_window_percent",
    ]
    with ENTRY_GATE_CSV_PATH.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for row in payload.get("entry_gate_results", []):
            ind = row.get("indicator_snapshot", {})
            writer.writerow({
                "timestamp_utc": payload.get("timestamp_utc"),
                "edge_id": row.get("edge_id"),
                "edge_name": row.get("edge_name"),
                "edge_type": row.get("edge_type"),
                "symbol": row.get("symbol"),
                "direction": row.get("direction"),
                "resolved_regime": payload.get("resolved_regime"),
                "regime_confidence": payload.get("regime_confidence"),
                "signal_score": row.get("signal_score"),
                "signal_tier": row.get("signal_tier"),
                "entry_decision": row.get("entry_decision"),
                "entry_approved_review_only": row.get("entry_approved_review_only"),
                "entry_gate_score": row.get("entry_gate_score"),
                "entry_pass_codes": "|".join(row.get("entry_pass_codes", [])),
                "entry_hard_block_codes": "|".join(row.get("entry_hard_block_codes", [])),
                "entry_soft_block_codes": "|".join(row.get("entry_soft_block_codes", [])),
                "estimated_reward_room_bps": row.get("estimated_reward_room_bps"),
                "minimum_reward_room_bps": row.get("minimum_reward_room_bps"),
                "round_trip_cost_bps_reference": row.get("round_trip_cost_bps_reference"),
                "max_allowed_spread_bps": row.get("max_allowed_spread_bps"),
                "spread_bps": ind.get("spread_bps"),
                "book_imbalance": ind.get("book_imbalance"),
                "taker_buy_ratio": ind.get("taker_buy_ratio"),
                "rsi_proxy": ind.get("rsi_proxy"),
                "return_1m_window_percent": ind.get("return_1m_window_percent"),
                "return_5m_window_percent": ind.get("return_5m_window_percent"),
                "return_15m_window_percent": ind.get("return_15m_window_percent"),
                "return_1h_window_percent": ind.get("return_1h_window_percent"),
            })

    hist_exists = ENTRY_GATE_HISTORY_CSV_PATH.exists()
    with ENTRY_GATE_HISTORY_CSV_PATH.open("a", encoding="utf-8", newline="") as f:
        fields_hist = [
            "timestamp_utc", "resolved_regime", "entry_gate_result_count",
            "entry_approved_review_only_count", "entry_blocked_review_only_count",
            "top_approved_symbol", "top_approved_edge_type", "top_approved_gate_score",
            "r60_4_passed",
        ]
        writer = csv.DictWriter(f, fieldnames=fields_hist)
        if not hist_exists:
            writer.writeheader()
        top = payload.get("top_approved_entry") or {}
        writer.writerow({
            "timestamp_utc": payload.get("timestamp_utc"),
            "resolved_regime": payload.get("resolved_regime"),
            "entry_gate_result_count": payload.get("entry_gate_result_count"),
            "entry_approved_review_only_count": payload.get("entry_approved_review_only_count"),
            "entry_blocked_review_only_count": payload.get("entry_blocked_review_only_count"),
            "top_approved_symbol": top.get("symbol"),
            "top_approved_edge_type": top.get("edge_type"),
            "top_approved_gate_score": top.get("entry_gate_score"),
            "r60_4_passed": payload.get("r60_4_passed"),
        })


def run_entry_quality_gate(overwrite: bool = False, progress: bool = False) -> Dict[str, object]:
    payload = build_entry_gate()
    write_outputs(payload)
    if progress:
        print(
            f"r60.4 resolved_regime={payload['resolved_regime']} approved={payload['entry_approved_review_only_count']} blocked={payload['entry_blocked_review_only_count']}",
            flush=True,
        )
        for row in payload.get("entry_gate_results", []):
            print(
                f"r60.4 {row['symbol']} {row['edge_type']} decision={row['entry_decision']} gate_score={row['entry_gate_score']} hard_blocks={row['entry_hard_block_codes']}",
                flush=True,
            )
        print(f"r60.4 next_step_allowed={payload['next_step_allowed']}")
    return payload


def main(argv=None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--overwrite", action="store_true")
    p.add_argument("--progress", action="store_true")
    args = p.parse_args(argv)
    payload = run_entry_quality_gate(overwrite=args.overwrite, progress=args.progress)
    for key in [
        "entry_quality_gate_status",
        "entry_quality_gate_decision",
        "version",
        "source_r60_1_market_snapshot_loaded",
        "source_r60_1_passed",
        "source_r60_2_regime_snapshot_loaded",
        "source_r60_2_passed",
        "source_r60_3_signal_scores_loaded",
        "source_r60_3_passed",
        "resolved_regime",
        "regime_confidence",
        "entry_gate_result_count",
        "entry_approved_review_only_count",
        "entry_blocked_review_only_count",
        "entry_approval_review_only",
        "portfolio_risk_executed",
        "position_manager_executed",
        "dashboard_compatible",
        "dashboard_rebuild_required",
        "runner_execution_started",
        "paper_runtime_started",
        "paper_position_created",
        "paper_order_request_created",
        "real_order_request_created",
        "real_order_submitted",
        "private_endpoint_used",
        "signed_request_used",
        "order_endpoint_used",
        "live_trading",
        "network_used",
        "r60_4_passed",
        "next_step_allowed",
        "blocker_summary",
    ]:
        print(f"{key}={payload[key]}")
    return 0 if payload.get("r60_4_passed") else 1


if __name__ == "__main__":
    raise SystemExit(main())
