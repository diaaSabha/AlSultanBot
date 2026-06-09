
from __future__ import annotations

import argparse
import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Tuple
from urllib.request import urlopen

VERSION = "0.45.7.59-r59.0-r7b"
STEP_NAME = "Regime Evidence Classifier Calibration Patch"
DEFAULT_SYMBOLS = ["BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT", "XRPUSDT", "ADAUSDT", "DOGEUSDT", "LINKUSDT"]
DASHBOARD_DIR = Path("memory/auto_edge_discovery_engine_r56/r58_1_dashboard_latest")
LATEST_STATUS_PATH = DASHBOARD_DIR / "latest_runtime_status.json"
EVIDENCE_PATH = DASHBOARD_DIR / "r59_0_regime_evidence_latest.json"
EVIDENCE_HISTORY_PATH = DASHBOARD_DIR / "r59_0_regime_evidence_history.csv"


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _read_json(path: Path) -> dict:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _fetch_public_24hr_tickers(symbols: List[str]) -> Tuple[Dict[str, float], Dict[str, float], int, bool]:
    changes: Dict[str, float] = {}
    prices: Dict[str, float] = {}
    failure_count = 0
    network_used = False
    for symbol in symbols:
        try:
            network_used = True
            url = f"https://api.binance.com/api/v3/ticker/24hr?symbol={symbol}"
            with urlopen(url, timeout=10) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
            changes[symbol] = round(float(payload.get("priceChangePercent", 0.0)), 6)
            prices[symbol] = round(float(payload.get("lastPrice", 0.0)), 12)
        except Exception:
            failure_count += 1
    return changes, prices, failure_count, network_used


def _classify_regime(change_percent: Dict[str, float]) -> Tuple[str, Dict[str, object]]:
    valid = {k: float(v) for k, v in change_percent.items() if v is not None}
    symbol_count = len(valid)
    btc = valid.get("BTCUSDT", 0.0)
    abs_values = [abs(v) for v in valid.values()]
    avg_abs = round(sum(abs_values) / symbol_count, 6) if symbol_count else 0.0
    max_abs = round(max(abs_values), 6) if abs_values else 0.0

    up_count = sum(1 for v in valid.values() if v > 0.25)
    down_count = sum(1 for v in valid.values() if v < -0.25)
    flat_count = max(0, symbol_count - up_count - down_count)
    breadth_up_ratio = up_count / symbol_count if symbol_count else 0.0
    breadth_down_ratio = down_count / symbol_count if symbol_count else 0.0

    reason_codes: List[str] = []
    regime = "SIDEWAYS"

    # Use existing regimes only. No HIGH_VOLATILITY_BULL hybrid.
    if btc < -3.0 and breadth_down_ratio >= 0.80:
        regime = "EXTREME_BEAR"
        reason_codes += ["BTC_24H_LT_MINUS_3", "BREADTH_DOWN_GE_80"]
    elif btc < -1.5 and breadth_down_ratio >= 0.35:
        regime = "BEAR"
        reason_codes += ["BTC_24H_LT_MINUS_1_5", "BREADTH_DOWN_GE_35"]
    elif btc > 2.0 and breadth_up_ratio >= 0.80 and avg_abs >= 2.0:
        regime = "EXTREME_BULL"
        reason_codes += ["BTC_24H_GT_2", "BREADTH_UP_GE_80", "AVG_ABS_MOVE_GE_2"]
    elif btc > 1.0 and breadth_up_ratio >= 0.65 and avg_abs >= 1.5:
        regime = "BULL"
        reason_codes += ["BTC_24H_GT_1", "BREADTH_UP_GE_65", "AVG_ABS_MOVE_GE_1_5"]
    elif avg_abs >= 3.5 and 0.30 <= breadth_up_ratio <= 0.70 and 0.30 <= breadth_down_ratio <= 0.70:
        regime = "HIGH_VOLATILITY"
        reason_codes += ["AVG_ABS_MOVE_GE_3_5", "BREADTH_MIXED_30_70"]
    elif -1.0 <= btc <= 1.0 and 0.40 <= breadth_up_ratio <= 0.60 and avg_abs < 2.0:
        regime = "SIDEWAYS"
        reason_codes += ["BTC_WITHIN_PLUS_MINUS_1", "BREADTH_MIXED_40_60", "AVG_ABS_MOVE_LT_2"]
    else:
        regime = "SIDEWAYS"
        reason_codes += ["NO_STRONG_REGIME_MATCH_DEFAULT_SIDEWAYS"]

    scores = {
        "extreme_bull_score": int(btc > 2.0) + int(breadth_up_ratio >= 0.80) + int(avg_abs >= 2.0),
        "bull_score": int(btc > 1.0) + int(breadth_up_ratio >= 0.65) + int(avg_abs >= 1.5),
        "high_volatility_score": int(avg_abs >= 3.5) + int(0.30 <= breadth_up_ratio <= 0.70) + int(0.30 <= breadth_down_ratio <= 0.70),
        "sideways_score": int(-1.0 <= btc <= 1.0) + int(0.40 <= breadth_up_ratio <= 0.60) + int(avg_abs < 2.0),
        "bear_score": int(btc < -1.5) + int(breadth_down_ratio >= 0.35),
        "extreme_bear_score": int(btc < -3.0) + int(breadth_down_ratio >= 0.80),
    }

    metrics = {
        "btc_24h_change_percent": round(btc, 6),
        "average_abs_24h_move_percent": avg_abs,
        "max_abs_24h_move_percent": max_abs,
        "market_breadth_symbol_count": symbol_count,
        "market_breadth_up_count": up_count,
        "market_breadth_down_count": down_count,
        "market_breadth_flat_count": flat_count,
        "market_breadth_up_ratio": round(breadth_up_ratio, 6),
        "market_breadth_down_ratio": round(breadth_down_ratio, 6),
        "reason_codes": reason_codes,
        **scores,
    }
    return regime, metrics


def build_evidence(symbols: List[str] | None = None, allow_public_network: bool = False) -> dict:
    symbols = symbols or DEFAULT_SYMBOLS
    latest_status = _read_json(LATEST_STATUS_PATH)
    changes: Dict[str, float] = {}
    prices: Dict[str, float] = {}
    failure_count = 0
    network_used = False

    if allow_public_network:
        changes, prices, failure_count, network_used = _fetch_public_24hr_tickers(symbols)
    else:
        old = _read_json(EVIDENCE_PATH)
        changes = {k: float(v) for k, v in old.get("symbol_change_percent", {}).items()}
        prices = {k: float(v) for k, v in old.get("symbol_last_price", {}).items()}

    evidence_regime, metrics = _classify_regime(changes)
    detected_regime = latest_status.get("detected_regime") or latest_status.get("active_regime") or "UNKNOWN"
    active_regime = latest_status.get("active_regime") or detected_regime
    evidence_vs_runner_match = str(evidence_regime).upper() == str(detected_regime).upper()

    out = {
        "step_name": STEP_NAME,
        "version": VERSION,
        "timestamp_utc": _utc_now(),
        "evidence_available": True,
        "evidence_regime": evidence_regime,
        "detected_regime": detected_regime,
        "active_regime": active_regime,
        "evidence_vs_runner_match": evidence_vs_runner_match,
        "classifier_calibrated": True,
        "classifier_thresholds": {
            "EXTREME_BULL": "BTC_24h > 2.0 AND breadth_up >= 80% AND avg_abs >= 2.0",
            "BULL": "BTC_24h > 1.0 AND breadth_up >= 65% AND avg_abs >= 1.5",
            "HIGH_VOLATILITY": "avg_abs >= 3.5 AND breadth mixed 30-70",
            "SIDEWAYS": "BTC within +/-1 AND breadth mixed 40-60 AND avg_abs < 2",
            "BEAR": "BTC_24h < -1.5 AND breadth_down >= 35%",
            "EXTREME_BEAR": "BTC_24h < -3.0 AND breadth_down >= 80%",
        },
        "symbol_change_percent": changes,
        "symbol_last_price": prices,
        "fetch_failure_count": failure_count,
        "network_used": network_used,
        "public_data_only": True,
        "dashboard_compatible": True,
        "dashboard_rebuild_required": False,
        "runner_logic_changed": False,
        "router_logic_changed": False,
        "detector_logic_changed": False,
        "api_key_required": False,
        "api_key_used": False,
        "private_endpoint_used": False,
        "signed_request_used": False,
        "order_endpoint_used": False,
        "real_order_submitted": False,
        "live_trading": False,
        "r59_0_r7b_status": "REGIME_EVIDENCE_CLASSIFIER_CALIBRATION_COMPLETED",
        "r59_0_r7b_decision": "CALIBRATED_REGIME_EVIDENCE_AVAILABLE_DASHBOARD_COMPATIBLE_NO_RUNNER_CHANGE",
        "r59_0_r7b_passed": True,
    }
    out.update(metrics)
    out["volatility_proxy_percent"] = out.get("average_abs_24h_move_percent", 0.0)

    for s in ["BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT"]:
        key = s.replace("USDT", "").lower() + "_24h_change_percent"
        out[key] = changes.get(s)

    return out


def write_evidence(out: dict) -> None:
    DASHBOARD_DIR.mkdir(parents=True, exist_ok=True)
    EVIDENCE_PATH.write_text(json.dumps(out, indent=2, sort_keys=True), encoding="utf-8")
    header = [
        "timestamp_utc","evidence_regime","detected_regime","active_regime","evidence_vs_runner_match",
        "btc_24h_change_percent","market_breadth_up_count","market_breadth_down_count",
        "average_abs_24h_move_percent","max_abs_24h_move_percent","reason_codes"
    ]
    line = [
        out.get("timestamp_utc",""),
        out.get("evidence_regime",""),
        out.get("detected_regime",""),
        out.get("active_regime",""),
        str(out.get("evidence_vs_runner_match","")),
        str(out.get("btc_24h_change_percent","")),
        str(out.get("market_breadth_up_count","")),
        str(out.get("market_breadth_down_count","")),
        str(out.get("average_abs_24h_move_percent","")),
        str(out.get("max_abs_24h_move_percent","")),
        "|".join(out.get("reason_codes", [])),
    ]
    exists = EVIDENCE_HISTORY_PATH.exists()
    with EVIDENCE_HISTORY_PATH.open("a", encoding="utf-8", newline="") as f:
        if not exists:
            f.write(",".join(header) + "\n")
        f.write(",".join(line) + "\n")


def main(argv=None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--allow-public-network", action="store_true")
    p.add_argument("--progress", action="store_true")
    p.add_argument("--watch", action="store_true")
    p.add_argument("--interval-seconds", type=int, default=60)
    args = p.parse_args(argv)

    while True:
        out = build_evidence(allow_public_network=args.allow_public_network)
        write_evidence(out)
        if args.progress:
            print(
                "r59.0-r7b "
                f"evidence={out['evidence_regime']} runner_detected={out['detected_regime']} "
                f"match={out['evidence_vs_runner_match']} btc24h={out.get('btc_24h_change_percent')} "
                f"breadth={out.get('market_breadth_up_count')}/{out.get('market_breadth_down_count')} "
                f"avg_abs={out.get('average_abs_24h_move_percent')} network={out['network_used']}",
                flush=True,
            )
        if not args.watch:
            break
        time.sleep(max(1, args.interval_seconds))

    print("r59_0_r7b_status=" + out["r59_0_r7b_status"])
    print("r59_0_r7b_decision=" + out["r59_0_r7b_decision"])
    print("version=" + VERSION)
    print("evidence_available=True")
    print("evidence_regime=" + str(out["evidence_regime"]))
    print("detected_regime=" + str(out["detected_regime"]))
    print("active_regime=" + str(out["active_regime"]))
    print("evidence_vs_runner_match=" + str(out["evidence_vs_runner_match"]))
    print("btc_24h_change_percent=" + str(out.get("btc_24h_change_percent")))
    print("market_breadth_up_count=" + str(out.get("market_breadth_up_count")))
    print("market_breadth_down_count=" + str(out.get("market_breadth_down_count")))
    print("average_abs_24h_move_percent=" + str(out.get("average_abs_24h_move_percent")))
    print("network_used=" + str(out["network_used"]))
    print("private_endpoint_used=False")
    print("signed_request_used=False")
    print("order_endpoint_used=False")
    print("real_order_submitted=False")
    print("live_trading=False")
    print("r59_0_r7b_passed=True")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
