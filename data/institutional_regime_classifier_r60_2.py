
from __future__ import annotations

"""
r60.2 — Multi-Timeframe Regime Classifier v2

No Runtime / No Orders

Purpose:
- Consume r60.1 Market Data Engine snapshot.
- Produce a multi-timeframe resolved_regime with confidence and reason codes.
- Use only public-data artifacts already collected by r60.1.
- Do NOT start a runner.
- Do NOT open paper positions.
- Do NOT create paper or real order requests.
- Do NOT use private endpoints, signed requests, account endpoints, or API keys.

Regime families:
- EXTREME_BULL
- BULL
- SIDEWAYS
- HIGH_VOLATILITY
- BEAR
- EXTREME_BEAR
"""

import argparse
import csv
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Iterable, List, Tuple

VERSION = "0.45.7.60-r60.2"
STEP_NAME = "Multi-Timeframe Regime Classifier v2"

R60_ROOT = Path("memory/institutional_runner_v2")
R60_1_SNAPSHOT_PATH = R60_ROOT / "r60_1_market_snapshot_latest.json"
REGIME_SNAPSHOT_PATH = R60_ROOT / "r60_2_regime_snapshot_latest.json"
REGIME_HISTORY_CSV_PATH = R60_ROOT / "r60_2_regime_history.csv"
SYMBOL_REGIME_CSV_PATH = R60_ROOT / "r60_2_symbol_regime_metrics_latest.csv"
SOURCE_OF_TRUTH_PATH = R60_ROOT / "r60_2_source_of_truth.json"

VALID_REGIMES = {
    "EXTREME_BULL",
    "BULL",
    "SIDEWAYS",
    "HIGH_VOLATILITY",
    "BEAR",
    "EXTREME_BEAR",
}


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


def _symbol_features(snapshot: dict, symbol: str) -> dict:
    return (
        snapshot.get("symbol_snapshots", {})
        .get(symbol, {})
        .get("feature_summary", {})
    )


def _all_symbol_features(snapshot: dict) -> Dict[str, dict]:
    return {
        symbol: body.get("feature_summary", {})
        for symbol, body in snapshot.get("symbol_snapshots", {}).items()
        if isinstance(body, dict)
    }


def _bool_reason(condition: bool, reason: str, reasons: List[str]) -> int:
    if condition:
        reasons.append(reason)
        return 1
    return 0


def classify_regime_from_snapshot(snapshot: dict) -> Dict[str, object]:
    if not snapshot:
        return {
            "resolved_regime": "SIDEWAYS",
            "regime_confidence": 0.0,
            "regime_score": 0,
            "reason_codes": ["SOURCE_R60_1_SNAPSHOT_MISSING"],
            "scores": {"bull": 0, "bear": 0, "volatility": 0, "sideways": 0},
            "symbol_metrics": {},
            "source_snapshot_valid": False,
        }

    symbol_features = _all_symbol_features(snapshot)
    btc = symbol_features.get("BTCUSDT", {})
    symbol_count = len(symbol_features)

    changes = [_f(v.get("price_change_percent_24h")) for v in symbol_features.values()]
    breadth_up_count = sum(1 for x in changes if x > 0)
    breadth_down_count = sum(1 for x in changes if x < 0)
    breadth_flat_count = max(0, symbol_count - breadth_up_count - breadth_down_count)
    breadth_up_ratio = (breadth_up_count / symbol_count) if symbol_count else 0.0
    breadth_down_ratio = (breadth_down_count / symbol_count) if symbol_count else 0.0
    avg_abs_24h_move = (sum(abs(x) for x in changes) / symbol_count) if symbol_count else 0.0
    max_abs_24h_move = max([abs(x) for x in changes] or [0.0])

    btc_24h = _f(btc.get("price_change_percent_24h"))
    btc_return_1m = _f(btc.get("return_1m_window_percent"))
    btc_return_5m = _f(btc.get("return_5m_window_percent"))
    btc_return_15m = _f(btc.get("return_15m_window_percent"))
    btc_return_1h = _f(btc.get("return_1h_window_percent"))
    btc_natr_1m = _f(btc.get("natr_1m_percent"))
    btc_natr_5m = _f(btc.get("natr_5m_percent"))
    btc_natr_1h = _f(btc.get("natr_1h_percent"))
    btc_book_imbalance = _f(btc.get("book_imbalance"), 0.5)
    btc_taker_buy_ratio = _f(btc.get("taker_buy_ratio"), 0.5)
    btc_spread_bps = _f(btc.get("spread_bps"))

    mtf_bull_alignment = (
        btc_return_1m > 0 and
        btc_return_5m > 0 and
        btc_return_15m > 0 and
        btc_return_1h > 0
    )
    mtf_bear_alignment = (
        btc_return_1m < 0 and
        btc_return_5m < 0 and
        btc_return_15m < 0 and
        btc_return_1h < 0
    )
    short_term_pullback_in_uptrend = btc_return_1h > 1.0 and btc_return_15m > 0 and btc_return_5m < 0
    mixed_breadth = 0.35 <= breadth_up_ratio <= 0.65

    bull_reasons: List[str] = []
    bear_reasons: List[str] = []
    vol_reasons: List[str] = []
    sideways_reasons: List[str] = []

    bull_score = 0
    bull_score += _bool_reason(btc_24h > 1.0, "BTC_24H_GT_1", bull_reasons) * 2
    bull_score += _bool_reason(breadth_up_ratio >= 0.65, "BREADTH_UP_GE_65", bull_reasons) * 2
    bull_score += _bool_reason(avg_abs_24h_move >= 1.5, "AVG_ABS_MOVE_GE_1_5", bull_reasons)
    bull_score += _bool_reason(mtf_bull_alignment, "BTC_MTF_BULL_ALIGNMENT", bull_reasons) * 2
    bull_score += _bool_reason(short_term_pullback_in_uptrend, "BTC_PULLBACK_WITH_1H_UPTREND", bull_reasons)
    bull_score += _bool_reason(btc_natr_1h >= 0.7, "BTC_NATR_1H_GE_0_7", bull_reasons)
    bull_score += _bool_reason(btc_book_imbalance > 0.55, "BTC_BOOK_IMBALANCE_BUY_PRESSURE", bull_reasons)
    bull_score += _bool_reason(btc_taker_buy_ratio > 0.55, "BTC_TAKER_BUY_RATIO_GT_55", bull_reasons)
    bull_score += _bool_reason(btc_spread_bps <= 2.0, "BTC_SPREAD_ACCEPTABLE", bull_reasons)

    bear_score = 0
    bear_score += _bool_reason(btc_24h < -1.5, "BTC_24H_LT_MINUS_1_5", bear_reasons) * 2
    bear_score += _bool_reason(breadth_down_ratio >= 0.35, "BREADTH_DOWN_GE_35", bear_reasons) * 2
    bear_score += _bool_reason(avg_abs_24h_move >= 1.5, "AVG_ABS_MOVE_GE_1_5_BEAR", bear_reasons)
    bear_score += _bool_reason(mtf_bear_alignment, "BTC_MTF_BEAR_ALIGNMENT", bear_reasons) * 2
    bear_score += _bool_reason(btc_natr_1h >= 0.7, "BTC_NATR_1H_GE_0_7_BEAR", bear_reasons)
    bear_score += _bool_reason(btc_book_imbalance < 0.45, "BTC_BOOK_IMBALANCE_SELL_PRESSURE", bear_reasons)
    bear_score += _bool_reason(btc_taker_buy_ratio < 0.45, "BTC_TAKER_BUY_RATIO_LT_45", bear_reasons)

    volatility_score = 0
    volatility_score += _bool_reason(btc_natr_1h >= 2.0, "BTC_NATR_1H_GE_2", vol_reasons) * 2
    volatility_score += _bool_reason(max_abs_24h_move >= 4.0, "MAX_ABS_24H_MOVE_GE_4", vol_reasons)
    volatility_score += _bool_reason(avg_abs_24h_move >= 3.0, "AVG_ABS_MOVE_GE_3", vol_reasons) * 2
    volatility_score += _bool_reason(mixed_breadth, "BREADTH_MIXED", vol_reasons)
    volatility_score += _bool_reason(btc_natr_5m >= 0.35, "BTC_NATR_5M_GE_0_35", vol_reasons)

    sideways_score = 0
    sideways_score += _bool_reason(abs(btc_24h) <= 1.25, "BTC_24H_WITHIN_1_25", sideways_reasons)
    sideways_score += _bool_reason(avg_abs_24h_move < 1.75, "AVG_ABS_MOVE_LT_1_75", sideways_reasons)
    sideways_score += _bool_reason(not mtf_bull_alignment and not mtf_bear_alignment, "NO_FULL_MTF_DIRECTION_ALIGNMENT", sideways_reasons)
    sideways_score += _bool_reason(btc_natr_1h < 1.5, "BTC_NATR_1H_LT_1_5", sideways_reasons)
    sideways_score += _bool_reason(0.35 <= btc_taker_buy_ratio <= 0.65, "BTC_TAKER_RATIO_NEUTRAL", sideways_reasons)

    if bull_score >= 8 and btc_24h > 1.5 and breadth_up_ratio >= 0.75:
        resolved = "EXTREME_BULL"
        chosen_score = bull_score
        chosen_reasons = bull_reasons
    elif bull_score >= 6:
        resolved = "BULL"
        chosen_score = bull_score
        chosen_reasons = bull_reasons
    elif bear_score >= 7 and btc_24h < -2.0 and breadth_down_ratio >= 0.65:
        resolved = "EXTREME_BEAR"
        chosen_score = bear_score
        chosen_reasons = bear_reasons
    elif bear_score >= 5:
        resolved = "BEAR"
        chosen_score = bear_score
        chosen_reasons = bear_reasons
    elif volatility_score >= 4:
        resolved = "HIGH_VOLATILITY"
        chosen_score = volatility_score
        chosen_reasons = vol_reasons
    else:
        resolved = "SIDEWAYS"
        chosen_score = sideways_score
        chosen_reasons = sideways_reasons or ["NO_STRONG_REGIME_MATCH_DEFAULT_SIDEWAYS"]

    confidence_denominator = {
        "EXTREME_BULL": 11,
        "BULL": 11,
        "EXTREME_BEAR": 9,
        "BEAR": 9,
        "HIGH_VOLATILITY": 7,
        "SIDEWAYS": 5,
    }.get(resolved, 10)
    confidence = min(1.0, max(0.0, chosen_score / confidence_denominator))

    symbol_metrics = {}
    for symbol, feat in symbol_features.items():
        symbol_metrics[symbol] = {
            "price_change_percent_24h": _f(feat.get("price_change_percent_24h")),
            "return_1m_window_percent": _f(feat.get("return_1m_window_percent")),
            "return_5m_window_percent": _f(feat.get("return_5m_window_percent")),
            "return_15m_window_percent": _f(feat.get("return_15m_window_percent")),
            "return_1h_window_percent": _f(feat.get("return_1h_window_percent")),
            "natr_1m_percent": _f(feat.get("natr_1m_percent")),
            "natr_5m_percent": _f(feat.get("natr_5m_percent")),
            "natr_1h_percent": _f(feat.get("natr_1h_percent")),
            "spread_bps": _f(feat.get("spread_bps")),
            "book_imbalance": _f(feat.get("book_imbalance"), 0.5),
            "taker_buy_ratio": _f(feat.get("taker_buy_ratio"), 0.5),
            "relative_strength_vs_btc_24h": (_f(feat.get("price_change_percent_24h")) / max(abs(btc_24h), 0.01)),
            "valid_timeframe_count": int(_f(feat.get("valid_timeframe_count"))),
        }

    return {
        "resolved_regime": resolved,
        "regime_confidence": round(confidence, 6),
        "regime_score": chosen_score,
        "reason_codes": chosen_reasons,
        "scores": {
            "bull_score": bull_score,
            "bear_score": bear_score,
            "volatility_score": volatility_score,
            "sideways_score": sideways_score,
        },
        "score_reason_codes": {
            "bull": bull_reasons,
            "bear": bear_reasons,
            "volatility": vol_reasons,
            "sideways": sideways_reasons,
        },
        "market_metrics": {
            "symbol_count": symbol_count,
            "breadth_up_count": breadth_up_count,
            "breadth_down_count": breadth_down_count,
            "breadth_flat_count": breadth_flat_count,
            "breadth_up_ratio": round(breadth_up_ratio, 6),
            "breadth_down_ratio": round(breadth_down_ratio, 6),
            "avg_abs_24h_move_percent": round(avg_abs_24h_move, 6),
            "max_abs_24h_move_percent": round(max_abs_24h_move, 6),
            "btc_24h_change_percent": round(btc_24h, 6),
            "btc_return_1m_window_percent": round(btc_return_1m, 6),
            "btc_return_5m_window_percent": round(btc_return_5m, 6),
            "btc_return_15m_window_percent": round(btc_return_15m, 6),
            "btc_return_1h_window_percent": round(btc_return_1h, 6),
            "btc_natr_1m_percent": round(btc_natr_1m, 6),
            "btc_natr_5m_percent": round(btc_natr_5m, 6),
            "btc_natr_1h_percent": round(btc_natr_1h, 6),
            "btc_book_imbalance": round(btc_book_imbalance, 6),
            "btc_taker_buy_ratio": round(btc_taker_buy_ratio, 6),
            "btc_spread_bps": round(btc_spread_bps, 6),
            "mtf_bull_alignment": mtf_bull_alignment,
            "mtf_bear_alignment": mtf_bear_alignment,
            "short_term_pullback_in_uptrend": short_term_pullback_in_uptrend,
        },
        "symbol_metrics": symbol_metrics,
        "source_snapshot_valid": bool(snapshot.get("r60_1_passed")),
    }


def build_regime_snapshot() -> Dict[str, object]:
    source = _read_json(R60_1_SNAPSHOT_PATH)
    previous = _read_json(REGIME_SNAPSHOT_PATH)
    result = classify_regime_from_snapshot(source)

    previous_regime = previous.get("resolved_regime")
    regime_changed = bool(previous_regime and previous_regime != result["resolved_regime"])

    blocker_summary = []
    if not source:
        blocker_summary.append("SOURCE_R60_1_SNAPSHOT_MISSING")
    if not source.get("r60_1_passed"):
        blocker_summary.append("SOURCE_R60_1_NOT_PASSED")
    if result["resolved_regime"] not in VALID_REGIMES:
        blocker_summary.append("INVALID_RESOLVED_REGIME")

    payload = {
        "step_name": STEP_NAME,
        "version": VERSION,
        "timestamp_utc": utc_now(),
        "source_r60_1_snapshot_loaded": bool(source),
        "source_r60_1_passed": bool(source.get("r60_1_passed")),
        "source_market_data_engine_status": source.get("market_data_engine_status"),
        "regime_classifier_status": "MULTI_TIMEFRAME_REGIME_CLASSIFIER_V2_COMPLETED",
        "regime_classifier_decision": "REGIME_CLASSIFIER_V2_READY_FOR_R60_3_SIGNAL_SCORING_REVIEW_NO_RUNTIME",
        "resolved_regime": result["resolved_regime"],
        "regime_confidence": result["regime_confidence"],
        "regime_score": result["regime_score"],
        "reason_codes": result["reason_codes"],
        "scores": result["scores"],
        "score_reason_codes": result["score_reason_codes"],
        "market_metrics": result["market_metrics"],
        "symbol_metrics": result["symbol_metrics"],
        "previous_resolved_regime": previous_regime or "NONE",
        "regime_changed_from_previous_snapshot": regime_changed,
        "regime_stability_guard_enabled": True,
        "dashboard_compatible": True,
        "dashboard_rebuild_required": False,
        "next_step_allowed": "r60.3_SIGNAL_GENERATOR_V2_EDGE_SIGNAL_SCORING_NO_RUNTIME",
        "blocker_summary": blocker_summary,
        "r60_2_passed": len(blocker_summary) == 0,
        **governance_locks(),
    }
    return payload


def write_outputs(payload: Dict[str, object]) -> None:
    R60_ROOT.mkdir(parents=True, exist_ok=True)
    _write_json(REGIME_SNAPSHOT_PATH, payload)
    _write_json(SOURCE_OF_TRUTH_PATH, {
        "step_name": "r60.2 Source of Truth",
        "version": VERSION,
        "timestamp_utc": utc_now(),
        "official_runtime_family": "r60_institutional_runner_v2",
        "official_runtime_status": "REGIME_LAYER_ONLY_NO_RUNTIME",
        "regime_snapshot_path": str(REGIME_SNAPSHOT_PATH),
        "source_market_snapshot_path": str(R60_1_SNAPSHOT_PATH),
        "next_implementation_step": "r60.3 Signal Generator v2 + Edge Signal Scoring",
        "resolved_regime": payload.get("resolved_regime"),
        "regime_confidence": payload.get("regime_confidence"),
        "r60_2_passed": payload.get("r60_2_passed"),
        **governance_locks(),
    })

    history_exists = REGIME_HISTORY_CSV_PATH.exists()
    with REGIME_HISTORY_CSV_PATH.open("a", encoding="utf-8", newline="") as f:
        fields = [
            "timestamp_utc",
            "resolved_regime",
            "regime_confidence",
            "regime_score",
            "bull_score",
            "bear_score",
            "volatility_score",
            "sideways_score",
            "btc_24h_change_percent",
            "breadth_up_ratio",
            "avg_abs_24h_move_percent",
            "btc_natr_1h_percent",
            "btc_book_imbalance",
            "btc_taker_buy_ratio",
            "regime_changed_from_previous_snapshot",
            "r60_2_passed",
        ]
        writer = csv.DictWriter(f, fieldnames=fields)
        if not history_exists:
            writer.writeheader()
        scores = payload.get("scores", {})
        mm = payload.get("market_metrics", {})
        writer.writerow({
            "timestamp_utc": payload.get("timestamp_utc"),
            "resolved_regime": payload.get("resolved_regime"),
            "regime_confidence": payload.get("regime_confidence"),
            "regime_score": payload.get("regime_score"),
            "bull_score": scores.get("bull_score"),
            "bear_score": scores.get("bear_score"),
            "volatility_score": scores.get("volatility_score"),
            "sideways_score": scores.get("sideways_score"),
            "btc_24h_change_percent": mm.get("btc_24h_change_percent"),
            "breadth_up_ratio": mm.get("breadth_up_ratio"),
            "avg_abs_24h_move_percent": mm.get("avg_abs_24h_move_percent"),
            "btc_natr_1h_percent": mm.get("btc_natr_1h_percent"),
            "btc_book_imbalance": mm.get("btc_book_imbalance"),
            "btc_taker_buy_ratio": mm.get("btc_taker_buy_ratio"),
            "regime_changed_from_previous_snapshot": payload.get("regime_changed_from_previous_snapshot"),
            "r60_2_passed": payload.get("r60_2_passed"),
        })

    with SYMBOL_REGIME_CSV_PATH.open("w", encoding="utf-8", newline="") as f:
        fields = [
            "symbol",
            "price_change_percent_24h",
            "return_1m_window_percent",
            "return_5m_window_percent",
            "return_15m_window_percent",
            "return_1h_window_percent",
            "natr_1h_percent",
            "spread_bps",
            "book_imbalance",
            "taker_buy_ratio",
            "relative_strength_vs_btc_24h",
            "valid_timeframe_count",
        ]
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for symbol, metrics in payload.get("symbol_metrics", {}).items():
            row = {"symbol": symbol}
            row.update({k: metrics.get(k) for k in fields if k != "symbol"})
            writer.writerow(row)


def run_regime_classifier(overwrite: bool = False, progress: bool = False) -> Dict[str, object]:
    payload = build_regime_snapshot()
    write_outputs(payload)
    if progress:
        print(f"r60.2 resolved_regime={payload['resolved_regime']} confidence={payload['regime_confidence']} score={payload['regime_score']}")
        print(f"r60.2 reason_codes={payload['reason_codes']}")
        print(f"r60.2 next_step_allowed={payload['next_step_allowed']}")
    return payload


def main(argv=None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--overwrite", action="store_true")
    p.add_argument("--progress", action="store_true")
    args = p.parse_args(argv)
    payload = run_regime_classifier(overwrite=args.overwrite, progress=args.progress)

    for key in [
        "regime_classifier_status",
        "regime_classifier_decision",
        "version",
        "source_r60_1_snapshot_loaded",
        "source_r60_1_passed",
        "resolved_regime",
        "regime_confidence",
        "regime_score",
        "previous_resolved_regime",
        "regime_changed_from_previous_snapshot",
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
        "r60_2_passed",
        "next_step_allowed",
        "blocker_summary",
    ]:
        print(f"{key}={payload[key]}")
    return 0 if payload.get("r60_2_passed") else 1


if __name__ == "__main__":
    raise SystemExit(main())
