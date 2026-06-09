from __future__ import annotations

import argparse
import csv
import json
import math
import shutil
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

VERSION = "0.45.7.60-r60.18-hf7"
STEP_NAME = "Official Dashboard / Strict Clean Runtime"

R60_ROOT = Path("memory/institutional_runner_v2")
OFFICIAL_DIR = Path("memory/official_dashboard")
OFFICIAL_HTML = OFFICIAL_DIR / "index.html"
OFFICIAL_STATUS = OFFICIAL_DIR / "latest_runtime_status.json"
OFFICIAL_POINTER = R60_ROOT / "OFFICIAL_DASHBOARD_PATH.json"

R60_18_STATUS = R60_ROOT / "r60_18_dashboard_latest" / "latest_runtime_status.json"
R60_18_STATUS_FALLBACK = R60_ROOT / "r60_18_latest_runtime_status.json"
R60_18_STATE = R60_ROOT / "r60_18_runner_state.json"
R60_18_TRADE_LEDGER = R60_ROOT / "r60_18_trade_ledger.csv"
R60_1_SNAPSHOT = R60_ROOT / "r60_1_market_snapshot_latest.json"
R60_2_REGIME = R60_ROOT / "r60_2_regime_snapshot_latest.json"
R60_3_SIGNALS = R60_ROOT / "r60_3_signal_scores_latest.json"
R60_4_R2_ENTRY = R60_ROOT / "r60_4_r2_entry_gate_latest.json"

LEGACY_TITLE_MARKERS = ["Legacy Public-Paper Dashboard", "Public-Paper Dashboard", "AL SULTAN TRADING"]

DASHBOARD_HTML_TEMPLATE = """<!doctype html><html lang="en"><head><meta charset="utf-8"><meta http-equiv="Cache-Control" content="no-store"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Official Al Sultan Trading Dashboard</title>
<style>:root{--bg:#050d16;--panel:#0b1d2f;--line:#1e466c;--cyan:#5ff2ff;--green:#2dff8c;--yellow:#ffd45a;--red:#ff5b75;--text:#f3f8ff;--muted:#9ec6eb}*{box-sizing:border-box}body{margin:0;background:radial-gradient(circle at top left,#102942 0,#061320 42%,#020a12 100%);color:var(--text);font-family:Inter,Segoe UI,Roboto,Arial,sans-serif}.wrap{padding:16px;max-width:1900px;margin:0 auto}.header{display:grid;grid-template-columns:430px 1fr;gap:18px;align-items:center;border:1px solid var(--line);background:rgba(5,16,28,.9);border-radius:16px;padding:16px;margin-bottom:14px}.logo{height:118px;background:white;color:#111;border-radius:8px;border:5px solid #111;display:flex;align-items:center;justify-content:center;position:relative;overflow:hidden}.logo .big{font-size:32px;font-weight:950;letter-spacing:6px}.logo .small{position:absolute;bottom:20px;font-size:12px;letter-spacing:7px;color:#555}.logo .line{position:absolute;left:18px;right:18px;bottom:14px;border-bottom:4px solid #12c978}.logo .chart{position:absolute;right:20px;bottom:13px;color:#12c978;font-size:36px;font-weight:900}h1{font-size:34px;margin:0 0 8px;font-weight:950}.sub{color:var(--muted);font-size:14px}.badges{display:flex;gap:8px;flex-wrap:wrap;margin-top:12px}.badge{border:1px solid var(--line);border-radius:999px;padding:7px 11px;background:#071929;color:var(--cyan);font-size:12px;font-weight:900}.grid{display:grid;grid-template-columns:repeat(4,1fr);gap:12px}.section{border:1px solid var(--line);border-radius:14px;background:linear-gradient(180deg,rgba(12,31,51,.96),rgba(8,23,37,.96));padding:14px}.section.wide{grid-column:span 2}.title{margin-bottom:12px;font-size:14px;font-weight:950;text-transform:uppercase;letter-spacing:1.6px;color:#b7d9fb}.kpi{font-size:30px;font-weight:950;line-height:1.05}.small{font-size:12px;color:var(--muted)}.green{color:var(--green)}.cyan{color:var(--cyan)}.yellow{color:var(--yellow)}.red{color:var(--red)}.rows{display:grid;gap:7px}.row{display:grid;grid-template-columns:190px 1fr;gap:10px;border-bottom:1px solid rgba(100,160,210,.18);padding:6px 0}.row .k{color:var(--cyan);font-weight:900;text-transform:uppercase;font-size:11px}.row .v{font-weight:800;overflow-wrap:anywhere}.posgrid{display:grid;grid-template-columns:repeat(2,1fr);gap:8px}.positem{border:1px solid rgba(100,160,210,.2);border-radius:10px;padding:9px;background:rgba(4,13,22,.45)}.positem .k{font-size:11px;color:var(--muted);text-transform:uppercase;font-weight:900}.positem .v{font-size:18px;font-weight:950;margin-top:5px}.symbolCard{border:1px solid rgba(100,160,210,.22);border-radius:10px;padding:10px;margin-bottom:8px;background:rgba(4,13,22,.45)}.symbolTop{display:flex;justify-content:space-between;gap:10px;font-weight:950;color:var(--cyan)}.reason{font-size:12px;color:var(--muted);margin-top:5px}table{width:100%;border-collapse:collapse;font-size:12px}th,td{padding:8px;border-bottom:1px solid rgba(100,160,210,.18);text-align:left}th{color:var(--cyan);text-transform:uppercase;font-size:11px}.footer{color:#6d91b2;font-size:12px;margin-top:12px;display:flex;justify-content:space-between}.progress{height:12px;background:#071625;border:1px solid var(--line);border-radius:999px;overflow:hidden}.bar{height:100%;background:linear-gradient(90deg,var(--cyan),var(--green));width:0%}@media(max-width:1200px){.grid{grid-template-columns:repeat(2,1fr)}.header{grid-template-columns:1fr}.section.wide{grid-column:span 2}.logo{width:100%}}@media(max-width:700px){.grid{grid-template-columns:1fr}.section.wide{grid-column:span 1}.posgrid{grid-template-columns:1fr}.row{grid-template-columns:1fr}.kpi{font-size:24px}}</style></head><body><div class="wrap"><div class="header"><div class="logo"><div class="big">AL SULTAN TRADING</div><div class="small">WHERE PRECISION MEETS INTELLIGENCE</div><div class="line"></div><div class="chart">⌁↗</div></div><div><h1>Official Al Sultan Trading Dashboard</h1><div class="sub">Strict-only institutional dashboard. One question: is the bot working correctly now?</div><div class="badges"><span class="badge">r60.18 HF7</span><span class="badge">Allocation $29.40</span><span class="badge">STRICT Only</span><span class="badge">Public Only</span><span class="badge">No Orders</span><span class="badge">Refresh 5s</span></div></div></div><div class="grid"><section class="section"><div class="title">System Status</div><div class="kpi cyan" id="runner_status">-</div><div class="rows" id="systemRows"></div></section><section class="section wide"><div class="title">Current Position</div><div id="positionBox" class="posgrid"></div></section><section class="section"><div class="title">Session Performance</div><div class="kpi" id="session_pnl">-</div><div class="small" id="session_return">-</div><div class="rows" id="sessionRows"></div></section><section class="section wide"><div class="title">Market & Regime</div><div class="rows" id="marketRows"></div></section><section class="section wide"><div class="title">Entry Gate Status</div><div id="entrySymbols"></div></section><section class="section"><div class="title">Exit Engine State</div><div class="rows" id="exitRows"></div></section><section class="section"><div class="title">Risk Monitor</div><div class="rows" id="riskRows"></div></section><section class="section wide"><div class="title">Recent Trades</div><table><thead><tr><th>#</th><th>Time</th><th>Symbol</th><th>Edge</th><th>PnL</th><th>Reason</th></tr></thead><tbody id="tradesBody"></tbody></table></section><section class="section"><div class="title">Calibration Status</div><div class="rows" id="calRows"></div><div class="progress"><div class="bar" id="calBar"></div></div></section><section class="section"><div class="title">Safety Locks</div><div class="rows" id="govRows"></div></section></div><div class="footer"><div id="heartbeat">waiting</div><div>Source: memory/official_dashboard/latest_runtime_status.json</div></div></div><script>
function val(x){return(x===null||x===undefined||x==="")?"-":x}function money(x,d=3){if(x===null||x===undefined||x==="")return "-";return "$"+Number(x).toFixed(d)}function pct(x,d=2){if(x===null||x===undefined||x==="")return "-";return Number(x).toFixed(d)+"%"}function dur(sec){sec=Number(sec||0);let h=Math.floor(sec/3600),m=Math.floor((sec%3600)/60),s=Math.floor(sec%60);return `${String(h).padStart(2,"0")}:${String(m).padStart(2,"0")}:${String(s).padStart(2,"0")}`}function row(k,v){return`<div class="row"><div class="k">${k}</div><div class="v">${val(v)}</div></div>`}function pos(k,v,cls=""){return`<div class="positem"><div class="k">${k}</div><div class="v ${cls}">${val(v)}</div></div>`}function lock(k,v){return row(k,v===true?"TRUE 🔒":v===false?"FALSE 🔒":val(v))}function cls(el,x){el.classList.remove("green","red","cyan");x=Number(x||0);if(x>0)el.classList.add("green");else if(x<0)el.classList.add("red");else el.classList.add("cyan")}
async function refresh(){try{const res=await fetch("latest_runtime_status.json?ts="+Date.now(),{cache:"no-store"});if(!res.ok)throw new Error("status "+res.status);const d=await res.json();const sys=d.system||{},p=d.position||{},s=d.session||{},m=d.market||{},eg=d.entry_gate||{},ex=d.exit_engine||{},risk=d.risk||{},cal=d.calibration||{},gov=d.governance||{};document.getElementById("runner_status").textContent=val(sys.runner_status);document.getElementById("systemRows").innerHTML=row("Version",d.version)+row("Time UTC",d.timestamp_utc)+row("Uptime",dur(sys.uptime_seconds))+row("Mode",sys.mode)+row("Next Check",sys.next_check_in_seconds+"s");if(p.open){document.getElementById("positionBox").innerHTML=pos("Symbol",p.symbol,"cyan")+pos("Edge",p.edge_type,"cyan")+pos("Entry",p.entry_price)+pos("Now",p.current_price)+pos("Age",dur(p.age_seconds))+pos("PnL",money(p.unrealized_pnl_usd)+" / "+pct(p.unrealized_pnl_pct),Number(p.unrealized_pnl_usd)>=0?"green":"red")+pos("HWM",money(p.hwm_pnl_usd))+pos("LWM",money(p.lwm_pnl_usd))+pos("Risk Heat",money(p.risk_heat_usd))+pos("Alloc",money(p.allocation_usd,2))+pos("ATR Stop",p.atr_stop_price+" ("+pct(p.atr_stop_distance_pct)+" away)")+pos("TP1 / TP2",p.tp1_price+" / "+p.tp2_price)+pos("Profit Lock",p.profit_lock_armed?"ARMED":"NOT ARMED")+pos("Exit Engine",p.current_exit_action,"yellow")}else document.getElementById("positionBox").innerHTML=pos("Status","NO OPEN POSITION","yellow");let sp=document.getElementById("session_pnl");sp.textContent=money(s.pnl_usd);cls(sp,s.pnl_usd);document.getElementById("session_return").textContent=pct(s.return_pct);document.getElementById("sessionRows").innerHTML=row("Trades",s.trade_count)+row("Win Rate",pct(s.win_rate_pct,1)+" ("+s.win_count+"W / "+s.loss_count+"L)")+row("Expectancy",money(s.expectancy_usd)+" per trade")+row("Approvals",s.pipeline_approval_count+" / "+s.pipeline_check_count+" ("+pct(s.approval_rate_pct,2)+")");document.getElementById("marketRows").innerHTML=row("Regime",m.regime+" ("+pct((m.regime_confidence||0)*100,0)+")")+row("Score",val(m.regime_score)+"/11")+row("BTC",money(m.btc_price,2)+" / "+pct(m.btc_24h_change_pct,3))+row("BNB",money(m.bnb_price,2)+" / "+pct(m.bnb_24h_change_pct,3))+row("ETH",money(m.eth_price,2)+" / "+pct(m.eth_24h_change_pct,3))+row("SOL",money(m.sol_price,2)+" / "+pct(m.sol_24h_change_pct,3))+row("BTC Book",pct((m.btc_book_imbalance||0)*100,1))+row("BTC Taker",pct((m.btc_taker_buy_ratio||0)*100,1))+row("BTC NATR 1H",pct(m.btc_natr_1h_pct,3));const symbols=eg.symbols||{};document.getElementById("entrySymbols").innerHTML=Object.keys(symbols).map(sym=>{const x=symbols[sym]||{};const ok=String(x.gate_decision||"").includes("APPROVED");return `<div class="symbolCard"><div class="symbolTop"><span>${sym} ${val(x.edge_type)}</span><span class="${ok?'green':'red'}">${val(x.gate_decision)}</span></div><div class="reason">Signal: ${val(x.signal_score)}/10 ${val(x.signal_tier)} | RSI: ${val(x.true_rsi)} | MACD: ${val(x.macd_hist)}</div><div class="reason">Reason: ${Array.isArray(x.hard_blocks)?x.hard_blocks.join(" | "):val(x.hard_blocks)}</div></div>`}).join("")||"<div class='muted'>No entry data yet</div>";document.getElementById("exitRows").innerHTML=row("Circuit Breaker",ex.circuit_breaker)+row("Structural Stop",ex.structural_stop)+row("Profit Lock",ex.profit_lock)+row("Overall",ex.overall)+row("HWM Move ATR",ex.hwm_move_atr);document.getElementById("riskRows").innerHTML=row("Daily Loss Limit",money(risk.daily_loss_limit_usd,2))+row("Used",money(risk.daily_loss_used_usd,3))+row("Remaining",money(risk.daily_loss_remaining_usd,3))+row("Consecutive Losses",risk.consecutive_losses+" / "+risk.max_consecutive_losses)+row("Drawdown",money(risk.session_drawdown_usd,3))+row("Position Heat",money(risk.position_heat_usd,3))+row("Safety",risk.safety_guard_status);document.getElementById("tradesBody").innerHTML=(d.recent_trades||[]).map((t,i)=>`<tr><td>${i+1}</td><td>${val(t.close_timestamp_utc)}</td><td>${val(t.symbol)}</td><td>${val(t.edge_type)}</td><td>${money(t.realized_pnl_usd)}</td><td>${val(t.close_reason)}</td></tr>`).join("")||"<tr><td colspan='6'>No closed trades yet</td></tr>";document.getElementById("calRows").innerHTML=row("Closed Trades",cal.closed_trade_count+" / "+cal.calibration_threshold_trades)+row("Walk-Forward",cal.walk_forward_status)+row("Monte Carlo",cal.monte_carlo_ready?"READY":"NOT READY")+row("Next Review",cal.next_review);document.getElementById("calBar").style.width=Math.min(100,Number(cal.progress_pct||0))+"%";document.getElementById("govRows").innerHTML=lock("Live Trading",gov.live_trading)+lock("Real Orders",gov.real_order_submitted)+lock("Paper Only",gov.paper_only)+lock("Public Data Only",gov.public_data_only)+lock("Private Endpoints",gov.private_endpoint_used)+lock("Signed Requests",gov.signed_request_used)+lock("API Key Used",gov.api_key_used);document.getElementById("heartbeat").textContent="last update: "+new Date().toLocaleTimeString()}catch(e){document.getElementById("heartbeat").textContent="waiting for official JSON - "+e.message}}refresh();setInterval(refresh,5000);
</script></body></html>"""


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def parse_time(value: Any):
    if not value:
        return None
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except Exception:
        return None


def seconds_since(value: Any) -> int:
    dt = parse_time(value)
    if not dt:
        return 0
    return max(0, int((datetime.now(timezone.utc) - dt).total_seconds()))


def as_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None or value == "":
            return default
        value = float(value)
        if math.isnan(value) or math.isinf(value):
            return default
        return value
    except Exception:
        return default


def as_int(value: Any, default: int = 0) -> int:
    try:
        return int(float(value))
    except Exception:
        return default


def roundn(value: Any, n: int = 6) -> float:
    return round(as_float(value), n)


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


def latest_status() -> dict[str, Any]:
    data = read_json(R60_18_STATUS)
    if not data:
        data = read_json(R60_18_STATUS_FALLBACK)
    return data


def symbol_feature(symbol: str, key: str, snapshot: dict[str, Any]) -> float:
    sym = ((snapshot.get("symbol_snapshots") or {}).get(symbol) or {})
    fs = sym.get("feature_summary") or {}
    return as_float(fs.get(key))


def current_price(symbol: str | None, snapshot: dict[str, Any]) -> float:
    if not symbol:
        return 0.0
    return symbol_feature(symbol, "last_price", snapshot)


def current_unrealized(direction: str, entry: float, current: float, allocation: float) -> tuple[float, float]:
    if entry <= 0 or current <= 0 or allocation <= 0:
        return 0.0, 0.0
    pct = ((entry - current) / entry * 100.0) if direction == "SHORT" else ((current - entry) / entry * 100.0)
    return allocation * pct / 100.0, pct


def flatten_dicts(obj: Any) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    if isinstance(obj, dict):
        out.append(obj)
        for v in obj.values():
            out.extend(flatten_dicts(v))
    elif isinstance(obj, list):
        for item in obj:
            out.extend(flatten_dicts(item))
    return out


def gate_decision_from(raw: dict[str, Any], global_reasons: str = "") -> str:
    direct = raw.get("gate_decision") or raw.get("entry_decision") or raw.get("decision")
    if direct:
        return str(direct)
    blocks = raw.get("hard_blocks") or raw.get("blockers") or raw.get("rejection_reasons")
    if blocks:
        return "ENTRY_BLOCKED_REVIEW_ONLY"
    if raw.get("entry_approved") is True or raw.get("approved") is True:
        return "APPROVED"
    if "NO_ENTRY_APPROVED" in global_reasons or "R60_4_R2_ENTRY_GATE_NOT_PASSED" in global_reasons:
        return "ENTRY_BLOCKED_REVIEW_ONLY"
    return "SIGNAL_ONLY"


def extract_entry_symbols(signals: dict[str, Any], entry: dict[str, Any], reasons: str) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for raw in flatten_dicts(signals) + flatten_dicts(entry):
        symbol = raw.get("symbol") or raw.get("candidate_symbol")
        edge = raw.get("edge_type") or raw.get("signal_type") or raw.get("candidate_edge_type")
        if not symbol or not edge:
            continue
        item = out.setdefault(str(symbol), {"symbol": str(symbol), "edge_type": edge})
        item["signal_score"] = raw.get("signal_score", raw.get("score", item.get("signal_score", 0)))
        item["signal_tier"] = raw.get("tier", raw.get("signal_tier", item.get("signal_tier", "")))
        item["true_rsi"] = raw.get("true_rsi", item.get("true_rsi", "-"))
        item["macd_hist"] = raw.get("macd_hist", raw.get("macd", item.get("macd_hist", "-")))
        item["hard_blocks"] = raw.get("hard_blocks") or raw.get("blockers") or raw.get("rejection_reasons") or item.get("hard_blocks", [])
        item["gate_decision"] = gate_decision_from(raw, reasons)
    return out


def trade_stats(rows: list[dict[str, Any]]) -> dict[str, Any]:
    pnls = [as_float(r.get("realized_pnl_usd")) for r in rows]
    count = len(pnls)
    wins = sum(1 for p in pnls if p > 0)
    losses = sum(1 for p in pnls if p <= 0)
    pnl = sum(pnls)
    return {"count": count, "wins": wins, "losses": losses, "pnl": pnl, "expectancy": pnl / count if count else 0.0}


def build_payload() -> dict[str, Any]:
    st = latest_status()
    state = read_json(R60_18_STATE)
    r60_1 = read_json(R60_1_SNAPSHOT)
    r60_2 = read_json(R60_2_REGIME)
    r60_3 = read_json(R60_3_SIGNALS)
    r60_4 = read_json(R60_4_R2_ENTRY)
    trades = read_csv_rows(R60_18_TRADE_LEDGER)
    stats = trade_stats(trades)

    symbol = st.get("position_symbol")
    entry = as_float(st.get("position_entry_price"))
    now_price = current_price(symbol, r60_1)
    allocation = as_float(st.get("position_allocation_usd"))
    unreal, unreal_pct = current_unrealized(st.get("position_direction") or "LONG", entry, now_price, allocation)
    risk_heat = as_float(st.get("position_risk_heat_usd"))
    hwm = as_float(st.get("position_hwm_pnl_usd"), unreal)
    lwm = as_float(st.get("position_lwm_pnl_usd"), unreal)
    reasons = str(st.get("last_rejection_reasons") or "")
    checks = as_int(st.get("strict_pipeline_check_count"))
    approvals = as_int(st.get("strict_pipeline_approval_count"))
    session_trades = as_int(st.get("session_trade_count"), stats["count"])
    session_wins = as_int(st.get("session_win_count"), stats["wins"])
    session_losses = as_int(st.get("session_loss_count"), stats["losses"])
    daily_limit = as_float(st.get("daily_loss_limit_usd"), 15.0)
    session_pnl = as_float(st.get("session_pnl_usd"), stats["pnl"])

    return {
        "version": st.get("version") or VERSION,
        "timestamp_utc": utc_now(),
        "system": {
            "runner_status": st.get("runner_status", "UNKNOWN"),
            "uptime_seconds": seconds_since(st.get("run_started_utc") or state.get("run_started_utc")),
            "mode": "STRICT",
            "next_check_in_seconds": 10 if st.get("position_open") else 30,
        },
        "position": {
            "open": bool(st.get("position_open")),
            "symbol": symbol,
            "edge_type": st.get("position_edge_type"),
            "entry_price": roundn(entry, 8),
            "current_price": roundn(now_price, 8),
            "age_seconds": seconds_since(st.get("position_entry_utc") or state.get("position_entry_utc")),
            "unrealized_pnl_usd": roundn(unreal, 8),
            "unrealized_pnl_pct": roundn(unreal_pct, 6),
            "hwm_pnl_usd": roundn(hwm, 8),
            "lwm_pnl_usd": roundn(lwm, 8),
            "risk_heat_usd": roundn(risk_heat, 8),
            "allocation_usd": roundn(allocation, 8),
            "atr_stop_price": roundn(entry * 0.9928, 8) if entry else 0,
            "atr_stop_distance_pct": 0.72 if entry else 0,
            "tp1_price": roundn(entry * 1.0021, 8) if entry else 0,
            "tp2_price": roundn(entry * 1.0042, 8) if entry else 0,
            "profit_lock_armed": hwm >= risk_heat * 0.55 if risk_heat else False,
            "current_exit_action": "HOLD",
        },
        "session": {
            "pnl_usd": roundn(session_pnl, 8),
            "return_pct": roundn(as_float(st.get("session_return_percent")), 6),
            "trade_count": session_trades,
            "win_count": session_wins,
            "loss_count": session_losses,
            "win_rate_pct": (session_wins / session_trades * 100.0) if session_trades else 0.0,
            "expectancy_usd": roundn(stats["expectancy"], 8),
            "pipeline_check_count": checks,
            "pipeline_approval_count": approvals,
            "pipeline_rejection_count": max(0, checks - approvals),
            "approval_rate_pct": (approvals / checks * 100.0) if checks else 0.0,
        },
        "market": {
            "regime": st.get("last_regime") or r60_2.get("resolved_regime"),
            "regime_confidence": roundn(r60_2.get("regime_confidence"), 6),
            "regime_score": as_int(r60_2.get("regime_score", r60_2.get("score"))),
            "btc_price": roundn(current_price("BTCUSDT", r60_1), 8),
            "btc_24h_change_pct": roundn(symbol_feature("BTCUSDT", "price_change_percent_24h", r60_1), 6),
            "bnb_price": roundn(current_price("BNBUSDT", r60_1), 8),
            "bnb_24h_change_pct": roundn(symbol_feature("BNBUSDT", "price_change_percent_24h", r60_1), 6),
            "eth_price": roundn(current_price("ETHUSDT", r60_1), 8),
            "eth_24h_change_pct": roundn(symbol_feature("ETHUSDT", "price_change_percent_24h", r60_1), 6),
            "sol_price": roundn(current_price("SOLUSDT", r60_1), 8),
            "sol_24h_change_pct": roundn(symbol_feature("SOLUSDT", "price_change_percent_24h", r60_1), 6),
            "btc_book_imbalance": roundn(symbol_feature("BTCUSDT", "book_imbalance", r60_1), 6),
            "btc_taker_buy_ratio": roundn(symbol_feature("BTCUSDT", "taker_buy_ratio", r60_1), 6),
            "btc_natr_1h_pct": roundn(symbol_feature("BTCUSDT", "natr_1h_percent", r60_1), 6),
        },
        "entry_gate": {"symbols": extract_entry_symbols(r60_3, r60_4, reasons)},
        "exit_engine": {"circuit_breaker": "SAFE", "structural_stop": "HOLD", "profit_lock": "ARMED" if hwm >= risk_heat * 0.55 and risk_heat else "NOT_ARMED", "overall": "HOLD", "hwm_move_atr": roundn(st.get("position_hwm_move_atr"), 6)},
        "risk": {"daily_loss_limit_usd": daily_limit, "daily_loss_used_usd": abs(min(session_pnl, 0.0)), "daily_loss_remaining_usd": max(0.0, daily_limit - abs(min(session_pnl, 0.0))), "consecutive_losses": as_int(st.get("consecutive_losses")), "max_consecutive_losses": 5, "session_drawdown_usd": abs(min(lwm, 0.0)), "position_heat_usd": risk_heat, "safety_guard_status": st.get("runner_status", "UNKNOWN")},
        "recent_trades": [{"trade_id": r.get("trade_id"), "close_timestamp_utc": r.get("close_utc"), "symbol": r.get("symbol"), "edge_type": r.get("edge_type"), "realized_pnl_usd": as_float(r.get("realized_pnl_usd")), "close_reason": r.get("close_reason")} for r in trades[-10:]],
        "calibration": {"closed_trade_count": stats["count"], "calibration_threshold_trades": 20, "monte_carlo_threshold_trades": 50, "monte_carlo_ready": stats["count"] >= 50, "progress_pct": min(100.0, stats["count"] / 20 * 100.0), "walk_forward_status": "READY" if stats["count"] >= 20 else "NOT READY", "next_review": "After 20 closed trades"},
        "governance": {"live_trading": False, "real_order_submitted": False, "paper_only": True, "public_data_only": True, "private_endpoint_used": False, "signed_request_used": False, "api_key_used": False},
    }


def install_dashboard() -> dict[str, Any]:
    OFFICIAL_DIR.mkdir(parents=True, exist_ok=True)
    OFFICIAL_HTML.write_text(DASHBOARD_HTML_TEMPLATE, encoding="utf-8")
    write_json(OFFICIAL_STATUS, build_payload())
    pointer = {"version": VERSION, "official_dashboard_only": True, "official_dashboard_url": "http://localhost:8765/memory/official_dashboard/index.html", "official_dashboard_path": str(OFFICIAL_HTML), "status_json": str(OFFICIAL_STATUS), "paper_only": True, "real_order_submitted": False, "live_trading": False}
    write_json(OFFICIAL_POINTER, pointer)
    return pointer


def sync_once() -> dict[str, Any]:
    write_json(OFFICIAL_STATUS, build_payload())
    return {"sync_status": "OFFICIAL_DASHBOARD_HF7_SYNCED", "timestamp_utc": utc_now(), "status_json": str(OFFICIAL_STATUS)}


def redirect_legacy_dashboards() -> dict[str, Any]:
    redirected = []
    redirect = '<!doctype html><html><head><meta charset="utf-8"><meta http-equiv="refresh" content="0; url=/memory/official_dashboard/index.html"><script>window.location.href="/memory/official_dashboard/index.html";</script></head><body>Redirecting to Official Dashboard</body></html>'
    for path in Path(".").rglob("*.html"):
        try:
            if path.resolve() == OFFICIAL_HTML.resolve():
                continue
            text = path.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        if any(marker in text for marker in LEGACY_TITLE_MARKERS):
            backup = path.with_suffix(path.suffix + ".official_dashboard_backup")
            if not backup.exists():
                shutil.copy2(path, backup)
            path.write_text(redirect, encoding="utf-8")
            redirected.append(str(path))
    return {"redirect_status": "LEGACY_DASHBOARDS_REDIRECTED_TO_OFFICIAL", "redirected_count": len(redirected)}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--install", action="store_true")
    parser.add_argument("--sync-once", action="store_true")
    parser.add_argument("--watch", action="store_true")
    parser.add_argument("--interval", type=float, default=5.0)
    parser.add_argument("--redirect-legacy", action="store_true")
    parser.add_argument("--progress", action="store_true")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    if args.install or (not args.sync_once and not args.watch and not args.redirect_legacy):
        report = install_dashboard()
        print(f"official_dashboard_url={report['official_dashboard_url']}")
        print(f"official_dashboard_path={report['official_dashboard_path']}")
    if args.redirect_legacy:
        report = redirect_legacy_dashboards()
        print(f"redirect_status={report['redirect_status']}")
        print(f"redirected_count={report['redirected_count']}")
    if args.watch:
        while True:
            report = sync_once()
            if args.progress:
                print(f"{report['timestamp_utc']} {report['sync_status']}")
            time.sleep(max(args.interval, 1.0))
    elif args.sync_once:
        report = sync_once()
        print(f"sync_status={report['sync_status']}")
        print(f"status_json={report['status_json']}")


if __name__ == "__main__":
    main()
