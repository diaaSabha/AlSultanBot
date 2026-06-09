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

VERSION = "0.45.7.59-r59.0"
STEP_NAME = "Institutional Dynamic Regime System + Adaptive Edge Router"
DEFAULT_OUT = Path("memory") / "auto_edge_discovery_engine_r56" / "r59_0_institutional_dynamic_regime_system"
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
    observation_ttl_cycles: int
    entry_price: float
    applied_budget_usd: float
    active_regime: str
    detected_regime: str
    confidence_points: int
    confidence_ratio: float
    risk_multiplier: float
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


def close_observation(obs: OpenObservation, exit_cycle: int, timestamp: str, exit_price: float) -> dict:
    if obs.direction == "LONG":
        pnl = (exit_price - obs.entry_price) / obs.entry_price * obs.applied_budget_usd * obs.risk_multiplier
    else:
        pnl = (obs.entry_price - exit_price) / obs.entry_price * obs.applied_budget_usd * obs.risk_multiplier
    net_r = pnl / max(obs.applied_budget_usd * 0.01, 1e-9)
    row = asdict(obs)
    row.update({
        "exit_cycle": exit_cycle,
        "exit_timestamp_utc": timestamp,
        "exit_price": round(exit_price, 8),
        "closed_paper_pnl_usd": round(pnl, 6),
        "net_r": round(net_r, 6),
        "pnl_positive": pnl > 0,
    })
    return row


def cost_report(gross_pnl: float, closed_count: int, budget_per_observation: float, fee_bps: float, spread_bps: float, slippage_bps: float) -> dict:
    notional = closed_count * budget_per_observation
    fee = notional * fee_bps / 10000.0
    spread = notional * spread_bps / 10000.0
    slippage = notional * slippage_bps / 10000.0
    total = fee + spread + slippage
    return {
        "cost_report_only": True,
        "gross_public_price_pnl_usd": round(gross_pnl, 6),
        "estimated_fee_usd": round(fee, 6),
        "estimated_spread_cost_usd": round(spread, 6),
        "estimated_slippage_usd": round(slippage, 6),
        "estimated_total_cost_usd": round(total, 6),
        "net_after_estimated_costs_pnl_usd": round(gross_pnl - total, 6),
        "fee_bps_round_trip": fee_bps,
        "spread_bps_round_trip": spread_bps,
        "slippage_bps_round_trip": slippage_bps,
        "closed_observation_count": closed_count,
        "notional_observed_usd": round(notional, 6),
    }


def copy_latest(out: Path) -> None:
    LATEST_DIR.mkdir(parents=True, exist_ok=True)
    for file in out.glob("r59_0_*"):
        if file.is_file():
            (LATEST_DIR / file.name).write_bytes(file.read_bytes())


def run(args: argparse.Namespace) -> dict:
    out = args.output_dir
    if args.overwrite and out.exists():
        for file in out.glob("r59_0_*"):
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
    rejection_count = 0
    transition_count = 0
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
        transition = guard.update(
            cycle_id=cycle,
            detected_regime=detection.detected_regime,
            confidence_points=detection.confidence_points,
            max_points=detection.max_points,
            confidence_ratio=detection.confidence_ratio,
        )
        if transition.transition_accepted:
            transition_count += 1

        transition_row = {
            "cycle_id": cycle,
            "timestamp": timestamp,
            "previous_regime": transition.previous_regime,
            "detected_regime": transition.detected_regime,
            "active_regime": transition.active_regime,
            "confidence_points": transition.confidence_points,
            "max_points": transition.max_points,
            "confidence_ratio": transition.confidence_ratio,
            "transition_accepted": transition.transition_accepted,
            "rejection_reason": transition.rejection_reason,
            "cooldown_remaining": transition.cooldown_remaining,
            "confirmation_cycles_remaining": transition.confirmation_cycles_remaining,
            "active_run_length": transition.active_run_length,
            "m_btc_session": detection.features.m_btc_session,
            "m_btc_short": detection.features.m_btc_short,
            "breadth": detection.features.breadth,
            "volatility": detection.features.volatility,
            "funding_proxy": detection.features.funding_proxy,
            "volatility_bucket": detection.features.volatility_bucket,
            "breadth_erratic": detection.features.breadth_erratic,
        }
        append_csv(out / "r59_0_regime_transition_ledger.csv", transition_row)

        remaining: list[OpenObservation] = []
        for obs in open_obs:
            if cycle - obs.entry_cycle >= obs.observation_ttl_cycles:
                row = close_observation(obs, cycle, timestamp, prices[obs.symbol])
                append_csv(out / "r59_0_closed_observations.csv", row)
                closed_rows.append(row)
            else:
                remaining.append(obs)
        open_obs = remaining

        for edge in EDGE_CATALOG_R59:
            decision = router.route(
                edge=edge,
                detected_regime=detection.detected_regime,
                active_regime=transition.active_regime,
                confidence_points=detection.confidence_points,
                confidence_ratio=detection.confidence_ratio,
            )
            row = asdict(decision)
            row.update({"cycle_id": cycle, "timestamp": timestamp})
            append_csv(out / "r59_0_edge_permission_ledger.csv", row)

            if not decision.allowed:
                rejection_count += 1
                append_csv(out / "r59_0_edge_rejections.csv", {
                    **row,
                    "rejection_reason": decision.reason,
                })
                continue

            if len(open_obs) >= args.max_open_observations:
                append_csv(out / "r59_0_edge_rejections.csv", {
                    **row,
                    "rejection_reason": "MAX_OPEN_OBSERVATIONS_REACHED",
                })
                continue

            budget = args.budget_per_observation * decision.risk_multiplier
            obs_id = f"R59_0_OBS_C{cycle:05d}_{edge['edge_id'].replace(' ', '')}_{edge['symbol']}_{edge['edge_type']}"
            open_obs.append(OpenObservation(
                observation_id=obs_id,
                edge_id=edge["edge_id"],
                edge_name=edge["edge_name"],
                edge_type=edge["edge_type"],
                symbol=edge["symbol"],
                direction=edge["direction"],
                entry_cycle=cycle,
                entry_timestamp_utc=timestamp,
                observation_ttl_cycles=args.observation_ttl_cycles,
                entry_price=round(prices[edge["symbol"]], 8),
                applied_budget_usd=round(budget, 6),
                active_regime=transition.active_regime,
                detected_regime=detection.detected_regime,
                confidence_points=detection.confidence_points,
                confidence_ratio=detection.confidence_ratio,
                risk_multiplier=decision.risk_multiplier,
            ))

        open_fields = list(asdict(OpenObservation("", "", "", "", "", "", "", 0, "", 0, 0, 0, "", "", 0, 0, 0)).keys())
        overwrite_csv(out / "r59_0_open_observations.csv", [asdict(o) for o in open_obs], open_fields)

        gross = sum(float(row["closed_paper_pnl_usd"]) for row in closed_rows)
        positive = sum(1 for row in closed_rows if row["pnl_positive"])
        negative = sum(1 for row in closed_rows if (not row["pnl_positive"]) and float(row["closed_paper_pnl_usd"]) < 0)
        flat = len(closed_rows) - positive - negative
        win_rate = positive / len(closed_rows) * 100 if closed_rows else 0.0
        net_r = sum(float(row["net_r"]) for row in closed_rows)
        costs = cost_report(gross, len(closed_rows), args.budget_per_observation, args.fee_bps_round_trip, args.spread_bps_round_trip, args.slippage_bps_round_trip)

        timeseries = {
            "cycle_id": cycle,
            "timestamp": timestamp,
            "detected_regime": detection.detected_regime,
            "active_regime": transition.active_regime,
            "confidence_points": detection.confidence_points,
            "confidence_ratio": detection.confidence_ratio,
            "open_observation_count": len(open_obs),
            "closed_observation_count": len(closed_rows),
            "edge_rejection_count": rejection_count,
            "regime_transition_count": transition_count,
            "gross_public_price_pnl_usd": round(gross, 6),
            "net_after_estimated_costs_pnl_usd": costs["net_after_estimated_costs_pnl_usd"],
            "win_rate_percent": round(win_rate, 6),
            "net_r_total": round(net_r, 6),
            "positive_observation_count": positive,
            "negative_observation_count": negative,
            "flat_observation_count": flat,
            "paper_order_created": False,
            "real_order_created": False,
        }
        append_csv(out / "r59_0_portfolio_pnl_timeseries.csv", timeseries)

        status = {
            "r59_0_status": "R59_0_INSTITUTIONAL_DYNAMIC_REGIME_SYSTEM_RUNNING",
            "r59_0_decision": "R59_0_RUNNING_DYNAMIC_REGIME_ADAPTIVE_EDGE_ROUTER_NO_REAL_ORDERS",
            "version": VERSION,
            "step_name": STEP_NAME,
            "configured_cycles": cycles,
            "configured_hours": args.hours,
            "heartbeat_count": cycle,
            "last_heartbeat_cycle": cycle,
            "last_heartbeat_state": "ACTIVE",
            "last_heartbeat_utc": timestamp,
            "dynamic_regime_detector_enabled": True,
            "regime_confidence_engine_enabled": True,
            "regime_stability_guard_enabled": True,
            "adaptive_edge_router_enabled": True,
            "cost_report_only": True,
            "detected_regime": detection.detected_regime,
            "active_regime": transition.active_regime,
            "confidence_points": detection.confidence_points,
            "max_points": detection.max_points,
            "confidence_ratio": detection.confidence_ratio,
            "minimum_run_length": args.minimum_run_length,
            "confirmation_cycles": args.confirmation_cycles,
            "transition_cooldown": args.transition_cooldown,
            "flip_flop_guard": args.flip_flop_guard,
            "cooldown_remaining": transition.cooldown_remaining,
            "confirmation_cycles_remaining": transition.confirmation_cycles_remaining,
            "open_observation_count": len(open_obs),
            "closed_observation_count": len(closed_rows),
            "edge_rejection_count": rejection_count,
            "regime_transition_count": transition_count,
            "gross_public_price_pnl_usd": round(gross, 6),
            "total_public_price_pnl_usd": round(gross, 6),
            "net_after_estimated_costs_pnl_usd": costs["net_after_estimated_costs_pnl_usd"],
            "win_rate_percent": round(win_rate, 6),
            "net_r_total": round(net_r, 6),
            "positive_observation_count": positive,
            "negative_observation_count": negative,
            "flat_observation_count": flat,
            "market_source": market_source,
            "network_used": network_used,
            "live_public_market_data_used": network_used,
            "paper_only": True,
            "public_data_only": True,
            "api_key_required": False,
            "api_key_used": False,
            "account_endpoint_used": False,
            "private_endpoint_used": False,
            "signed_request_used": False,
            "order_endpoint_used": False,
            "paper_order_request_created": False,
            "real_order_request_created": False,
            "real_order_submitted": False,
            "live_trading": False,
            "budget_expansion_allowed_now": False,
            "approval_ready": False,
            "blocker_summary": [] if cycles >= 60 else ["SHORT_RUN_DIAGNOSTIC_ONLY_NOT_24H_EVIDENCE"],
            **costs,
        }
        write_json(out / "r59_0_runtime_status.json", status)
        write_json(out / "r59_0_cost_report_only.json", costs)
        write_json(LATEST_DIR / "latest_runtime_status.json", status)
        write_json(LATEST_DIR / "latest_supervised_heartbeat.json", {
            "heartbeat_id": f"R59_0_HEARTBEAT_C{cycle:05d}",
            "heartbeat_state": "ACTIVE",
            "runner_status": "RUNNING_R59_0_DYNAMIC_REGIME_ADAPTIVE_EDGE_ROUTER",
            "timestamp_utc": timestamp,
            "cycle_id": cycle,
            "detected_regime": detection.detected_regime,
            "active_regime": transition.active_regime,
            "confidence_points": detection.confidence_points,
            "confidence_ratio": detection.confidence_ratio,
            "open_observation_count": len(open_obs),
            "closed_observation_count": len(closed_rows),
            "gross_public_price_pnl_usd": round(gross, 6),
            "net_after_estimated_costs_pnl_usd": costs["net_after_estimated_costs_pnl_usd"],
            "paper_only": True,
            "public_data_only": True,
            "private_endpoint_used": False,
            "signed_request_used": False,
            "order_endpoint_used": False,
            "real_order_submitted": False,
            "live_trading": False,
        })
        copy_latest(out)

        if args.progress:
            print(
                f"r59.0 cycle={cycle}/{cycles} detected={detection.detected_regime} "
                f"active={transition.active_regime} confidence={detection.confidence_points}/8 "
                f"open={len(open_obs)} closed={len(closed_rows)} gross={round(gross,6)} "
                f"net_cost_report={costs['net_after_estimated_costs_pnl_usd']}"
            )

        if cycle < cycles and args.sleep_seconds > 0:
            time.sleep(args.sleep_seconds)

    final = json.loads((out / "r59_0_runtime_status.json").read_text(encoding="utf-8"))
    final["r59_0_status"] = "R59_0_INSTITUTIONAL_DYNAMIC_REGIME_SYSTEM_COMPLETED"
    final["r59_0_decision"] = "R59_0_COMPLETED_READY_FOR_REVIEW_NO_REAL_ORDERS"
    final["r59_0_passed"] = True
    final["last_heartbeat_state"] = "COMPLETED"
    final["approval_ready"] = False
    write_json(out / "r59_0_runtime_status.json", final)
    write_json(LATEST_DIR / "latest_runtime_status.json", final)
    copy_latest(out)

    for key in [
        "r59_0_status", "r59_0_decision", "version", "dynamic_regime_detector_enabled",
        "regime_confidence_engine_enabled", "regime_stability_guard_enabled",
        "adaptive_edge_router_enabled", "cost_report_only", "detected_regime", "active_regime",
        "confidence_points", "confidence_ratio", "closed_observation_count",
        "edge_rejection_count", "gross_public_price_pnl_usd", "net_after_estimated_costs_pnl_usd",
        "paper_only", "public_data_only", "private_endpoint_used", "signed_request_used",
        "order_endpoint_used", "real_order_submitted", "live_trading", "r59_0_passed",
        "approval_ready", "blocker_summary",
    ]:
        print(f"{key}={final.get(key)}")

    return final


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    parser.add_argument("--operator-id", default="LOCAL_OPERATOR")
    parser.add_argument("--allow-public-network", action="store_true")
    parser.add_argument("--hours", type=float, default=0.0833)
    parser.add_argument("--cycles", type=int, default=None)
    parser.add_argument("--sleep-seconds", type=float, default=60.0)
    parser.add_argument("--lookback-cycles", type=int, default=30)
    parser.add_argument("--observation-ttl-cycles", type=int, default=1)
    parser.add_argument("--max-open-observations", type=int, default=4)
    parser.add_argument("--budget-per-observation", type=float, default=125.0)
    parser.add_argument("--confirmation-cycles", type=int, default=3)
    parser.add_argument("--minimum-run-length", type=int, default=5)
    parser.add_argument("--transition-cooldown", type=int, default=10)
    parser.add_argument("--flip-flop-guard", action="store_true", default=True)
    parser.add_argument("--flip-flop-window", type=int, default=20)
    parser.add_argument("--allow-extreme-bear-short", action="store_true")
    parser.add_argument("--fee-bps-round-trip", type=float, default=20.0)
    parser.add_argument("--spread-bps-round-trip", type=float, default=4.0)
    parser.add_argument("--slippage-bps-round-trip", type=float, default=4.0)
    return parser


def main() -> int:
    run(build_parser().parse_args())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
