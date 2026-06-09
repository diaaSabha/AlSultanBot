from __future__ import annotations

import argparse
import csv
import json
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

VERSION = "0.45.7.59-r59.0-r7"
STEP_NAME = "Regime Evidence Audit + Detector Input Transparency"
DEFAULT_DASHBOARD_DIR = Path("memory") / "auto_edge_discovery_engine_r56" / "r58_1_dashboard_latest"
DEFAULT_OUTPUT = DEFAULT_DASHBOARD_DIR / "r59_0_regime_evidence_latest.json"
DEFAULT_HISTORY = DEFAULT_DASHBOARD_DIR / "r59_0_regime_evidence_history.csv"
BINANCE_24H_URL = "https://api.binance.com/api/v3/ticker/24hr"
SYMBOLS = ["BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT", "XRPUSDT", "ADAUSDT", "DOGEUSDT", "LINKUSDT"]


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def read_json(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")


def append_csv(path: Path, row: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fields = [
        "timestamp_utc", "detected_regime", "active_regime", "evidence_regime", "regime_match",
        "btc_24h_change_percent", "eth_24h_change_percent", "sol_24h_change_percent",
        "market_breadth_up_count", "market_breadth_down_count", "market_breadth_flat_count",
        "average_abs_24h_move_percent", "max_abs_24h_move_percent", "volatility_proxy_percent",
        "bull_score", "bear_score", "sideways_score", "high_volatility_score", "reason_codes",
    ]
    exists = path.exists()
    with path.open("a", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        if not exists:
            w.writeheader()
        w.writerow({k: row.get(k, "") for k in fields})


def fetch_public_24h(timeout: int = 10) -> list[dict[str, Any]]:
    req = urllib.request.Request(BINANCE_24H_URL, headers={"User-Agent": "AlSultanBot-r59.0-r7-public-evidence"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def safe_float(x: Any, default: float = 0.0) -> float:
    try:
        return float(x)
    except Exception:
        return default


def classify(metrics: dict) -> tuple[str, list[str], dict]:
    btc = metrics["btc_24h_change_percent"]
    avg_abs = metrics["average_abs_24h_move_percent"]
    max_abs = metrics["max_abs_24h_move_percent"]
    up = metrics["market_breadth_up_count"]
    down = metrics["market_breadth_down_count"]
    total = max(1, up + down + metrics["market_breadth_flat_count"])
    up_ratio = up / total
    down_ratio = down / total

    high_vol_score = 0
    bull_score = 0
    bear_score = 0
    sideways_score = 0
    reasons: list[str] = []

    if avg_abs >= 3.0:
        high_vol_score += 2; reasons.append("AVERAGE_ABS_MOVE_ELEVATED")
    if max_abs >= 5.0:
        high_vol_score += 2; reasons.append("MAX_SYMBOL_MOVE_ELEVATED")
    if abs(btc) >= 2.5:
        high_vol_score += 1; reasons.append("BTC_MOVE_MATERIAL")

    if btc >= 2.0:
        bull_score += 2; reasons.append("BTC_24H_POSITIVE")
    if up_ratio >= 0.625:
        bull_score += 2; reasons.append("BREADTH_UP_DOMINANT")
    if btc >= 4.0:
        bull_score += 1; reasons.append("BTC_EXTREME_BULL_MOVE")

    if btc <= -2.0:
        bear_score += 2; reasons.append("BTC_24H_NEGATIVE")
    if down_ratio >= 0.625:
        bear_score += 2; reasons.append("BREADTH_DOWN_DOMINANT")

    if abs(btc) < 1.25:
        sideways_score += 2; reasons.append("BTC_MOVE_SMALL")
    if avg_abs < 2.5:
        sideways_score += 2; reasons.append("AVERAGE_ABS_MOVE_LOW")
    if abs(up - down) <= max(1, total * 0.25):
        sideways_score += 1; reasons.append("BREADTH_MIXED_OR_BALANCED")

    scores = {
        "bull_score": bull_score,
        "bear_score": bear_score,
        "sideways_score": sideways_score,
        "high_volatility_score": high_vol_score,
    }
    if high_vol_score >= 4 and avg_abs >= 3.0:
        return "HIGH_VOLATILITY", reasons, scores
    if bull_score >= 4 and bull_score >= bear_score:
        return "EXTREME_BULL" if btc >= 4.0 else "BULL", reasons, scores
    if bear_score >= 4 and bear_score > bull_score:
        return "BEAR", reasons, scores
    if sideways_score >= 4:
        return "SIDEWAYS", reasons, scores
    reasons.append("MIXED_EVIDENCE_DEFAULT_SIDEWAYS_UNTIL_CLEAR_TREND")
    return "SIDEWAYS", reasons, scores


def build_evidence(dashboard_dir: Path, allow_public_network: bool, timeout: int = 10) -> dict:
    status = read_json(dashboard_dir / "latest_runtime_status.json")
    payload = {
        "r59_0_r7_status": "REGIME_EVIDENCE_AUDIT_COMPLETED",
        "r59_0_r7_decision": "REGIME_EVIDENCE_AVAILABLE_DASHBOARD_COMPATIBLE_NO_RUNNER_CHANGE",
        "version": VERSION,
        "step_name": STEP_NAME,
        "timestamp_utc": utc_now(),
        "dashboard_compatible": True,
        "runner_logic_changed": False,
        "detector_logic_changed": False,
        "router_logic_changed": False,
        "dashboard_rebuild_required": False,
        "detected_regime": status.get("detected_regime", "UNKNOWN"),
        "active_regime": status.get("active_regime", "UNKNOWN"),
        "confidence_points": status.get("confidence_points"),
        "confidence_ratio": status.get("confidence_ratio"),
        "public_data_only": True,
        "network_used": False,
        "api_key_required": False,
        "api_key_used": False,
        "private_endpoint_used": False,
        "signed_request_used": False,
        "order_endpoint_used": False,
        "real_order_submitted": False,
        "live_trading": False,
        "evidence_available": False,
        "fetch_failure_count": 0,
        "reason_codes": [],
    }
    if not allow_public_network:
        payload.update({
            "r59_0_r7_decision": "REGIME_EVIDENCE_HELD_PUBLIC_NETWORK_NOT_ALLOWED",
            "reason_codes": ["PUBLIC_NETWORK_NOT_ALLOWED"],
        })
        return payload

    try:
        raw = fetch_public_24h(timeout=timeout)
        payload["network_used"] = True
    except Exception as exc:
        payload.update({
            "r59_0_r7_decision": "REGIME_EVIDENCE_FETCH_FAILED_NO_RUNNER_CHANGE",
            "fetch_failure_count": 1,
            "fetch_error": str(exc),
            "reason_codes": ["PUBLIC_TICKER_FETCH_FAILED"],
        })
        return payload

    by_symbol = {r.get("symbol"): r for r in raw if r.get("symbol") in SYMBOLS}
    changes = {s: safe_float(by_symbol.get(s, {}).get("priceChangePercent")) for s in SYMBOLS}
    last_prices = {s: safe_float(by_symbol.get(s, {}).get("lastPrice")) for s in SYMBOLS}
    abs_changes = [abs(v) for v in changes.values()]
    up = sum(1 for v in changes.values() if v > 0.15)
    down = sum(1 for v in changes.values() if v < -0.15)
    flat = len(SYMBOLS) - up - down
    avg_abs = sum(abs_changes) / max(1, len(abs_changes))
    max_abs = max(abs_changes) if abs_changes else 0.0
    volatility_proxy = avg_abs
    metrics = {
        "btc_24h_change_percent": round(changes.get("BTCUSDT", 0.0), 6),
        "eth_24h_change_percent": round(changes.get("ETHUSDT", 0.0), 6),
        "bnb_24h_change_percent": round(changes.get("BNBUSDT", 0.0), 6),
        "sol_24h_change_percent": round(changes.get("SOLUSDT", 0.0), 6),
        "market_breadth_up_count": up,
        "market_breadth_down_count": down,
        "market_breadth_flat_count": flat,
        "market_breadth_symbol_count": len(SYMBOLS),
        "average_abs_24h_move_percent": round(avg_abs, 6),
        "max_abs_24h_move_percent": round(max_abs, 6),
        "volatility_proxy_percent": round(volatility_proxy, 6),
        "symbol_change_percent": {k: round(v, 6) for k, v in changes.items()},
        "symbol_last_price": {k: round(v, 8) for k, v in last_prices.items()},
    }
    evidence_regime, reasons, scores = classify(metrics)
    regime_match = evidence_regime == payload["detected_regime"] or evidence_regime == payload["active_regime"]
    payload.update(metrics)
    payload.update(scores)
    payload.update({
        "evidence_available": True,
        "evidence_regime": evidence_regime,
        "evidence_vs_runner_match": regime_match,
        "reason_codes": reasons,
        "r59_0_r7_passed": True,
    })
    return payload


def run_once(args) -> dict:
    evidence = build_evidence(args.dashboard_dir, args.allow_public_network, args.timeout)
    write_json(args.output, evidence)
    append_csv(args.history, evidence)
    if args.progress:
        print(
            f"r59.0-r7 evidence={evidence.get('evidence_regime')} runner_detected={evidence.get('detected_regime')} "
            f"match={evidence.get('evidence_vs_runner_match')} btc24h={evidence.get('btc_24h_change_percent')} "
            f"breadth={evidence.get('market_breadth_up_count')}/{evidence.get('market_breadth_down_count')} "
            f"avg_abs={evidence.get('average_abs_24h_move_percent')} network={evidence.get('network_used')}"
        )
    return evidence


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser()
    p.add_argument("--dashboard-dir", type=Path, default=DEFAULT_DASHBOARD_DIR)
    p.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    p.add_argument("--history", type=Path, default=DEFAULT_HISTORY)
    p.add_argument("--allow-public-network", action="store_true")
    p.add_argument("--progress", action="store_true")
    p.add_argument("--watch", action="store_true")
    p.add_argument("--interval-seconds", type=float, default=60.0)
    p.add_argument("--timeout", type=int, default=10)
    return p


def main() -> int:
    args = build_parser().parse_args()
    if args.watch:
        while True:
            run_once(args)
            time.sleep(args.interval_seconds)
    evidence = run_once(args)
    for key in [
        "r59_0_r7_status", "r59_0_r7_decision", "version", "evidence_available", "evidence_regime",
        "detected_regime", "active_regime", "evidence_vs_runner_match", "btc_24h_change_percent",
        "market_breadth_up_count", "market_breadth_down_count", "average_abs_24h_move_percent",
        "volatility_proxy_percent", "network_used", "private_endpoint_used", "signed_request_used",
        "order_endpoint_used", "real_order_submitted", "live_trading", "r59_0_r7_passed",
    ]:
        print(f"{key}={evidence.get(key)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
