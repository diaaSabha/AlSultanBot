from __future__ import annotations

import argparse
import csv
import json
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import urlopen

from data.dynamic_regime_detector_r59_0 import DynamicRegimeDetectorR590, BREADTH_SYMBOLS
from data.regime_stability_guard_r59_0 import RegimeStabilityGuardR590
from data.adaptive_edge_router_r59_0 import AdaptiveEdgeRouterR590, EDGE_CATALOG_R59

VERSION = "0.45.7.59-r59.0-r4"
STEP_NAME = "Cost-Aware Observation Exit Gate + Minimum Net Profit Filter"
DEFAULT_OUT = Path("memory") / "auto_edge_discovery_engine_r56" / "r59_0_r4_cost_aware_observation_exit_gate"
LATEST_DIR = Path("memory") / "auto_edge_discovery_engine_r56" / "r58_1_dashboard_latest"

OFFLINE_PRICES = {
    "BTCUSDT": [60000, 60400, 61000, 61700, 62300, 62900, 63300, 63600, 64000, 64200],
    "ETHUSDT": [1600, 1610, 1625, 1640, 1655, 1670, 1680, 1688, 1695, 1700],
    "BNBUSDT": [585, 588, 591, 594, 597, 599, 601, 603, 604, 605],
    "SOLUSDT": [64, 64.5, 65.2, 65.8, 66.3, 66.7, 67.0, 67.2, 67.5, 67.7],
    "XRPUSDT": [0.50, 0.505, 0.512, 0.518, 0.522, 0.526, 0.528, 0.531, 0.533, 0.534],
    "ADAUSDT": [0.41, 0.414, 0.419, 0.424, 0.428, 0.431, 0.434, 0.436, 0.438, 0.439],
}


@dataclass
class OpenObservation:
    observation_id: str
    edge_id: str
    edge_name: str
    edge_type: str
    symbol: str
    direction: str
    entry_cycle: int
    entry_timestamp_utc: str
    min_hold_cycles: int
    max_ttl_cycles: int
    entry_price: float
    applied_budget_usd: float
    active_regime: str
    detected_regime: str
    confidence_points: int
    confidence_ratio: float
    risk_multiplier: float
    estimated_round_trip_cost_usd: float
    paper_order_created: bool = False
    real_order_created: bool = False


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")


def append_csv(path: Path, row: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    exists = path.exists()
    with path.open("a", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(row.keys()))
        if not exists:
            writer.writeheader()
        writer.writerow(row)


def overwrite_csv(path: Path, rows: list[dict], fieldnames: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def fetch_prices(allow_public_network: bool, cycle: int) -> tuple[dict[str, float], bool, str]:
    if allow_public_network:
        try:
            with urlopen("https://api.binance.com/api/v3/ticker/24hr", timeout=10) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
            prices = {}
            for item in payload:
                symbol = item.get("symbol")
                if symbol in BREADTH_SYMBOLS:
                    prices[symbol] = float(item.get("lastPrice"))
            if len(prices) == len(BREADTH_SYMBOLS):
                return prices, True, "BINANCE_PUBLIC_24HR_TICKER"
        except Exception:
            pass
    return {symbol: float(values[(cycle - 1) % len(values)]) for symbol, values in OFFLINE_PRICES.items()}, False, "LOCAL_OFFLINE_PUBLIC_FIXTURE"


def observation_cost_usd(notional_usd: float, fee_bps: float, spread_bps: float, slippage_bps: float) -> float:
    return notional_usd * (fee_bps + spread_bps + slippage_bps) / 10000.0


def gross_pnl_usd(obs: OpenObservation, current_price: float) -> float:
    if obs.direction == "LONG":
        return (current_price - obs.entry_price) / obs.entry_price * obs.applied_budget_usd
    return (obs.entry_price - current_price) / obs.entry_price * obs.applied_budget_usd


def regime_invalidates_observation(obs: OpenObservation, active_regime: str) -> bool:
    if obs.direction == "SHORT" and active_regime == "EXTREME_BULL":
        return True
    if obs.direction == "LONG" and active_regime in {"BEAR", "EXTREME_BEAR"}:
        return True
    if obs.edge_type == "TREND_BULL_LONG" and active_regime == "SIDEWAYS":
        return True
    return False


def evaluate_close(obs: OpenObservation, cycle: int, current_price: float, active_regime: str, args: argparse.Namespace) -> tuple[bool, str, dict]:
    age = cycle - obs.entry_cycle
    gross = gross_pnl_usd(obs, current_price)
    cost = obs.estimated_round_trip_cost_usd
    net = gross - cost
    min_net = args.minimum_net_profit_usd
    required = max(min_net, cost * args.cost_coverage_multiplier)
    diagnostics = {
        "gross_unrealized_pnl_usd": round(gross, 6),
        "estimated_round_trip_cost_usd": round(cost, 6),
        "net_unrealized_after_costs_usd": round(net, 6),
        "required_net_profit_usd": round(required, 6),
        "observation_age_cycles": age,
    }

    if age < args.min_hold_cycles:
        return False, "MIN_HOLD_ACTIVE", diagnostics
    if net >= required:
        return True, "CLOSED_NET_PROFIT_TARGET", diagnostics
    if regime_invalidates_observation(obs, active_regime):
        return True, "CLOSED_REGIME_INVALIDATION", diagnostics
    if gross <= -abs(args.max_gross_loss_usd):
        return True, "CLOSED_MAX_GROSS_LOSS", diagnostics
    if age >= args.max_ttl_cycles:
        if args.close_at_max_ttl:
            return True, "CLOSED_MAX_TTL_COST_NOT_COVERED", diagnostics
        return False, "MAX_TTL_REACHED_COST_NOT_COVERED_HOLD", diagnostics
    if gross > 0 and net < required:
        return False, "COST_NOT_COVERED_HOLD", diagnostics
    return False, "NO_EXIT_CONDITION", diagnostics


def close_row(obs: OpenObservation, cycle: int, timestamp: str, exit_price: float, close_reason: str, diagnostics: dict) -> dict:
    net_after = diagnostics["net_unrealized_after_costs_usd"]
    net_r = net_after / max(obs.applied_budget_usd * 0.01, 1e-9)
    row = asdict(obs)
    row.update({
        "exit_cycle": cycle,
        "exit_timestamp_utc": timestamp,
        "exit_price": round(exit_price, 8),
        "gross_public_price_pnl_usd": diagnostics["gross_unrealized_pnl_usd"],
        "estimated_round_trip_cost_usd": diagnostics["estimated_round_trip_cost_usd"],
        "net_after_costs_pnl_usd": round(net_after, 6),
        "closed_paper_pnl_usd": round(net_after, 6),
        "net_r": round(net_r, 6),
        "pnl_positive": net_after > 0,
        "close_reason": close_reason,
        **diagnostics,
    })
    return row


def copy_latest(out: Path) -> None:
    LATEST_DIR.mkdir(parents=True, exist_ok=True)
    for file in out.glob("r59_0_r4_*"):
        if file.is_file():
            (LATEST_DIR / file.name).write_bytes(file.read_bytes())


def run(args: argparse.Namespace) -> dict:
    out = args.output_dir
    if args.overwrite and out.exists():
        for file in out.glob("r59_0_r4_*"):
            if file.is_file():
                file.unlink()
    out.mkdir(parents=True, exist_ok=True)
    LATEST_DIR.mkdir(parents=True, exist_ok=True)

    detector = DynamicRegimeDetectorR590()
    guard = RegimeStabilityGuardR590(
        confirmation_cycles=args.confirmation_cycles,
        minimum_run_length=args.minimum_run_length,
        transition_cooldown=args.transition_cooldown,
        flip_flop_guard=args.flip_flop_guard,
        flip_flop_window=args.flip_flop_window,
    )
    router = AdaptiveEdgeRouterR590(allow_extreme_bear_short=args.allow_extreme_bear_short)

    price_history = {symbol: [] for symbol in BREADTH_SYMBOLS}
    open_obs: list[OpenObservation] = []
    closed_rows: list[dict] = []
    hold_rows: list[dict] = []
    rejection_count = 0
    network_used = False
    market_source = "UNKNOWN"
    cycles = args.cycles or max(1, int((args.hours * 3600) / args.sleep_seconds))

    for cycle in range(1, cycles + 1):
        timestamp = utc_now()
        prices, used_network, market_source = fetch_prices(args.allow_public_network, cycle)
        network_used = network_used or used_network
        for symbol, price in prices.items():
            price_history[symbol].append(price)
            price_history[symbol] = price_history[symbol][-args.lookback_cycles:]

        detection = detector.classify(price_history)
        transition = guard.update(cycle, detection.detected_regime, detection.confidence_points, detection.max_points, detection.confidence_ratio)

        append_csv(out / "r59_0_r4_regime_transition_ledger.csv", {
            "cycle_id": cycle, "timestamp": timestamp, "previous_regime": transition.previous_regime,
            "detected_regime": transition.detected_regime, "active_regime": transition.active_regime,
            "confidence_points": transition.confidence_points, "max_points": transition.max_points,
            "confidence_ratio": transition.confidence_ratio, "transition_accepted": transition.transition_accepted,
            "rejection_reason": transition.rejection_reason, "cooldown_remaining": transition.cooldown_remaining,
            "confirmation_cycles_remaining": transition.confirmation_cycles_remaining, "active_run_length": transition.active_run_length,
            "m_btc_session": detection.features.m_btc_session, "m_btc_short": detection.features.m_btc_short,
            "breadth": detection.features.breadth, "volatility": detection.features.volatility,
            "funding_proxy": detection.features.funding_proxy, "volatility_bucket": detection.features.volatility_bucket,
            "breadth_erratic": detection.features.breadth_erratic,
        })

        remaining = []
        for obs in open_obs:
            should_close, close_reason, diag = evaluate_close(obs, cycle, prices[obs.symbol], transition.active_regime, args)
            if should_close:
                row = close_row(obs, cycle, timestamp, prices[obs.symbol], close_reason, diag)
                append_csv(out / "r59_0_r4_closed_observations.csv", row)
                closed_rows.append(row)
            else:
                hold = {**asdict(obs), "cycle_id": cycle, "timestamp": timestamp, "current_price": prices[obs.symbol], "hold_reason": close_reason, **diag}
                append_csv(out / "r59_0_r4_cost_hold_ledger.csv", hold)
                hold_rows.append(hold)
                remaining.append(obs)
        open_obs = remaining

        for edge in EDGE_CATALOG_R59:
            decision = router.route(edge, detection.detected_regime, transition.active_regime, detection.confidence_points, detection.confidence_ratio)
            decision_row = asdict(decision)
            decision_row.update({"cycle_id": cycle, "timestamp": timestamp})
            append_csv(out / "r59_0_r4_edge_permission_ledger.csv", decision_row)
            if not decision.allowed:
                rejection_count += 1
                append_csv(out / "r59_0_r4_edge_rejections.csv", {**decision_row, "rejection_reason": decision.reason})
                continue
            if len(open_obs) >= args.max_open_observations:
                append_csv(out / "r59_0_r4_edge_rejections.csv", {**decision_row, "rejection_reason": "MAX_OPEN_OBSERVATIONS_REACHED"})
                continue
            budget = args.budget_per_observation * decision.risk_multiplier
            cost = observation_cost_usd(budget, args.fee_bps_round_trip, args.spread_bps_round_trip, args.slippage_bps_round_trip)
            obs_id = f"R59_0_R4_OBS_C{cycle:05d}_{edge['edge_id'].replace(' ', '')}_{edge['symbol']}_{edge['edge_type']}"
            open_obs.append(OpenObservation(obs_id, edge["edge_id"], edge["edge_name"], edge["edge_type"], edge["symbol"], edge["direction"],
                                            cycle, timestamp, args.min_hold_cycles, args.max_ttl_cycles, round(prices[edge["symbol"]], 8),
                                            round(budget, 6), transition.active_regime, detection.detected_regime, detection.confidence_points,
                                            detection.confidence_ratio, decision.risk_multiplier, round(cost, 6)))

        open_fields = list(asdict(OpenObservation("", "", "", "", "", "", "", 0, "", 0, 0, 0, 0, "", "", 0, 0, 0, 0)).keys())
        overwrite_csv(out / "r59_0_r4_open_observations.csv", [asdict(o) for o in open_obs], open_fields)

        gross_total = sum(float(r["gross_public_price_pnl_usd"]) for r in closed_rows)
        net_total = sum(float(r["net_after_costs_pnl_usd"]) for r in closed_rows)
        cost_total = sum(float(r["estimated_round_trip_cost_usd"]) for r in closed_rows)
        positive = sum(1 for r in closed_rows if r["pnl_positive"])
        negative = sum(1 for r in closed_rows if (not r["pnl_positive"]) and float(r["net_after_costs_pnl_usd"]) < 0)
        flat = len(closed_rows) - positive - negative
        win_rate = positive / len(closed_rows) * 100 if closed_rows else 0.0
        net_r = sum(float(r["net_r"]) for r in closed_rows)
        cost_hold_count = sum(1 for r in hold_rows if r.get("hold_reason") == "COST_NOT_COVERED_HOLD")
        max_ttl_hold_count = sum(1 for r in hold_rows if r.get("hold_reason") == "MAX_TTL_REACHED_COST_NOT_COVERED_HOLD")
        close_reason_counts = {}
        for row in closed_rows:
            close_reason_counts[row["close_reason"]] = close_reason_counts.get(row["close_reason"], 0) + 1

        append_csv(out / "r59_0_r4_portfolio_pnl_timeseries.csv", {
            "cycle_id": cycle, "timestamp": timestamp, "detected_regime": detection.detected_regime,
            "active_regime": transition.active_regime, "confidence_points": detection.confidence_points,
            "confidence_ratio": detection.confidence_ratio, "open_observation_count": len(open_obs),
            "closed_observation_count": len(closed_rows), "cost_hold_count": cost_hold_count,
            "max_ttl_hold_count": max_ttl_hold_count, "edge_rejection_count": rejection_count,
            "gross_public_price_pnl_usd": round(gross_total, 6), "estimated_total_cost_usd": round(cost_total, 6),
            "net_after_costs_pnl_usd": round(net_total, 6), "win_rate_percent": round(win_rate, 6),
            "net_r_total": round(net_r, 6), "positive_observation_count": positive,
            "negative_observation_count": negative, "flat_observation_count": flat,
            "paper_order_created": False, "real_order_created": False,
        })

        status = {
            "r59_0_r4_status": "R59_0_R4_COST_AWARE_OBSERVATION_EXIT_GATE_RUNNING",
            "r59_0_r4_decision": "R59_0_R4_RUNNING_COST_AWARE_EXIT_NO_REAL_ORDERS",
            "version": VERSION, "step_name": STEP_NAME, "configured_cycles": cycles, "configured_hours": args.hours,
            "heartbeat_count": cycle, "last_heartbeat_cycle": cycle, "last_heartbeat_state": "ACTIVE", "last_heartbeat_utc": timestamp,
            "dynamic_regime_detector_enabled": True, "regime_stability_guard_enabled": True, "adaptive_edge_router_enabled": True,
            "cost_aware_exit_gate_enabled": True, "cost_report_only": False, "cost_gate_enabled": True,
            "minimum_net_profit_usd": args.minimum_net_profit_usd, "cost_coverage_multiplier": args.cost_coverage_multiplier,
            "min_hold_cycles": args.min_hold_cycles, "max_ttl_cycles": args.max_ttl_cycles, "close_at_max_ttl": args.close_at_max_ttl,
            "detected_regime": detection.detected_regime, "active_regime": transition.active_regime,
            "confidence_points": detection.confidence_points, "max_points": detection.max_points, "confidence_ratio": detection.confidence_ratio,
            "open_observation_count": len(open_obs), "closed_observation_count": len(closed_rows),
            "cost_hold_count": cost_hold_count, "max_ttl_hold_count": max_ttl_hold_count, "edge_rejection_count": rejection_count,
            "close_reason_counts": close_reason_counts, "gross_public_price_pnl_usd": round(gross_total, 6),
            "estimated_total_cost_usd": round(cost_total, 6), "net_after_costs_pnl_usd": round(net_total, 6),
            "win_rate_percent": round(win_rate, 6), "net_r_total": round(net_r, 6),
            "positive_observation_count": positive, "negative_observation_count": negative, "flat_observation_count": flat,
            "market_source": market_source, "network_used": network_used, "live_public_market_data_used": network_used,
            "paper_only": True, "public_data_only": True, "api_key_required": False, "api_key_used": False,
            "account_endpoint_used": False, "private_endpoint_used": False, "signed_request_used": False, "order_endpoint_used": False,
            "paper_order_request_created": False, "real_order_request_created": False, "real_order_submitted": False, "live_trading": False,
            "budget_expansion_allowed_now": False, "approval_ready": False,
            "blocker_summary": [] if cycles >= 60 else ["SHORT_RUN_DIAGNOSTIC_ONLY_NOT_24H_EVIDENCE"],
        }
        write_json(out / "r59_0_r4_runtime_status.json", status)
        write_json(LATEST_DIR / "latest_runtime_status.json", status)
        write_json(LATEST_DIR / "latest_supervised_heartbeat.json", {
            "heartbeat_id": f"R59_0_R4_HEARTBEAT_C{cycle:05d}", "heartbeat_state": "ACTIVE",
            "runner_status": "RUNNING_R59_0_R4_COST_AWARE_EXIT", "timestamp_utc": timestamp,
            "cycle_id": cycle, "detected_regime": detection.detected_regime, "active_regime": transition.active_regime,
            "open_observation_count": len(open_obs), "closed_observation_count": len(closed_rows), "cost_hold_count": cost_hold_count,
            "gross_public_price_pnl_usd": round(gross_total, 6), "net_after_costs_pnl_usd": round(net_total, 6),
            "win_rate_percent": round(win_rate, 6), "paper_only": True, "public_data_only": True,
            "private_endpoint_used": False, "signed_request_used": False, "order_endpoint_used": False,
            "real_order_submitted": False, "live_trading": False,
        })
        copy_latest(out)
        if args.progress:
            print(f"r59.0-r4 cycle={cycle}/{cycles} detected={detection.detected_regime} active={transition.active_regime} open={len(open_obs)} closed={len(closed_rows)} cost_holds={cost_hold_count} gross={round(gross_total,6)} net={round(net_total,6)} win={round(win_rate,2)}%")
        if cycle < cycles and args.sleep_seconds > 0:
            time.sleep(args.sleep_seconds)

    final = json.loads((out / "r59_0_r4_runtime_status.json").read_text(encoding="utf-8"))
    final["r59_0_r4_status"] = "R59_0_R4_COST_AWARE_OBSERVATION_EXIT_GATE_COMPLETED"
    final["r59_0_r4_decision"] = "R59_0_R4_COMPLETED_READY_FOR_REVIEW_NO_REAL_ORDERS"
    final["r59_0_r4_passed"] = True
    final["last_heartbeat_state"] = "COMPLETED"
    write_json(out / "r59_0_r4_runtime_status.json", final)
    write_json(LATEST_DIR / "latest_runtime_status.json", final)
    copy_latest(out)

    for key in ["r59_0_r4_status", "r59_0_r4_decision", "version", "cost_aware_exit_gate_enabled", "cost_report_only", "cost_gate_enabled", "closed_observation_count", "cost_hold_count", "gross_public_price_pnl_usd", "estimated_total_cost_usd", "net_after_costs_pnl_usd", "win_rate_percent", "private_endpoint_used", "signed_request_used", "order_endpoint_used", "real_order_submitted", "live_trading", "r59_0_r4_passed", "blocker_summary"]:
        print(f"{key}={final.get(key)}")
    return final


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser()
    p.add_argument("--output-dir", type=Path, default=DEFAULT_OUT)
    p.add_argument("--overwrite", action="store_true")
    p.add_argument("--progress", action="store_true")
    p.add_argument("--operator-id", default="LOCAL_OPERATOR")
    p.add_argument("--allow-public-network", action="store_true")
    p.add_argument("--hours", type=float, default=0.0833)
    p.add_argument("--cycles", type=int, default=None)
    p.add_argument("--sleep-seconds", type=float, default=60.0)
    p.add_argument("--lookback-cycles", type=int, default=30)
    p.add_argument("--min-hold-cycles", type=int, default=2)
    p.add_argument("--max-ttl-cycles", type=int, default=20)
    p.add_argument("--close-at-max-ttl", action="store_true")
    p.add_argument("--max-open-observations", type=int, default=4)
    p.add_argument("--budget-per-observation", type=float, default=125.0)
    p.add_argument("--confirmation-cycles", type=int, default=3)
    p.add_argument("--minimum-run-length", type=int, default=5)
    p.add_argument("--transition-cooldown", type=int, default=10)
    p.add_argument("--flip-flop-guard", action="store_true", default=True)
    p.add_argument("--flip-flop-window", type=int, default=20)
    p.add_argument("--allow-extreme-bear-short", action="store_true")
    p.add_argument("--fee-bps-round-trip", type=float, default=10.0)
    p.add_argument("--spread-bps-round-trip", type=float, default=2.0)
    p.add_argument("--slippage-bps-round-trip", type=float, default=2.0)
    p.add_argument("--minimum-net-profit-usd", type=float, default=0.05)
    p.add_argument("--cost-coverage-multiplier", type=float, default=1.0)
    p.add_argument("--max-gross-loss-usd", type=float, default=1.50)
    return p


def main() -> int:
    run(build_parser().parse_args())
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
