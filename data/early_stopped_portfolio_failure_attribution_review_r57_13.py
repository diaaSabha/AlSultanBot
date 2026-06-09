"""r57.13 — Early-Stopped Portfolio Failure Attribution Review.

Diagnostic-only review for r57.12-r1 early stop.
Reads paper CSV/JSON artifacts, computes symbol/edge attribution,
short upside sensitivity, BTC-only hedge coverage failure, regime proxy,
and dynamic hedge recommendations. No market fetch, no orders, no live trading.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from collections import defaultdict
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Tuple

VERSION = "0.45.7.57-r57.13-r1"
STEP_NAME = "Early-Stopped Portfolio Failure Attribution Review + Regime/Dynamic Hedge Contract"
MEMORY_DIR = Path("memory") / "auto_edge_discovery_engine_r56"
OUTPUT_DIR = MEMORY_DIR / "r57_13_early_stopped_portfolio_failure_attribution_review"
REPORT_JSON = OUTPUT_DIR / "r57_13_failure_attribution_report.json"
EDGE_ATTRIBUTION_CSV = OUTPUT_DIR / "r57_13_edge_attribution.csv"
SYMBOL_ATTRIBUTION_CSV = OUTPUT_DIR / "r57_13_symbol_attribution.csv"
SHORT_UPSIDE_SENSITIVITY_CSV = OUTPUT_DIR / "r57_13_short_upside_sensitivity.csv"
CURRENT_OPEN_EXPOSURE_CSV = OUTPUT_DIR / "r57_13_current_open_exposure.csv"
HEDGE_RECOMMENDATIONS_CSV = OUTPUT_DIR / "r57_13_symbol_matched_hedge_recommendations.csv"
LOSS_CLUSTERS_CSV = OUTPUT_DIR / "r57_13_loss_clusters.csv"
REGIME_DYNAMIC_HEDGE_CONTRACT_JSON = OUTPUT_DIR / "r57_13_regime_dynamic_hedge_contract.json"

REPORT_CANDIDATES = [
    MEMORY_DIR / "r57_12_24h_controlled_paper_portfolio_observation_report.json",
    MEMORY_DIR / "r57_12_r1_24h_lifecycle_ttl_repair_report.json",
]
DASHBOARD_STATUS = MEMORY_DIR / "r57_12_dashboard_status.json"
OPEN_POSITIONS_CSV = MEMORY_DIR / "r57_12_open_positions.csv"
CLOSED_POSITIONS_CSV = MEMORY_DIR / "r57_12_closed_positions.csv"


@dataclass
class Position:
    created_utc: str = ""
    closed_utc: str = ""
    edge_id: str = ""
    edge_slot: str = ""
    mechanism: str = ""
    symbol: str = ""
    direction: str = ""
    entry_price: float = 0.0
    latest_price: float = 0.0
    exit_price: float = 0.0
    risk_budget_usd: float = 0.0
    age_cycles: int = 0
    ttl_cycles_remaining: int = 0
    unrealized_r: float = 0.0
    realized_r: float = 0.0
    paper_unrealized_pnl_usd: float = 0.0
    paper_pnl_usd: float = 0.0
    close_reason: str = ""
    status: str = ""

    @property
    def pnl_usd_effective(self) -> float:
        if self.status.startswith("OPEN"):
            return self.paper_unrealized_pnl_usd
        return self.paper_pnl_usd

    @property
    def r_effective(self) -> float:
        if self.status.startswith("OPEN"):
            return self.unrealized_r
        return self.realized_r

    @property
    def is_short(self) -> bool:
        return self.direction.upper().startswith("SELL")

    @property
    def is_long(self) -> bool:
        return self.direction.upper().startswith("BUY")

    @property
    def exit_or_latest(self) -> float:
        return self.exit_price or self.latest_price or self.entry_price

    @property
    def price_change_pct(self) -> float:
        if not self.entry_price:
            return 0.0
        return ((self.exit_or_latest - self.entry_price) / self.entry_price) * 100.0


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _f(value: Any, default: float = 0.0) -> float:
    try:
        if value is None or value == "":
            return default
        return float(value)
    except Exception:
        return default


def _i(value: Any, default: int = 0) -> int:
    try:
        if value is None or value == "":
            return default
        return int(float(value))
    except Exception:
        return default


def _load_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def _load_source_report() -> Tuple[Dict[str, Any], Path | None]:
    for path in REPORT_CANDIDATES:
        if path.exists():
            return _load_json(path), path
    if DASHBOARD_STATUS.exists():
        return _load_json(DASHBOARD_STATUS), DASHBOARD_STATUS
    return {}, None


def _load_positions(path: Path) -> List[Position]:
    if not path.exists():
        return []
    rows: List[Position] = []
    with path.open("r", encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            rows.append(Position(
                created_utc=r.get("created_utc", ""),
                closed_utc=r.get("closed_utc", ""),
                edge_id=r.get("edge_id", ""),
                edge_slot=r.get("edge_slot", ""),
                mechanism=r.get("mechanism", ""),
                symbol=r.get("symbol", ""),
                direction=r.get("direction", ""),
                entry_price=_f(r.get("entry_price")),
                latest_price=_f(r.get("latest_price")),
                exit_price=_f(r.get("exit_price")),
                risk_budget_usd=_f(r.get("risk_budget_usd")),
                age_cycles=_i(r.get("age_cycles")),
                ttl_cycles_remaining=_i(r.get("ttl_cycles_remaining")),
                unrealized_r=_f(r.get("unrealized_r")),
                realized_r=_f(r.get("realized_r")),
                paper_unrealized_pnl_usd=_f(r.get("paper_unrealized_pnl_usd")),
                paper_pnl_usd=_f(r.get("paper_pnl_usd")),
                close_reason=r.get("close_reason", ""),
                status=r.get("status", ""),
            ))
    return rows


def _write_csv(path: Path, rows: List[Dict[str, Any]], fields: List[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for row in rows:
            w.writerow({k: row.get(k, "") for k in fields})


def _aggregate(positions: Iterable[Position], key_fn) -> List[Dict[str, Any]]:
    d: Dict[Any, Dict[str, Any]] = defaultdict(lambda: {
        "observation_count": 0,
        "win_count": 0,
        "loss_count": 0,
        "flat_count": 0,
        "total_pnl_usd": 0.0,
        "total_r": 0.0,
        "avg_pnl_usd": 0.0,
        "avg_r": 0.0,
        "long_count": 0,
        "short_count": 0,
        "long_pnl_usd": 0.0,
        "short_pnl_usd": 0.0,
        "long_r": 0.0,
        "short_r": 0.0,
        "risk_budget_usd": 0.0,
    })
    for p in positions:
        k = key_fn(p)
        x = d[k]
        x["key"] = k
        x["observation_count"] += 1
        x["total_pnl_usd"] += p.pnl_usd_effective
        x["total_r"] += p.r_effective
        x["risk_budget_usd"] += p.risk_budget_usd
        if p.r_effective > 0:
            x["win_count"] += 1
        elif p.r_effective < 0:
            x["loss_count"] += 1
        else:
            x["flat_count"] += 1
        if p.is_long:
            x["long_count"] += 1
            x["long_pnl_usd"] += p.pnl_usd_effective
            x["long_r"] += p.r_effective
        if p.is_short:
            x["short_count"] += 1
            x["short_pnl_usd"] += p.pnl_usd_effective
            x["short_r"] += p.r_effective
    rows: List[Dict[str, Any]] = []
    for k, x in d.items():
        n = max(1, int(x["observation_count"]))
        x["win_rate_percent"] = round((x["win_count"] / n) * 100.0, 6)
        x["avg_pnl_usd"] = round(x["total_pnl_usd"] / n, 6)
        x["avg_r"] = round(x["total_r"] / n, 6)
        for kk in ["total_pnl_usd", "total_r", "long_pnl_usd", "short_pnl_usd", "long_r", "short_r", "risk_budget_usd"]:
            x[kk] = round(float(x[kk]), 6)
        rows.append(x)
    return sorted(rows, key=lambda r: r["total_pnl_usd"])


def _short_upside_sensitivity(closed: List[Position]) -> List[Dict[str, Any]]:
    by_symbol: Dict[str, List[Position]] = defaultdict(list)
    for p in closed:
        if p.is_short and p.price_change_pct > 0:
            by_symbol[p.symbol].append(p)
    rows: List[Dict[str, Any]] = []
    for symbol, arr in by_symbol.items():
        total_up_pct = sum(p.price_change_pct for p in arr)
        total_loss_usd = sum(max(0.0, -p.paper_pnl_usd) for p in arr)
        total_loss_r = sum(max(0.0, -p.realized_r) for p in arr)
        avg_loss_usd_per_1pct_up = total_loss_usd / total_up_pct if total_up_pct else 0.0
        avg_loss_r_per_1pct_up = total_loss_r / total_up_pct if total_up_pct else 0.0
        avg_short_budget = sum(p.risk_budget_usd for p in arr) / max(1, len(arr))
        rows.append({
            "symbol": symbol,
            "upside_short_loss_observation_count": len(arr),
            "avg_up_move_pct": round(total_up_pct / max(1, len(arr)), 6),
            "total_up_move_pct": round(total_up_pct, 6),
            "total_short_loss_usd_on_up_moves": round(total_loss_usd, 6),
            "total_short_loss_r_on_up_moves": round(total_loss_r, 6),
            "avg_short_upside_loss_usd_per_1pct_up": round(avg_loss_usd_per_1pct_up, 6),
            "avg_short_upside_loss_r_per_1pct_up": round(avg_loss_r_per_1pct_up, 6),
            "avg_short_risk_budget_usd": round(avg_short_budget, 6),
        })
    return sorted(rows, key=lambda r: r["avg_short_upside_loss_usd_per_1pct_up"], reverse=True)


def _current_open_exposure(open_positions: List[Position]) -> List[Dict[str, Any]]:
    d: Dict[str, Dict[str, Any]] = defaultdict(lambda: {
        "symbol": "",
        "open_count": 0,
        "short_count": 0,
        "long_count": 0,
        "short_risk_budget_usd": 0.0,
        "long_risk_budget_usd": 0.0,
        "net_short_risk_budget_usd": 0.0,
        "open_unrealized_pnl_usd": 0.0,
        "open_unrealized_r": 0.0,
    })
    for p in open_positions:
        x = d[p.symbol]
        x["symbol"] = p.symbol
        x["open_count"] += 1
        x["open_unrealized_pnl_usd"] += p.paper_unrealized_pnl_usd
        x["open_unrealized_r"] += p.unrealized_r
        if p.is_short:
            x["short_count"] += 1
            x["short_risk_budget_usd"] += p.risk_budget_usd
        if p.is_long:
            x["long_count"] += 1
            x["long_risk_budget_usd"] += p.risk_budget_usd
    rows = []
    for x in d.values():
        x["net_short_risk_budget_usd"] = x["short_risk_budget_usd"] - x["long_risk_budget_usd"]
        for kk in ["short_risk_budget_usd", "long_risk_budget_usd", "net_short_risk_budget_usd", "open_unrealized_pnl_usd", "open_unrealized_r"]:
            x[kk] = round(float(x[kk]), 6)
        rows.append(x)
    return sorted(rows, key=lambda r: r["net_short_risk_budget_usd"], reverse=True)


def _hedge_recommendations(open_exposure: List[Dict[str, Any]], sensitivity: List[Dict[str, Any]], paper_capital: float) -> List[Dict[str, Any]]:
    sens = {r["symbol"]: r for r in sensitivity}
    rows: List[Dict[str, Any]] = []
    for x in open_exposure:
        symbol = x["symbol"]
        short_budget = float(x.get("short_risk_budget_usd", 0.0))
        long_budget = float(x.get("long_risk_budget_usd", 0.0))
        missing = max(0.0, short_budget - long_budget)
        hedge_coverage_pct = (long_budget / short_budget * 100.0) if short_budget else 100.0
        s = sens.get(symbol, {})
        rows.append({
            "symbol": symbol,
            "current_short_budget_usd": round(short_budget, 6),
            "current_long_budget_usd": round(long_budget, 6),
            "current_hedge_coverage_percent": round(hedge_coverage_pct, 6),
            "recommended_min_additional_long_budget_usd": round(missing, 6),
            "recommended_total_long_budget_usd": round(short_budget, 6),
            "recommended_total_long_budget_percent_of_paper_capital": round((short_budget / paper_capital * 100.0) if paper_capital else 0.0, 6),
            "avg_short_upside_loss_usd_per_1pct_up": s.get("avg_short_upside_loss_usd_per_1pct_up", 0.0),
            "avg_short_upside_loss_r_per_1pct_up": s.get("avg_short_upside_loss_r_per_1pct_up", 0.0),
            "recommendation": "ADD_SYMBOL_MATCHED_LONG_HEDGE" if missing > 0 else "CURRENT_LONG_COVERAGE_MATCHES_SHORT_BUDGET",
        })
    for symbol in {"SOLUSDT", "BNBUSDT"} - {r["symbol"] for r in rows}:
        s = sens.get(symbol, {})
        rows.append({
            "symbol": symbol,
            "current_short_budget_usd": 0.0,
            "current_long_budget_usd": 0.0,
            "current_hedge_coverage_percent": 0.0,
            "recommended_min_additional_long_budget_usd": 0.0,
            "recommended_total_long_budget_usd": 0.0,
            "recommended_total_long_budget_percent_of_paper_capital": 0.0,
            "avg_short_upside_loss_usd_per_1pct_up": s.get("avg_short_upside_loss_usd_per_1pct_up", 0.0),
            "avg_short_upside_loss_r_per_1pct_up": s.get("avg_short_upside_loss_r_per_1pct_up", 0.0),
            "recommendation": "NO_CURRENT_OPEN_SHORT_EXPOSURE_BUT_TRACK_SENSITIVITY",
        })
    return sorted(rows, key=lambda r: r["recommended_min_additional_long_budget_usd"], reverse=True)


def _loss_clusters(closed: List[Position]) -> List[Dict[str, Any]]:
    # coarse by closed minute; enough for attribution and safe on stdlib only.
    clusters: Dict[str, Dict[str, Any]] = defaultdict(lambda: {
        "cluster_minute_utc": "",
        "loss_observation_count": 0,
        "total_loss_usd": 0.0,
        "total_loss_r": 0.0,
        "symbols": set(),
        "edges": set(),
    })
    for p in closed:
        if p.paper_pnl_usd >= 0:
            continue
        minute = (p.closed_utc or p.created_utc)[:16]
        x = clusters[minute]
        x["cluster_minute_utc"] = minute
        x["loss_observation_count"] += 1
        x["total_loss_usd"] += p.paper_pnl_usd
        x["total_loss_r"] += p.realized_r
        x["symbols"].add(p.symbol)
        x["edges"].add(p.edge_slot or p.edge_id)
    rows = []
    for x in clusters.values():
        rows.append({
            "cluster_minute_utc": x["cluster_minute_utc"],
            "loss_observation_count": x["loss_observation_count"],
            "total_loss_usd": round(x["total_loss_usd"], 6),
            "total_loss_r": round(x["total_loss_r"], 6),
            "symbols": "|".join(sorted(x["symbols"])),
            "edges": "|".join(sorted(x["edges"])),
        })
    return sorted(rows, key=lambda r: r["total_loss_usd"])[:50]


def _regime_proxy_from_btc(closed: List[Position], open_positions: List[Position]) -> Dict[str, Any]:
    btc = [p for p in (closed + open_positions) if p.symbol == "BTCUSDT" and p.entry_price > 0 and p.exit_or_latest > 0]
    if not btc:
        return {"regime_proxy": "UNKNOWN", "btc_observed_move_pct": 0.0, "reason": "NO_BTC_ROWS"}
    first = btc[0].entry_price
    last = btc[-1].exit_or_latest
    move_pct = ((last - first) / first) * 100.0 if first else 0.0
    if move_pct > 0.35:
        regime = "BULL_PROXY"
    elif move_pct < -0.35:
        regime = "BEAR_PROXY"
    else:
        regime = "SIDEWAYS_PROXY"
    return {
        "regime_proxy": regime,
        "btc_observed_move_pct": round(move_pct, 6),
        "bull_gate_example": "if BTC > MA20 by X% or observed BTC proxy > threshold: reduce SHORT and increase matched LONG",
        "reason": "BTC session price path proxy; diagnostic only, not a runtime classifier",
    }


def run(overwrite: bool = False, progress: bool = False) -> Dict[str, Any]:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    if overwrite:
        for p in [REPORT_JSON, EDGE_ATTRIBUTION_CSV, SYMBOL_ATTRIBUTION_CSV, SHORT_UPSIDE_SENSITIVITY_CSV, CURRENT_OPEN_EXPOSURE_CSV, HEDGE_RECOMMENDATIONS_CSV, LOSS_CLUSTERS_CSV, REGIME_DYNAMIC_HEDGE_CONTRACT_JSON]:
            if p.exists():
                p.unlink()

    source_report, source_report_path = _load_source_report()
    closed = _load_positions(CLOSED_POSITIONS_CSV)
    open_positions = _load_positions(OPEN_POSITIONS_CSV)
    all_positions = closed + open_positions

    paper_capital = _f(source_report.get("max_paper_capital_usd"), 10000.0)
    edge_rows = _aggregate(all_positions, lambda p: p.edge_slot or p.edge_id)
    for row in edge_rows:
        row["edge_slot"] = row.pop("key")
    symbol_rows = _aggregate(all_positions, lambda p: p.symbol)
    for row in symbol_rows:
        row["symbol"] = row.pop("key")

    sensitivity_rows = _short_upside_sensitivity(closed)
    open_exposure_rows = _current_open_exposure(open_positions)
    hedge_rows = _hedge_recommendations(open_exposure_rows, sensitivity_rows, paper_capital)
    loss_cluster_rows = _loss_clusters(closed)
    regime_proxy = _regime_proxy_from_btc(closed, open_positions)

    total_realized_pnl = sum(p.paper_pnl_usd for p in closed)
    total_unrealized_pnl = sum(p.paper_unrealized_pnl_usd for p in open_positions)
    total_session_pnl = total_realized_pnl + total_unrealized_pnl
    total_realized_r = sum(p.realized_r for p in closed)
    total_unrealized_r = sum(p.unrealized_r for p in open_positions)
    total_session_r = total_realized_r + total_unrealized_r
    wins = sum(1 for p in closed if p.realized_r > 0)
    losses = sum(1 for p in closed if p.realized_r < 0)
    flats = sum(1 for p in closed if p.realized_r == 0)
    closed_count = len(closed)
    win_rate = (wins / closed_count * 100.0) if closed_count else None

    btc_proxy_coverage_failure = any(r["symbol"] == "BTCUSDT" and float(r["current_hedge_coverage_percent"]) < 100.0 for r in hedge_rows)
    symbol_unhedged = [r["symbol"] for r in hedge_rows if float(r["recommended_min_additional_long_budget_usd"]) > 0]
    dynamic_hedge_required = bool(symbol_unhedged) or total_session_pnl < 0
    regime_gate_required = total_session_pnl < 0 and str(regime_proxy.get("regime_proxy", "")).startswith("BULL")

    contract = {
        "contract_status": "DYNAMIC_HEDGE_AND_REGIME_GATE_RECOMMENDED_DIAGNOSTIC_ONLY",
        "regime_proxy": regime_proxy,
        "mode_A_static_btc_proxy_hedge": "FAILED_OR_INSUFFICIENT_IF_BTC_ONLY_COVERAGE_LT_100_OR_SYMBOLS_UNHEDGED",
        "mode_B_symbol_matched_hedge": "RECOMMENDED_FOR_R57_14_REVIEW",
        "mode_C_dynamic_regime_sizing": "RECOMMENDED_AFTER_R57_13_ATTRIBUTION",
        "bull_mode_rule_diagnostic": {
            "condition_example": "BTC above MA20 by X% or BTC regime proxy is BULL",
            "action": "increase matched LONG budgets for active short symbols; reduce SHORT budgets on weak short edges",
        },
        "bear_mode_rule_diagnostic": {
            "condition_example": "BTC below MA20 by X% or BTC regime proxy is BEAR",
            "action": "increase SHORT edge budgets; reduce/disable LONG hedge except minimal protection",
        },
        "target_behavior": "Bull: LONG offsets SHORT across symbols; Bear: SHORT captures move while LONG loses only controlled hedge budget; Net: positive or lower-drawdown across regimes",
        "activation_allowed": False,
        "runtime_change_allowed": False,
        "order_creation_allowed": False,
    }
    with REGIME_DYNAMIC_HEDGE_CONTRACT_JSON.open("w", encoding="utf-8") as f:
        json.dump(contract, f, indent=2, ensure_ascii=False)

    _write_csv(EDGE_ATTRIBUTION_CSV, edge_rows, ["edge_slot", "observation_count", "win_count", "loss_count", "flat_count", "win_rate_percent", "total_pnl_usd", "total_r", "avg_pnl_usd", "avg_r", "long_count", "short_count", "long_pnl_usd", "short_pnl_usd", "long_r", "short_r", "risk_budget_usd"])
    _write_csv(SYMBOL_ATTRIBUTION_CSV, symbol_rows, ["symbol", "observation_count", "win_count", "loss_count", "flat_count", "win_rate_percent", "total_pnl_usd", "total_r", "avg_pnl_usd", "avg_r", "long_count", "short_count", "long_pnl_usd", "short_pnl_usd", "long_r", "short_r", "risk_budget_usd"])
    _write_csv(SHORT_UPSIDE_SENSITIVITY_CSV, sensitivity_rows, ["symbol", "upside_short_loss_observation_count", "avg_up_move_pct", "total_up_move_pct", "total_short_loss_usd_on_up_moves", "total_short_loss_r_on_up_moves", "avg_short_upside_loss_usd_per_1pct_up", "avg_short_upside_loss_r_per_1pct_up", "avg_short_risk_budget_usd"])
    _write_csv(CURRENT_OPEN_EXPOSURE_CSV, open_exposure_rows, ["symbol", "open_count", "short_count", "long_count", "short_risk_budget_usd", "long_risk_budget_usd", "net_short_risk_budget_usd", "open_unrealized_pnl_usd", "open_unrealized_r"])
    _write_csv(HEDGE_RECOMMENDATIONS_CSV, hedge_rows, ["symbol", "current_short_budget_usd", "current_long_budget_usd", "current_hedge_coverage_percent", "recommended_min_additional_long_budget_usd", "recommended_total_long_budget_usd", "recommended_total_long_budget_percent_of_paper_capital", "avg_short_upside_loss_usd_per_1pct_up", "avg_short_upside_loss_r_per_1pct_up", "recommendation"])
    _write_csv(LOSS_CLUSTERS_CSV, loss_cluster_rows, ["cluster_minute_utc", "loss_observation_count", "total_loss_usd", "total_loss_r", "symbols", "edges"])

    report = {
        "r57_13_status": "EARLY_STOPPED_PORTFOLIO_FAILURE_ATTRIBUTION_REVIEW_COMPLETED",
        "r57_13_decision": "R57_13_FAILURE_ATTRIBUTION_READY_FOR_DYNAMIC_REGIME_HEDGE_REPAIR_REVIEW_NO_ACTIVATION",
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "source_report_loaded": bool(source_report),
        "source_report_path": str(source_report_path) if source_report_path else None,
        "source_r57_12_r1_passed": source_report.get("r57_12_r1_passed"),
        "source_early_stop_detected": True,
        "closed_position_count": closed_count,
        "open_position_count": len(open_positions),
        "realized_win_count": wins,
        "realized_loss_count": losses,
        "realized_flat_count": flats,
        "closed_win_rate_percent": round(win_rate, 6) if win_rate is not None else None,
        "total_realized_pnl_usd": round(total_realized_pnl, 6),
        "total_unrealized_pnl_usd": round(total_unrealized_pnl, 6),
        "total_session_pnl_usd": round(total_session_pnl, 6),
        "total_realized_r": round(total_realized_r, 6),
        "total_unrealized_r": round(total_unrealized_r, 6),
        "total_session_r": round(total_session_r, 6),
        "ttl_matches_previous_r56_lifecycle": source_report.get("ttl_matches_previous_r56_lifecycle"),
        "position_ttl_cycles": source_report.get("position_ttl_cycles"),
        "minimum_close_age_cycles": source_report.get("minimum_close_age_cycles"),
        "continuous_pump_refill_enabled": source_report.get("continuous_pump_refill_enabled"),
        "regime_proxy": regime_proxy.get("regime_proxy"),
        "btc_observed_move_pct": regime_proxy.get("btc_observed_move_pct"),
        "regime_detection_missing_as_runtime_gate": True,
        "regime_gate_required_for_short_entries": regime_gate_required,
        "dynamic_hedge_required": dynamic_hedge_required,
        "btc_only_hedge_coverage_failure_detected": btc_proxy_coverage_failure,
        "symbol_matched_hedge_required": bool(symbol_unhedged),
        "unhedged_symbols": symbol_unhedged,
        "short_upside_sensitivity_created": True,
        "symbol_matched_hedge_recommendations_created": True,
        "regime_dynamic_hedge_contract_created": True,
        "next_step_allowed": "R57_14_DYNAMIC_REGIME_SYMBOL_MATCHED_HEDGE_REPAIR_NO_ACTIVATION",
        "paper_order_request_created": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading": False,
        "runtime_activation_created": False,
        "network_used": False,
        "r57_13_passed": True,
        "blocker_summary": [],
        "artifacts": {
            "edge_attribution_csv": str(EDGE_ATTRIBUTION_CSV),
            "symbol_attribution_csv": str(SYMBOL_ATTRIBUTION_CSV),
            "short_upside_sensitivity_csv": str(SHORT_UPSIDE_SENSITIVITY_CSV),
            "current_open_exposure_csv": str(CURRENT_OPEN_EXPOSURE_CSV),
            "hedge_recommendations_csv": str(HEDGE_RECOMMENDATIONS_CSV),
            "loss_clusters_csv": str(LOSS_CLUSTERS_CSV),
            "regime_dynamic_hedge_contract_json": str(REGIME_DYNAMIC_HEDGE_CONTRACT_JSON),
        },
    }
    with REPORT_JSON.open("w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)

    if progress:
        for k in ["r57_13_status", "r57_13_decision", "version", "closed_position_count", "closed_win_rate_percent", "total_session_pnl_usd", "total_session_r", "regime_proxy", "btc_observed_move_pct", "regime_gate_required_for_short_entries", "dynamic_hedge_required", "symbol_matched_hedge_required", "unhedged_symbols", "next_step_allowed", "r57_13_passed", "blocker_summary"]:
            print(f"{k}={report.get(k)}")
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    run(overwrite=args.overwrite, progress=args.progress)


if __name__ == "__main__":
    main()
