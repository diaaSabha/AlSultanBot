"""
AlSultanBot r58.1-r3c — Legacy-Style Dashboard Snapshot / Watch Hotfix
Paper Only / Local Files Only / No Runner Logic Change / No Orders

Purpose:
- Replace the simple fallback HTML snapshot with a legacy-style dashboard visually aligned with the earlier successful dashboard.
- Read only local r58.1-r3 latest/output CSV/JSON files.
- Do not modify the runner, entries, exits, sizing, budget, networking, or trading logic.
- Can run once, or watch and re-render the HTML while the 24h runner is active.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import time
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Iterable, List, Mapping, MutableMapping, Optional, Sequence, Tuple

VERSION = "0.45.7.58-r58.1-r3c"
STEP_NAME = "Legacy-Style Dashboard Snapshot / Watch Hotfix"
DEFAULT_LATEST_DIR = Path("memory/auto_edge_discovery_engine_r56/r58_1_dashboard_latest")
DEFAULT_R3_OUTPUT_DIR = Path("memory/auto_edge_discovery_engine_r56/r58_1_r3_clean_24h_public_paper_runner_supervised_heartbeat")
DEFAULT_LEGACY_DIR = Path("memory/auto_edge_discovery_engine_r56/r58_1_realtime_24h_public_paper_runner_ttl5")

LATEST_STATUS = "dashboard_compatibility_status.json"
LATEST_RUNTIME = "latest_runtime_status.json"
LATEST_HEARTBEAT = "latest_supervised_heartbeat.json"
LATEST_PNL = "latest_portfolio_pnl_timeseries.csv"
LATEST_OPEN = "latest_open_paper_positions.csv"
LATEST_CLOSED = "latest_closed_paper_positions.csv"
LATEST_FETCH = "latest_public_fetch_manifest.csv"

OUTPUT_HTML = "dashboard_snapshot.html"
OUTPUT_LEGACY_HTML = "legacy_style_dashboard_snapshot.html"
OUTPUT_STATUS = "legacy_style_dashboard_status.json"

FORBIDDEN_RUNTIME_FLAGS = (
    "private_endpoint_used",
    "signed_request_used",
    "order_endpoint_used",
    "real_order_submitted",
    "live_trading",
)


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def read_json(path: Path) -> Dict[str, object]:
    if not path.exists():
        return {}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}
    return payload if isinstance(payload, dict) else {}


def read_csv(path: Path) -> List[Dict[str, str]]:
    if not path.exists():
        return []
    try:
        with path.open("r", newline="", encoding="utf-8") as fh:
            return list(csv.DictReader(fh))
    except Exception:
        return []


def write_json(path: Path, payload: Mapping[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")


def as_float(value: object, default: float = 0.0) -> float:
    try:
        if value is None or value == "":
            return default
        if isinstance(value, str):
            value = value.strip().replace(",", "")
        out = float(value)  # type: ignore[arg-type]
        if math.isnan(out) or math.isinf(out):
            return default
        return out
    except Exception:
        return default


def as_int(value: object, default: int = 0) -> int:
    try:
        return int(float(str(value).strip()))
    except Exception:
        return default


def bool_text(value: object) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


def esc(value: object) -> str:
    text = "" if value is None else str(value)
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def pct(numerator: float, denominator: float) -> float:
    return 0.0 if denominator == 0 else (numerator / denominator) * 100.0


def fmt_num(value: object, digits: int = 4) -> str:
    val = as_float(value, 0.0)
    if abs(val) >= 1000:
        return f"{val:,.2f}"
    return f"{val:.{digits}f}".rstrip("0").rstrip(".") if digits > 0 else f"{val:.0f}"


def fmt_pct(value: object) -> str:
    return f"{as_float(value, 0.0):.2f}%"


def get_any(row: Mapping[str, object], names: Sequence[str], default: object = "") -> object:
    for name in names:
        if name in row and row[name] not in (None, ""):
            return row[name]
    return default


def normalize_position_pnl(row: Mapping[str, object]) -> float:
    return as_float(get_any(row, ["closed_paper_pnl_usd", "paper_pnl_usd", "unrealized_paper_pnl_usd", "pnl_usd"], 0.0))


def load_latest_bundle(latest_dir: Path, r3_output_dir: Path) -> Dict[str, object]:
    """Load r58.1-r3 dashboard files, preferring latest mirror and falling back to the r3 output dir."""
    latest_status = read_json(latest_dir / LATEST_STATUS)
    latest_runtime = read_json(latest_dir / LATEST_RUNTIME)
    latest_heartbeat = read_json(latest_dir / LATEST_HEARTBEAT)
    latest_pnl = read_csv(latest_dir / LATEST_PNL)
    latest_open = read_csv(latest_dir / LATEST_OPEN)
    latest_closed = read_csv(latest_dir / LATEST_CLOSED)
    latest_fetch = read_csv(latest_dir / LATEST_FETCH)

    if not (latest_status or latest_runtime or latest_pnl or latest_open or latest_closed):
        latest_status = read_json(r3_output_dir / "dashboard_compatibility_status.json")
        latest_runtime = read_json(r3_output_dir / "r58_1_r3_runtime_status.json")
        latest_heartbeat = read_json(r3_output_dir / "r58_1_r3_supervised_heartbeat.json")
        latest_pnl = read_csv(r3_output_dir / "r58_1_r3_portfolio_pnl_timeseries.csv")
        latest_open = read_csv(r3_output_dir / "r58_1_r3_open_paper_positions.csv")
        latest_closed = read_csv(r3_output_dir / "r58_1_r3_closed_paper_positions.csv")
        latest_fetch = read_csv(r3_output_dir / "r58_1_r3_public_fetch_manifest.csv")

    return {
        "status": latest_status,
        "runtime": latest_runtime,
        "heartbeat": latest_heartbeat,
        "pnl_rows": latest_pnl,
        "open_rows": latest_open,
        "closed_rows": latest_closed,
        "fetch_rows": latest_fetch,
    }


def compute_metrics(bundle: Mapping[str, object]) -> Dict[str, object]:
    status: Mapping[str, object] = bundle.get("status", {}) if isinstance(bundle.get("status"), dict) else {}
    runtime: Mapping[str, object] = bundle.get("runtime", {}) if isinstance(bundle.get("runtime"), dict) else {}
    heartbeat: Mapping[str, object] = bundle.get("heartbeat", {}) if isinstance(bundle.get("heartbeat"), dict) else {}
    pnl_rows: List[Dict[str, str]] = bundle.get("pnl_rows", []) if isinstance(bundle.get("pnl_rows"), list) else []
    open_rows: List[Dict[str, str]] = bundle.get("open_rows", []) if isinstance(bundle.get("open_rows"), list) else []
    closed_rows: List[Dict[str, str]] = bundle.get("closed_rows", []) if isinstance(bundle.get("closed_rows"), list) else []
    fetch_rows: List[Dict[str, str]] = bundle.get("fetch_rows", []) if isinstance(bundle.get("fetch_rows"), list) else []

    final_pnl = pnl_rows[-1] if pnl_rows else {}
    total_pnl = as_float(get_any(final_pnl, ["total_public_price_pnl_usd", "total_pnl_usd"], status.get("dashboard_total_public_price_pnl_usd", 0.0)))
    closed_pnl = as_float(get_any(final_pnl, ["closed_paper_pnl_usd"], sum(normalize_position_pnl(r) for r in closed_rows)))
    open_pnl = as_float(get_any(final_pnl, ["open_paper_pnl_usd"], 0.0))
    return_pct = as_float(get_any(final_pnl, ["return_on_allocated_percent"], status.get("dashboard_return_on_allocated_percent", 0.0)))
    wins = sum(1 for r in closed_rows if normalize_position_pnl(r) > 0)
    losses = sum(1 for r in closed_rows if normalize_position_pnl(r) < 0)
    flats = sum(1 for r in closed_rows if normalize_position_pnl(r) == 0)
    closed_count = len(closed_rows)
    win_rate = pct(wins, wins + losses) if (wins + losses) else 0.0
    cycle = as_int(get_any(final_pnl, ["cycle_id"], heartbeat.get("cycle_id", status.get("last_heartbeat_cycle", 0))))
    max_cycle = as_int(runtime.get("configured_cycles", status.get("configured_cycles", cycle)), cycle)
    accounting_ok = abs((open_pnl + closed_pnl) - total_pnl) <= 1e-5
    if "dashboard_accounting_invariant_passed" in status:
        accounting_ok = accounting_ok and str(status.get("dashboard_accounting_invariant_passed")).lower() == "true"
    if "accounting_invariant_passed" in runtime:
        accounting_ok = accounting_ok and str(runtime.get("accounting_invariant_passed")).lower() == "true"

    network_used = str(status.get("network_used", runtime.get("network_used", runtime.get("live_public_market_data_used", ""))))
    provider = status.get("provider", runtime.get("provider", "BINANCE_PUBLIC"))
    dashboard_fresh = bool(pnl_rows or open_rows or closed_rows or heartbeat)
    runner_status = str(status.get("runner_status", runtime.get("runner_status", runtime.get("r58_1_r3_runtime_status", "UNKNOWN"))))
    heartbeat_state = str(heartbeat.get("heartbeat_state", "ACTIVE" if "RUNNING" in runner_status else "FINAL"))
    last_heartbeat_utc = str(status.get("last_heartbeat_utc", heartbeat.get("heartbeat_utc", heartbeat.get("created_at_utc", ""))))

    forbidden_flags = {name: bool(str(status.get(name, runtime.get(name, False))).lower() == "true") for name in FORBIDDEN_RUNTIME_FLAGS}
    locks_clean = not any(forbidden_flags.values())

    return {
        "closed_count": closed_count,
        "open_count": len(open_rows),
        "wins": wins,
        "losses": losses,
        "flats": flats,
        "win_rate": win_rate,
        "total_pnl": total_pnl,
        "closed_pnl": closed_pnl,
        "open_pnl": open_pnl,
        "return_pct": return_pct,
        "cycle": cycle,
        "max_cycle": max_cycle,
        "accounting_ok": accounting_ok,
        "network_used": network_used,
        "provider": provider,
        "dashboard_fresh": dashboard_fresh,
        "runner_status": runner_status,
        "heartbeat_state": heartbeat_state,
        "last_heartbeat_utc": last_heartbeat_utc,
        "locks_clean": locks_clean,
        "forbidden_flags": forbidden_flags,
        "paper_only": status.get("paper_only", runtime.get("paper_only", True)),
        "public_data_only": status.get("public_data_only", runtime.get("public_data_only", True)),
        "live_public_market_data_used": status.get("live_public_market_data_used", runtime.get("live_public_market_data_used", bool(fetch_rows))),
        "blocker_summary": status.get("blocker_summary", runtime.get("blocker_summary", [])),
    }


def group_rows(closed_rows: Sequence[Mapping[str, object]], key_name: str) -> List[Dict[str, object]]:
    groups: MutableMapping[str, Dict[str, object]] = defaultdict(lambda: {
        "closed": 0,
        "wins": 0,
        "losses": 0,
        "flats": 0,
        "net_pnl": 0.0,
        "paper_pnl": 0.0,
    })
    for row in closed_rows:
        key = str(get_any(row, [key_name], "Edge #1" if key_name == "edge_id" else "UNKNOWN"))
        if not key or key == "UNKNOWN":
            key = "Edge #1" if key_name == "edge_id" else str(row.get("symbol", "UNKNOWN"))
        pnl = normalize_position_pnl(row)
        item = groups[key]
        item["closed"] = int(item["closed"]) + 1
        item["net_pnl"] = float(item["net_pnl"]) + pnl
        item["paper_pnl"] = float(item["paper_pnl"]) + pnl
        if pnl > 0:
            item["wins"] = int(item["wins"]) + 1
        elif pnl < 0:
            item["losses"] = int(item["losses"]) + 1
        else:
            item["flats"] = int(item["flats"]) + 1
    out: List[Dict[str, object]] = []
    for key, item in sorted(groups.items(), key=lambda kv: str(kv[0])):
        closed = int(item["closed"])
        wins = int(item["wins"])
        losses = int(item["losses"])
        item_out = dict(item)
        item_out[key_name] = key
        item_out["win_rate"] = pct(wins, wins + losses) if (wins + losses) else 0.0
        item_out["closed"] = closed
        out.append(item_out)
    return out


def build_curve_points(pnl_rows: Sequence[Mapping[str, object]], width: int = 1180, height: int = 160) -> str:
    values = [as_float(get_any(row, ["total_public_price_pnl_usd", "total_pnl_usd"], 0.0)) for row in pnl_rows]
    if not values:
        values = [0.0]
    if len(values) == 1:
        values = [0.0, values[0]]
    min_v = min(values)
    max_v = max(values)
    span = max(max_v - min_v, 1e-9)
    pts = []
    for idx, value in enumerate(values):
        x = 12 + (width - 24) * idx / max(1, len(values) - 1)
        y = 12 + (height - 24) * (1 - ((value - min_v) / span))
        pts.append(f"{x:.2f},{y:.2f}")
    return " ".join(pts)


def table_html(headers: Sequence[str], rows: Sequence[Mapping[str, object]], class_name: str = "") -> str:
    if not rows:
        return "<div class='empty'>No rows yet.</div>"
    head = "".join(f"<th>{esc(h)}</th>" for h in headers)
    body_parts: List[str] = []
    for row in rows:
        cells = []
        for h in headers:
            value = row.get(h, "")
            cls = ""
            if isinstance(value, (int, float)) or h.lower() in ("net pnl", "paper pnl", "closed_paper_pnl_usd", "win %", "win rate"):
                f = as_float(value, 0.0)
                if f > 0:
                    cls = " class='pos'"
                elif f < 0:
                    cls = " class='neg'"
            cells.append(f"<td{cls}>{esc(value)}</td>")
        body_parts.append("<tr>" + "".join(cells) + "</tr>")
    return f"<table class='{esc(class_name)}'><thead><tr>{head}</tr></thead><tbody>{''.join(body_parts)}</tbody></table>"


def render_legacy_style_html(bundle: Mapping[str, object], metrics: Mapping[str, object]) -> str:
    status: Mapping[str, object] = bundle.get("status", {}) if isinstance(bundle.get("status"), dict) else {}
    runtime: Mapping[str, object] = bundle.get("runtime", {}) if isinstance(bundle.get("runtime"), dict) else {}
    pnl_rows: List[Dict[str, str]] = bundle.get("pnl_rows", []) if isinstance(bundle.get("pnl_rows"), list) else []
    open_rows: List[Dict[str, str]] = bundle.get("open_rows", []) if isinstance(bundle.get("open_rows"), list) else []
    closed_rows: List[Dict[str, str]] = bundle.get("closed_rows", []) if isinstance(bundle.get("closed_rows"), list) else []

    edge_groups = group_rows(closed_rows, "edge_id") or [{
        "edge_id": "Edge #1", "closed": 0, "wins": 0, "losses": 0, "flats": 0,
        "win_rate": 0.0, "net_pnl": 0.0, "paper_pnl": 0.0,
    }]
    symbol_groups = group_rows(closed_rows, "symbol")

    edge_rows = []
    for item in edge_groups:
        edge_rows.append({
            "Edge": item.get("edge_id", "Edge #1"),
            "Closed": item.get("closed", 0),
            "Wins": item.get("wins", 0),
            "Losses": item.get("losses", 0),
            "Flats": item.get("flats", 0),
            "Win %": f"{as_float(item.get('win_rate')):.2f}%",
            "Net PnL": f"{as_float(item.get('net_pnl')):.6f}",
            "Paper PnL": f"{as_float(item.get('paper_pnl')):.6f}",
        })
    symbol_rows = []
    for item in symbol_groups:
        symbol_rows.append({
            "Symbol": item.get("symbol", "UNKNOWN"),
            "Closed": item.get("closed", 0),
            "Wins": item.get("wins", 0),
            "Losses": item.get("losses", 0),
            "Flats": item.get("flats", 0),
            "Win %": f"{as_float(item.get('win_rate')):.2f}%",
            "Net PnL": f"{as_float(item.get('net_pnl')):.6f}",
            "Paper PnL": f"{as_float(item.get('paper_pnl')):.6f}",
        })

    recent_closed = []
    for row in closed_rows[-16:]:
        recent_closed.append({
            "Position": get_any(row, ["paper_position_id"], ""),
            "Symbol": get_any(row, ["symbol"], ""),
            "Dir": get_any(row, ["direction"], ""),
            "Entry": get_any(row, ["entry_price"], ""),
            "Exit": get_any(row, ["exit_price"], ""),
            "Paper PnL": f"{normalize_position_pnl(row):.6f}",
            "Real Order": get_any(row, ["real_order_request_created", "real_order_submitted"], "False"),
        })

    progress_pct = pct(as_float(metrics.get("cycle")), max(1.0, as_float(metrics.get("max_cycle"), 1.0)))
    progress_pct = min(max(progress_pct, 0.0), 100.0)
    curve_points = build_curve_points(pnl_rows)
    generated_at = utc_now_iso()

    html = f"""<!doctype html>
<html>
<head>
  <meta charset="utf-8">
  <meta http-equiv="refresh" content="20">
  <title>AlSultanBot r58.1-r3 Legacy Public-Paper Dashboard</title>
  <style>
    :root {{
      --bg:#06131d; --panel:#0a2030; --panel2:#081a28; --border:#12384d;
      --text:#dff7ff; --muted:#7ba9b9; --cyan:#00d4ff; --green:#2ee891; --red:#ff5f7a; --yellow:#ffd166;
    }}
    * {{ box-sizing:border-box; }}
    body {{ margin:0; background:linear-gradient(180deg,#04101a,#071724 45%,#050d14); color:var(--text); font-family:Consolas, 'Segoe UI', Arial, sans-serif; font-size:13px; }}
    .wrap {{ max-width:1500px; margin:0 auto; padding:16px 22px 26px; }}
    .topbar {{ display:flex; align-items:center; justify-content:space-between; margin-bottom:12px; }}
    .title {{ font-size:16px; font-weight:800; letter-spacing:.3px; color:#eaffff; }}
    .subtitle {{ color:var(--muted); font-size:11px; margin-top:2px; }}
    .controls button {{ background:#0d2b40; color:var(--text); border:1px solid var(--border); border-radius:5px; padding:5px 9px; margin-left:6px; cursor:pointer; font-size:11px; }}
    .cards {{ display:grid; grid-template-columns:repeat(4,1fr); gap:10px; margin-bottom:10px; }}
    .card {{ background:linear-gradient(180deg,var(--panel),var(--panel2)); border:1px solid var(--border); border-radius:8px; min-height:72px; padding:12px 14px; box-shadow:0 0 24px rgba(0,212,255,.05) inset; }}
    .card .label {{ color:#cfeefa; font-size:11px; font-weight:700; margin-bottom:9px; }}
    .card .value {{ font-size:24px; line-height:1; font-weight:900; letter-spacing:.2px; }}
    .card .sub {{ color:var(--muted); margin-top:7px; font-size:10px; }}
    .pos {{ color:var(--green)!important; }} .neg {{ color:var(--red)!important; }} .warn {{ color:var(--yellow)!important; }} .cyan {{ color:var(--cyan)!important; }}
    .triple {{ display:grid; grid-template-columns:1.15fr .85fr 1fr; gap:10px; margin-bottom:10px; }}
    .panel {{ background:rgba(8,28,43,.96); border:1px solid var(--border); border-radius:8px; padding:12px 14px; overflow:hidden; }}
    .panel h3 {{ margin:0 0 8px; font-size:11px; color:#d9f5ff; }}
    .pill {{ display:inline-block; background:#092b3d; border:1px solid #174d66; color:#aeeeff; border-radius:12px; padding:3px 8px; font-size:10px; margin:2px 5px 2px 0; }}
    .goodpill {{ border-color:#1f8a5c; color:#74ffb5; }} .badpill {{ border-color:#8f2f45; color:#ff9cad; }}
    .chart {{ height:190px; padding:8px 8px 4px; }}
    .chart svg {{ width:100%; height:160px; overflow:visible; }}
    .section-grid {{ display:grid; grid-template-columns:1fr 1fr; gap:10px; margin-top:10px; }}
    table {{ width:100%; border-collapse:collapse; color:#d8f7ff; font-size:10px; }}
    th {{ text-align:left; color:#a8d8e8; font-weight:700; border-bottom:1px solid #12384d; padding:6px 8px; }}
    td {{ border-bottom:1px solid rgba(18,56,77,.65); padding:6px 8px; }}
    tr:hover td {{ background:#0c2738; }}
    .empty {{ color:var(--muted); padding:10px 4px; }}
    .progress {{ height:6px; width:100%; background:#061522; border-radius:10px; overflow:hidden; border:1px solid #12384d; margin-top:8px; }}
    .bar {{ height:100%; width:{progress_pct:.2f}%; background:linear-gradient(90deg,#00d4ff,#2ee891); }}
    .footer {{ margin-top:12px; color:#719cad; font-size:10px; display:flex; justify-content:space-between; }}
    @media (max-width:900px) {{ .cards{{grid-template-columns:1fr 1fr}} .triple,.section-grid{{grid-template-columns:1fr}} }}
  </style>
  <script>
    function hardRefresh() {{ window.location.reload(); }}
    function pauseRefresh() {{
      const metas = document.getElementsByTagName('meta');
      for (let i=0; i<metas.length; i++) {{ if (metas[i].httpEquiv === 'refresh') metas[i].remove(); }}
      document.getElementById('refresh_state').innerText = 'auto refresh paused';
    }}
  </script>
</head>
<body>
<div class="wrap">
  <div class="topbar">
    <div>
      <div class="title">r58.1-r3 supervised public-paper dashboard — legacy style</div>
      <div class="subtitle">reads local memory files only · no pump control · no private endpoints · no orders</div>
    </div>
    <div class="controls"><span id="refresh_state" class="subtitle">auto refresh 20s</span><button onclick="hardRefresh()">Refresh</button><button onclick="pauseRefresh()">Pause Auto Refresh</button></div>
  </div>

  <div class="cards">
    <div class="card"><div class="label">Closed Observations</div><div class="value">{esc(metrics.get('closed_count', 0))}</div><div class="sub pos">Open {esc(metrics.get('open_count', 0))}</div></div>
    <div class="card"><div class="label">Win Rate</div><div class="value">{fmt_pct(metrics.get('win_rate', 0.0))}</div><div class="sub">W {esc(metrics.get('wins',0))} / L {esc(metrics.get('losses',0))} / F {esc(metrics.get('flats',0))}</div></div>
    <div class="card"><div class="label">Net PnL</div><div class="value {'pos' if as_float(metrics.get('total_pnl')) >= 0 else 'neg'}">${fmt_num(metrics.get('total_pnl'), 4)}</div><div class="sub">closed ${fmt_num(metrics.get('closed_pnl'), 4)} · open ${fmt_num(metrics.get('open_pnl'), 4)}</div></div>
    <div class="card"><div class="label">Paper Return</div><div class="value {'pos' if as_float(metrics.get('return_pct')) >= 0 else 'neg'}">{fmt_pct(metrics.get('return_pct'))}</div><div class="sub">reported from clean accounting</div></div>
  </div>

  <div class="triple">
    <div class="panel"><h3>Market Source</h3>
      <span class="pill">{esc(metrics.get('provider','BINANCE_PUBLIC'))}</span>
      <span class="pill">24H_TICKER / public price</span>
      <span class="pill {'goodpill' if str(metrics.get('network_used')).lower() in ('true','1','yes') else ''}">network={esc(metrics.get('network_used',''))}</span>
      <span class="pill goodpill">dashboard local files only</span>
    </div>
    <div class="panel"><h3>PnL Integrity</h3>
      <span class="pill {'goodpill' if metrics.get('accounting_ok') else 'badpill'}">accounting={esc(metrics.get('accounting_ok'))}</span>
      <span class="pill goodpill">double-count blocked</span>
      <span class="pill">cycle {esc(metrics.get('cycle'))}/{esc(metrics.get('max_cycle'))}</span>
      <div class="progress"><div class="bar"></div></div>
    </div>
    <div class="panel"><h3>Execution Locks</h3>
      <span class="pill {'goodpill' if metrics.get('locks_clean') else 'badpill'}">No order / no live trading</span>
      <span class="pill">paper only={esc(metrics.get('paper_only'))}</span>
      <span class="pill">public only={esc(metrics.get('public_data_only'))}</span>
      <span class="pill">private={esc(metrics.get('forbidden_flags',{}).get('private_endpoint_used', False))}</span>
      <span class="pill">real order={esc(metrics.get('forbidden_flags',{}).get('real_order_submitted', False))}</span>
      <span class="pill">live={esc(metrics.get('forbidden_flags',{}).get('live_trading', False))}</span>
    </div>
  </div>

  <div class="panel chart"><h3>Recent Net PnL Curve</h3>
    <svg viewBox="0 0 1180 160" preserveAspectRatio="none">
      <defs><linearGradient id="lineg" x1="0" x2="1"><stop offset="0" stop-color="#00d4ff"/><stop offset="1" stop-color="#2ee891"/></linearGradient></defs>
      <line x1="12" y1="148" x2="1168" y2="148" stroke="#12384d" stroke-width="1" />
      <line x1="12" y1="12" x2="12" y2="148" stroke="#12384d" stroke-width="1" />
      <polyline fill="none" stroke="url(#lineg)" stroke-width="4" points="{curve_points}" />
    </svg>
  </div>

  <div class="section-grid">
    <div class="panel"><h3>Edge Breakdown</h3>{table_html(['Edge','Closed','Wins','Losses','Flats','Win %','Net PnL','Paper PnL'], edge_rows)}</div>
    <div class="panel"><h3>Symbol Breakdown</h3>{table_html(['Symbol','Closed','Wins','Losses','Flats','Win %','Net PnL','Paper PnL'], symbol_rows)}</div>
  </div>

  <div class="section-grid">
    <div class="panel"><h3>Recent Closed Paper Positions</h3>{table_html(['Position','Symbol','Dir','Entry','Exit','Paper PnL','Real Order'], recent_closed)}</div>
    <div class="panel"><h3>Runtime Status</h3>
      <table><tbody>
        <tr><th>runner_status</th><td>{esc(metrics.get('runner_status'))}</td></tr>
        <tr><th>heartbeat</th><td>{esc(metrics.get('heartbeat_state'))}</td></tr>
        <tr><th>last_heartbeat_utc</th><td>{esc(metrics.get('last_heartbeat_utc'))}</td></tr>
        <tr><th>paper_only</th><td>{esc(metrics.get('paper_only'))}</td></tr>
        <tr><th>public_data_only</th><td>{esc(metrics.get('public_data_only'))}</td></tr>
        <tr><th>live_public_market_data_used</th><td>{esc(metrics.get('live_public_market_data_used'))}</td></tr>
        <tr><th>blocker_summary</th><td>{esc(metrics.get('blocker_summary'))}</td></tr>
      </tbody></table>
    </div>
  </div>

  <div class="footer"><span>Generated {generated_at} · r58.1-r3c dashboard hotfix · local files only</span><span>{esc(VERSION)}</span></div>
</div>
</body>
</html>"""
    return html


def render_once(latest_dir: Path, r3_output_dir: Path, legacy_dir: Path, *, overwrite: bool = True) -> Dict[str, object]:
    latest_dir.mkdir(parents=True, exist_ok=True)
    legacy_dir.mkdir(parents=True, exist_ok=True)
    bundle = load_latest_bundle(latest_dir, r3_output_dir)
    metrics = compute_metrics(bundle)
    html = render_legacy_style_html(bundle, metrics)

    output_paths = [latest_dir / OUTPUT_LEGACY_HTML]
    if overwrite:
        output_paths.append(latest_dir / OUTPUT_HTML)
    output_paths.append(legacy_dir / OUTPUT_LEGACY_HTML)
    if overwrite:
        output_paths.append(legacy_dir / OUTPUT_HTML)
    for path in output_paths:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(html, encoding="utf-8")

    report = {
        "r58_1_r3c_status": "R58_1_R3C_LEGACY_STYLE_DASHBOARD_RENDERED",
        "r58_1_r3c_decision": "LEGACY_STYLE_DASHBOARD_READY_LOCAL_FILES_ONLY" if metrics["dashboard_fresh"] else "LEGACY_STYLE_DASHBOARD_HELD_NO_SOURCE_ROWS_YET",
        "version": VERSION,
        "latest_dir": str(latest_dir),
        "r3_output_dir": str(r3_output_dir),
        "legacy_dir": str(legacy_dir),
        "dashboard_html": str(latest_dir / OUTPUT_HTML),
        "legacy_style_dashboard_html": str(latest_dir / OUTPUT_LEGACY_HTML),
        "rendered_at_utc": utc_now_iso(),
        "dashboard_fresh": bool(metrics["dashboard_fresh"]),
        "closed_observation_count": metrics["closed_count"],
        "open_position_count": metrics["open_count"],
        "win_rate_percent": round(as_float(metrics["win_rate"]), 6),
        "total_public_price_pnl_usd": round(as_float(metrics["total_pnl"]), 6),
        "return_on_allocated_percent": round(as_float(metrics["return_pct"]), 6),
        "accounting_invariant_passed": bool(metrics["accounting_ok"]),
        "dashboard_network_used": False,
        "runner_logic_changed": False,
        "strategy_logic_changed": False,
        "order_endpoint_used": False,
        "real_order_submitted": False,
        "live_trading": False,
        "blocker_summary": [] if metrics["dashboard_fresh"] else ["NO_R58_1_R3_SOURCE_ROWS_YET"],
    }
    write_json(latest_dir / OUTPUT_STATUS, report)
    write_json(legacy_dir / OUTPUT_STATUS, report)
    return report


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--latest-dir", default=str(DEFAULT_LATEST_DIR))
    parser.add_argument("--r3-output-dir", default=str(DEFAULT_R3_OUTPUT_DIR))
    parser.add_argument("--legacy-dir", default=str(DEFAULT_LEGACY_DIR))
    parser.add_argument("--overwrite", action="store_true", help="Overwrite dashboard_snapshot.html so the usual Start-Process command opens the legacy-style UI.")
    parser.add_argument("--progress", action="store_true")
    parser.add_argument("--watch", action="store_true", help="Keep re-rendering while the 24h runner is active.")
    parser.add_argument("--interval-seconds", type=float, default=5.0)
    parser.add_argument("--max-renders", type=int, default=0, help="0 means unlimited when --watch is set.")
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    latest_dir = Path(args.latest_dir)
    r3_output_dir = Path(args.r3_output_dir)
    legacy_dir = Path(args.legacy_dir)

    render_count = 0
    while True:
        report = render_once(latest_dir, r3_output_dir, legacy_dir, overwrite=bool(args.overwrite))
        render_count += 1
        if args.progress:
            print(
                "r58.1-r3c legacy dashboard render="
                f"{render_count} closed={report['closed_observation_count']} "
                f"open={report['open_position_count']} pnl={report['total_public_price_pnl_usd']} "
                f"fresh={report['dashboard_fresh']}"
            )
        if not args.watch:
            break
        if args.max_renders and render_count >= args.max_renders:
            break
        time.sleep(max(1.0, float(args.interval_seconds)))

    if args.progress:
        for key in [
            "r58_1_r3c_status",
            "r58_1_r3c_decision",
            "version",
            "dashboard_html",
            "legacy_style_dashboard_html",
            "closed_observation_count",
            "open_position_count",
            "win_rate_percent",
            "total_public_price_pnl_usd",
            "accounting_invariant_passed",
            "dashboard_network_used",
            "runner_logic_changed",
            "strategy_logic_changed",
            "order_endpoint_used",
            "real_order_submitted",
            "live_trading",
            "blocker_summary",
        ]:
            print(f"{key}={report.get(key)}")
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
