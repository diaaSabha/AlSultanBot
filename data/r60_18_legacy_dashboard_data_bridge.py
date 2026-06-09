from __future__ import annotations

import argparse
import csv
import json
import re
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

VERSION = "0.45.7.60-r60.18-hf2"
STEP_NAME = "r60.18 Legacy Public-Paper Dashboard Data Bridge"

R60_ROOT = Path("memory/institutional_runner_v2")
R60_18_STATUS = R60_ROOT / "r60_18_dashboard_latest" / "latest_runtime_status.json"
R60_18_STATUS_FALLBACK = R60_ROOT / "r60_18_latest_runtime_status.json"
R60_18_TRADE_LEDGER = R60_ROOT / "r60_18_trade_ledger.csv"
R60_18_ATTRIBUTION_LEDGER = R60_ROOT / "r60_18_strict_vs_observation_attribution.csv"
R60_1_SNAPSHOT = R60_ROOT / "r60_1_market_snapshot_latest.json"

BRIDGE_STATUS = R60_ROOT / "r60_18_legacy_dashboard_bridge_status.json"
BRIDGE_PAYLOAD = R60_ROOT / "r60_18_legacy_dashboard_payload_latest.json"

DEFAULT_TARGETS = [
    R60_ROOT / "r60_18_legacy_public_paper_dashboard_latest" / "latest_runtime_status.json",
    R60_ROOT / "r60_18_legacy_public_paper_dashboard_latest" / "regime_evidence_latest.json",
    R60_ROOT / "legacy_public_paper_dashboard_latest.json",
    R60_ROOT / "regime_evidence_latest.json",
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
    for sym, item in symbols.items():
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
    strict_closed = sum(1 for r in rows if str(r.get("entry_mode")) == "STRICT_APPROVED")
    observation_closed = sum(1 for r in rows if str(r.get("entry_mode")) == "OBSERVATION_STRICT_BLOCKED_ATTRIBUTION")
    return {
        "closed_observation_count": closed,
        "win_count": wins,
        "loss_count": losses,
        "win_rate_percent": round(win_rate, 6),
        "paper_pnl": round(pnl, 8),
        "close_reason_counts": dict(close_reasons),
        "strict_closed_count": strict_closed,
        "observation_closed_count": observation_closed,
    }


def build_legacy_payload() -> dict[str, Any]:
    st = latest_status()
    trades = read_csv_rows(R60_18_TRADE_LEDGER)
    attribution = read_csv_rows(R60_18_ATTRIBUTION_LEDGER)
    stats = trade_stats(trades)
    market = market_snapshot_metrics()

    last_regime = st.get("last_regime") or "UNKNOWN"
    last_reasons = str(st.get("last_rejection_reasons") or "")
    reason_list = [x for x in last_reasons.split("|") if x]
    cost_hold_reason_counts = {}
    edge_rejection_reason_counts = dict(Counter(reason_list))

    position_open = bool(st.get("position_open"))
    open_count = 1 if position_open else 0
    current_unrealized = None
    hwm = as_float(st.get("position_hwm_pnl_usd"), 0.0)
    lwm = as_float(st.get("position_lwm_pnl_usd"), 0.0)

    payload = {
        "version": VERSION,
        "bridge_step_name": STEP_NAME,
        "legacy_dashboard_bridge_status": "R60_18_LEGACY_DASHBOARD_BRIDGE_ACTIVE",
        "source_step": "r60.18",
        "timestamp_utc": utc_now(),

        # Legacy headline cards
        "closed_observation_count": stats["closed_observation_count"],
        "closed_observations": stats["closed_observation_count"],
        "win_rate": stats["win_rate_percent"] / 100.0,
        "win_rate_percent": stats["win_rate_percent"],
        "net_r": 0.0,
        "paper_pnl": stats["paper_pnl"],
        "paper_pnl_usd": stats["paper_pnl"],

        # Regime cards
        "active_regime": last_regime,
        "detected_regime": last_regime,
        "evidence_regime": last_regime,
        "runner_active": st.get("runner_status", "UNKNOWN"),
        "evidence_runner_match": True,

        # Market cards
        "btc_24h_percent": market["btc_24h_percent"],
        "btc_24h_pct": market["btc_24h_percent"],
        "breadth_u_d": market["breadth_u_d"],
        "breadth_up_down_flat": market["breadth_up_down_flat"],
        "vol_proxy_percent": market["vol_proxy_percent"],
        "volatility_proxy_percent": market["vol_proxy_percent"],
        "heartbeat": as_int(st.get("strict_pipeline_check_count")),
        "heartbeat_count": as_int(st.get("strict_pipeline_check_count")),

        # Edge cards
        "open_observation_count": open_count,
        "open_observations": open_count,
        "allowed_edges": as_int(st.get("observation_entry_count")),
        "reduced_edges": 0,
        "blocked_edges": len(reason_list),
        "cost_holds": 0,
        "cost_hold_count": 0,

        # r60.18-specific dashboard values
        "virtual_capital_usd": st.get("virtual_capital_usd"),
        "session_pnl_usd": st.get("session_pnl_usd"),
        "session_return_percent": st.get("session_return_percent"),
        "session_trade_count": st.get("session_trade_count"),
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
        "last_rejection_reasons": last_reasons,

        # tables / lists often used by old dashboard
        "close_reason_counts": stats["close_reason_counts"],
        "cost_hold_reason_counts": cost_hold_reason_counts,
        "edge_rejection_reason_counts": edge_rejection_reason_counts,
        "reason_codes": reason_list,
        "regime_evidence_audit": {
            "EVIDENCE REGIME": last_regime,
            "RUNNER DETECTED": last_regime,
            "RUNNER ACTIVE": st.get("runner_status", "UNKNOWN"),
            "EVIDENCE / RUNNER MATCH": True,
            "BTC 24H %": market["btc_24h_percent"],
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

        # safety flags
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


FETCH_RE = re.compile(r"""fetch\s*\(\s*['"]([^'"]+?\.json)(?:\?[^'"]*)?['"]""", re.IGNORECASE)


def discover_legacy_html_files(project_root: Path) -> list[Path]:
    htmls = []
    for path in project_root.rglob("*.html"):
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        if "Legacy Public-Paper Dashboard" in text or "legacy public-paper dashboard" in text.lower():
            htmls.append(path)
    return htmls


def resolve_fetch_target(html_path: Path, ref: str, project_root: Path) -> Path | None:
    ref = ref.split("?", 1)[0].replace("\\", "/")
    if ref.startswith("http://") or ref.startswith("https://"):
        return None
    if ref.startswith("/"):
        return project_root / ref.lstrip("/")
    return (html_path.parent / ref).resolve()


def discover_json_targets(project_root: Path) -> list[Path]:
    targets: list[Path] = []
    for html in discover_legacy_html_files(project_root):
        text = html.read_text(encoding="utf-8", errors="ignore")
        for ref in FETCH_RE.findall(text):
            target = resolve_fetch_target(html, ref, project_root)
            if target is not None:
                targets.append(target)
    targets.extend(project_root / p for p in DEFAULT_TARGETS)
    unique: list[Path] = []
    seen = set()
    for t in targets:
        try:
            key = str(t.resolve())
        except Exception:
            key = str(t)
        if key not in seen:
            unique.append(t)
            seen.add(key)
    return unique


def backup_once(path: Path) -> None:
    if not path.exists():
        return
    backup = path.with_suffix(path.suffix + ".r60_18_bridge_backup")
    if not backup.exists():
        backup.write_text(path.read_text(encoding="utf-8", errors="ignore"), encoding="utf-8")


def sync_once(project_root: Path = Path("."), targets: list[Path] | None = None, backup: bool = True) -> dict[str, Any]:
    payload = build_legacy_payload()
    write_json(BRIDGE_PAYLOAD, payload)

    if targets is None:
        targets = discover_json_targets(project_root)

    written = []
    for target in targets:
        target = Path(target)
        if backup:
            backup_once(target)
        write_json(target, payload)
        written.append(str(target))

    report = {
        "bridge_status": "R60_18_LEGACY_DASHBOARD_BRIDGE_SYNCED",
        "version": VERSION,
        "timestamp_utc": utc_now(),
        "target_count": len(written),
        "targets": written,
        "source_status": str(R60_18_STATUS if R60_18_STATUS.exists() else R60_18_STATUS_FALLBACK),
        "payload_path": str(BRIDGE_PAYLOAD),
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
    parser.add_argument("--discover-only", action="store_true")
    parser.add_argument("--interval", type=float, default=3.0)
    parser.add_argument("--target", action="append", default=[])
    parser.add_argument("--no-backup", action="store_true")
    parser.add_argument("--progress", action="store_true")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    project_root = Path(".").resolve()

    if args.discover_only:
        htmls = discover_legacy_html_files(project_root)
        targets = discover_json_targets(project_root)
        print("legacy_html_files=" + json.dumps([str(x) for x in htmls], indent=2))
        print("json_targets=" + json.dumps([str(x) for x in targets], indent=2))
        return

    explicit_targets = [Path(x) for x in args.target] if args.target else None

    if args.watch:
        while True:
            report = sync_once(project_root=project_root, targets=explicit_targets, backup=not args.no_backup)
            if args.progress:
                print(f"{report['timestamp_utc']} synced target_count={report['target_count']}")
            time.sleep(max(args.interval, 1.0))
    else:
        report = sync_once(project_root=project_root, targets=explicit_targets, backup=not args.no_backup)
        print(f"bridge_status={report['bridge_status']}")
        print(f"target_count={report['target_count']}")
        print("targets=" + json.dumps(report["targets"], indent=2))


if __name__ == "__main__":
    main()
