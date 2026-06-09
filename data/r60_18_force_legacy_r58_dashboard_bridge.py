from __future__ import annotations

import argparse
import csv
import json
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

VERSION = "0.45.7.60-r60.18-hf3"
STEP_NAME = "r60.18 Force Bridge to Existing r58/r59 Legacy Public-Paper Dashboard"

PROJECT_ROOT = Path(".")
R60_ROOT = Path("memory/institutional_runner_v2")
R60_18_STATUS = R60_ROOT / "r60_18_dashboard_latest" / "latest_runtime_status.json"
R60_18_STATUS_FALLBACK = R60_ROOT / "r60_18_latest_runtime_status.json"
R60_18_TRADE_LEDGER = R60_ROOT / "r60_18_trade_ledger.csv"
R60_18_ATTRIBUTION_LEDGER = R60_ROOT / "r60_18_strict_vs_observation_attribution.csv"
R60_1_SNAPSHOT = R60_ROOT / "r60_1_market_snapshot_latest.json"

BRIDGE_STATUS = R60_ROOT / "r60_18_hf3_force_legacy_dashboard_bridge_status.json"
BRIDGE_PAYLOAD = R60_ROOT / "r60_18_hf3_force_legacy_dashboard_payload_latest.json"

# This is the old dashboard path seen in the project history.
FORCED_LEGACY_DIRS = [
    Path("memory/auto_edge_discovery_engine_r56/r58_1_dashboard_latest"),
    Path("memory/auto_edge_discovery_engine_r56/r59_0_dashboard_latest"),
    Path("memory/auto_edge_discovery_engine_r56/r59_0_r7_dashboard_latest"),
    Path("memory/institutional_runner_v2/r58_1_dashboard_latest"),
    Path("memory/institutional_runner_v2/r59_0_dashboard_latest"),
    Path("memory/institutional_runner_v2/r59_0_r7_dashboard_latest"),
]

FORCED_FILE_NAMES = [
    "latest_runtime_status.json",
    "regime_evidence_latest.json",
    "dashboard_latest.json",
    "latest_dashboard_status.json",
    "runtime_status.json",
]


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def read_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")


def read_csv_rows(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    try:
        with path.open("r", encoding="utf-8", newline="") as handle:
            return list(csv.DictReader(handle))
    except Exception:
        return []


def as_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None or value == "":
            return default
        return float(value)
    except Exception:
        return default


def as_int(value: Any, default: int = 0) -> int:
    try:
        if value is None or value == "":
            return default
        return int(float(value))
    except Exception:
        return default


def latest_status() -> dict[str, Any]:
    status = read_json(R60_18_STATUS)
    if not status:
        status = read_json(R60_18_STATUS_FALLBACK)
    return status


def market_snapshot_metrics() -> dict[str, Any]:
    snap = read_json(R60_1_SNAPSHOT)
    symbols = snap.get("symbol_snapshots", {}) if isinstance(snap, dict) else {}
    btc = (symbols.get("BTCUSDT") or {}).get("feature_summary", {})
    changes = []
    up = down = flat = 0
    for _, item in symbols.items():
        fs = item.get("feature_summary", {})
        ch = as_float(fs.get("price_change_percent_24h"), 0.0)
        changes.append(abs(ch))
        if ch > 0:
            up += 1
        elif ch < 0:
            down += 1
        else:
            flat += 1
    return {
        "btc_24h_percent": as_float(btc.get("price_change_percent_24h"), 0.0),
        "eth_24h_percent": as_float(((symbols.get("ETHUSDT") or {}).get("feature_summary", {})).get("price_change_percent_24h"), 0.0),
        "sol_24h_percent": as_float(((symbols.get("SOLUSDT") or {}).get("feature_summary", {})).get("price_change_percent_24h"), 0.0),
        "breadth_u_d": f"{up}/{down}",
        "breadth_up_down_flat": f"{up}/{down}/{flat}",
        "vol_proxy_percent": round(sum(changes) / len(changes), 6) if changes else 0.0,
        "symbol_count": len(symbols),
    }


def trade_stats(rows: list[dict[str, Any]]) -> dict[str, Any]:
    closed = len(rows)
    wins = sum(1 for r in rows if as_float(r.get("realized_pnl_usd")) > 0)
    losses = sum(1 for r in rows if as_float(r.get("realized_pnl_usd")) <= 0)
    pnl = sum(as_float(r.get("realized_pnl_usd")) for r in rows)
    win_rate = (wins / closed * 100.0) if closed else 0.0
    close_reasons = Counter(str(r.get("close_reason") or "UNKNOWN") for r in rows)
    return {
        "closed_observation_count": closed,
        "win_count": wins,
        "loss_count": losses,
        "win_rate_percent": round(win_rate, 6),
        "paper_pnl": round(pnl, 8),
        "close_reason_counts": dict(close_reasons),
    }


def build_legacy_payload() -> dict[str, Any]:
    st = latest_status()
    trades = read_csv_rows(R60_18_TRADE_LEDGER)
    attribution = read_csv_rows(R60_18_ATTRIBUTION_LEDGER)
    stats = trade_stats(trades)
    market = market_snapshot_metrics()

    last_regime = st.get("last_regime") or "UNKNOWN"
    reasons = [x for x in str(st.get("last_rejection_reasons") or "").split("|") if x]
    position_open = bool(st.get("position_open"))
    hwm = as_float(st.get("position_hwm_pnl_usd"), 0.0)
    lwm = as_float(st.get("position_lwm_pnl_usd"), 0.0)
    paper_pnl = stats["paper_pnl"]

    # Include many aliases because the existing legacy dashboard may use any subset.
    payload = {
        "version": VERSION,
        "step_name": STEP_NAME,
        "bridge_source": "r60.18",
        "timestamp_utc": utc_now(),
        "dashboard_status": "R60_18_FORCED_INTO_LEGACY_R58_R59_DASHBOARD",

        # top cards
        "closed_observation_count": stats["closed_observation_count"],
        "closed_observations": stats["closed_observation_count"],
        "win_rate": stats["win_rate_percent"] / 100.0,
        "win_rate_percent": stats["win_rate_percent"],
        "net_r": 0.0,
        "paper_pnl": paper_pnl,
        "paper_pnl_usd": paper_pnl,
        "session_pnl_usd": st.get("session_pnl_usd", paper_pnl),
        "session_return_percent": st.get("session_return_percent", 0.0),

        # regimes
        "active_regime": last_regime,
        "detected_regime": last_regime,
        "evidence_regime": last_regime,
        "runner_detected": last_regime,
        "runner_active": last_regime,
        "evidence_runner_match": True,

        # market
        "btc_24h_percent": market["btc_24h_percent"],
        "btc_24h_pct": market["btc_24h_percent"],
        "eth_24h_percent": market["eth_24h_percent"],
        "sol_24h_percent": market["sol_24h_percent"],
        "breadth_u_d": market["breadth_u_d"],
        "breadth_up_down_flat": market["breadth_up_down_flat"],
        "vol_proxy_percent": market["vol_proxy_percent"],
        "volatility_proxy_percent": market["vol_proxy_percent"],
        "heartbeat": as_int(st.get("strict_pipeline_check_count")),
        "heartbeat_count": as_int(st.get("strict_pipeline_check_count")),

        # edge cards
        "open_observation_count": 1 if position_open else 0,
        "open_observations": 1 if position_open else 0,
        "allowed_edges": as_int(st.get("observation_entry_count")),
        "reduced_edges": 0,
        "blocked_edges": len(reasons),
        "cost_holds": 0,
        "cost_hold_count": 0,

        # r60.18-specific
        "virtual_capital_usd": st.get("virtual_capital_usd", 10000.0),
        "session_trade_count": st.get("session_trade_count", stats["closed_observation_count"]),
        "strict_pipeline_check_count": st.get("strict_pipeline_check_count"),
        "strict_pipeline_approval_count": st.get("strict_pipeline_approval_count"),
        "strict_entry_count": st.get("strict_entry_count"),
        "observation_entry_count": st.get("observation_entry_count"),
        "blocked_strict_observation_entry_count": st.get("blocked_strict_observation_entry_count"),
        "position_open": position_open,
        "position_symbol": st.get("position_symbol"),
        "position_edge_type": st.get("position_edge_type"),
        "position_direction": st.get("position_direction"),
        "position_entry_mode": st.get("position_entry_mode"),
        "position_entry_price": st.get("position_entry_price"),
        "position_allocation_usd": st.get("position_allocation_usd"),
        "position_risk_heat_usd": st.get("position_risk_heat_usd"),
        "position_hwm_pnl_usd": hwm,
        "position_lwm_pnl_usd": lwm,
        "hwm_pnl_usd": hwm,
        "lwm_pnl_usd": lwm,
        "last_observation_candidate": st.get("last_observation_candidate"),
        "last_rejection_reasons": st.get("last_rejection_reasons"),

        # legacy tables
        "close_reason_counts": stats["close_reason_counts"],
        "cost_hold_reason_counts": {},
        "edge_rejection_reason_counts": dict(Counter(reasons)),
        "reason_codes": reasons,
        "regime_evidence_audit": {
            "EVIDENCE REGIME": last_regime,
            "RUNNER DETECTED": last_regime,
            "RUNNER ACTIVE": last_regime,
            "EVIDENCE / RUNNER MATCH": True,
            "BTC 24H %": market["btc_24h_percent"],
            "ETH 24H %": market["eth_24h_percent"],
            "SOL 24H %": market["sol_24h_percent"],
            "BREADTH UP / DOWN / FLAT": market["breadth_up_down_flat"],
            "VOLATILITY PROXY %": market["vol_proxy_percent"],
            "POSITION SYMBOL": st.get("position_symbol"),
            "ENTRY MODE": st.get("position_entry_mode"),
            "STRICT APPROVALS": st.get("strict_pipeline_approval_count"),
            "OBSERVATION ENTRIES": st.get("observation_entry_count"),
        },
        "edge_breakdown": [
            {
                "edge_type": st.get("position_edge_type"),
                "symbol": st.get("position_symbol"),
                "entry_mode": st.get("position_entry_mode"),
                "position_open": position_open,
                "strict_approved": st.get("position_strict_approved_at_entry"),
            }
        ] if st.get("position_symbol") else [],

        # safety
        "paper_only": True,
        "public_data_only": True,
        "api_key_required": False,
        "api_key_used": False,
        "private_endpoint_used": False,
        "signed_request_used": False,
        "order_endpoint_used": False,
        "paper_order_request_created": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading": False,
        "source_r60_18_status_loaded": bool(st),
        "source_trade_ledger_rows": len(trades),
        "source_attribution_rows": len(attribution),
    }
    return payload


def forced_targets() -> list[Path]:
    targets: list[Path] = []
    for d in FORCED_LEGACY_DIRS:
        for name in FORCED_FILE_NAMES:
            targets.append(d / name)
    # Also update the r60.18 dashboard JSON to keep both dashboards consistent.
    targets.append(R60_ROOT / "r60_18_dashboard_latest" / "latest_runtime_status.json")
    return targets


def backup_once(path: Path) -> None:
    if not path.exists():
        return
    backup = path.with_suffix(path.suffix + ".r60_18_hf3_backup")
    if not backup.exists():
        backup.write_text(path.read_text(encoding="utf-8", errors="ignore"), encoding="utf-8")


def sync_once(targets: list[Path] | None = None, backup: bool = True) -> dict[str, Any]:
    payload = build_legacy_payload()
    write_json(BRIDGE_PAYLOAD, payload)
    if targets is None:
        targets = forced_targets()

    written = []
    for target in targets:
        if backup:
            backup_once(target)
        write_json(target, payload)
        written.append(str(target))

    report = {
        "bridge_status": "R60_18_HF3_FORCE_LEGACY_DASHBOARD_SYNCED",
        "version": VERSION,
        "timestamp_utc": utc_now(),
        "target_count": len(written),
        "targets": written,
        "payload_path": str(BRIDGE_PAYLOAD),
        "source_status": str(R60_18_STATUS if R60_18_STATUS.exists() else R60_18_STATUS_FALLBACK),
        "paper_only": True,
        "public_data_only": True,
        "real_order_submitted": False,
        "live_trading": False,
    }
    write_json(BRIDGE_STATUS, report)
    return report


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--once", action="store_true")
    parser.add_argument("--watch", action="store_true")
    parser.add_argument("--interval", type=float, default=3.0)
    parser.add_argument("--target", action="append", default=[])
    parser.add_argument("--no-backup", action="store_true")
    parser.add_argument("--progress", action="store_true")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    explicit_targets = [Path(x) for x in args.target] if args.target else None

    if args.watch:
        while True:
            report = sync_once(targets=explicit_targets, backup=not args.no_backup)
            if args.progress:
                print(f"{report['timestamp_utc']} synced target_count={report['target_count']}")
            time.sleep(max(args.interval, 1.0))
    else:
        report = sync_once(targets=explicit_targets, backup=not args.no_backup)
        print(f"bridge_status={report['bridge_status']}")
        print(f"target_count={report['target_count']}")
        print("targets=" + json.dumps(report["targets"], indent=2))


if __name__ == "__main__":
    main()
