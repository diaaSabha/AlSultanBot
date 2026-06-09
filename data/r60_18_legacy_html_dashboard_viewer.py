from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

VERSION = "0.45.7.60-r60.18-hf1"
STEP_NAME = "r60.18 Legacy-Style HTML Live Dashboard Viewer"

R60_ROOT = Path("memory/institutional_runner_v2")
DASHBOARD_DIR = R60_ROOT / "r60_18_dashboard_latest"
HTML_PATH = DASHBOARD_DIR / "index.html"
STATUS_PATH = DASHBOARD_DIR / "latest_runtime_status.json"
FALLBACK_STATUS_PATH = R60_ROOT / "r60_18_latest_runtime_status.json"
SOURCE_OF_TRUTH_PATH = DASHBOARD_DIR / "dashboard_viewer_source_of_truth.json"

HTML_TEMPLATE = '''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta http-equiv="Cache-Control" content="no-store" />
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Al Sultan Trading - r60.18 Virtual Paper Dashboard</title>
<style>
:root{--bg:#061421;--panel:#0c2034;--border:#183e63;--cyan:#64f5ff;--green:#20ff8a;--yellow:#ffd85a;--red:#ff5571;--text:#f3f7ff;--muted:#9ec8ef}
*{box-sizing:border-box}
body{margin:0;background:radial-gradient(circle at top left,#102b44 0,#061421 38%,#03101c 100%);color:var(--text);font-family:Inter,Segoe UI,Roboto,Arial,sans-serif}
.wrap{padding:18px 22px 28px}
.hero{display:flex;align-items:center;gap:24px;border:1px solid var(--border);border-radius:16px;background:rgba(5,16,28,.84);padding:18px;box-shadow:0 0 0 1px rgba(100,245,255,.04),0 12px 40px rgba(0,0,0,.32)}
.logo{width:520px;max-width:34vw;height:132px;background:#fff;color:#111;border-radius:10px;display:flex;align-items:center;justify-content:center;position:relative;border:5px solid #111;box-shadow:0 0 0 5px #f7f7f7 inset}
.logo .big{font-size:34px;font-weight:900;letter-spacing:6px}.logo .small{position:absolute;bottom:22px;font-size:13px;letter-spacing:8px;color:#555}.logo .line{position:absolute;left:20px;right:20px;bottom:16px;border-bottom:4px solid #12c978}.logo .chart{position:absolute;right:26px;bottom:17px;color:#12c978;font-weight:900;font-size:38px;transform:rotate(-4deg)}
.hero h1{font-size:32px;margin:0 0 10px;font-weight:900}.subtitle{color:var(--muted);font-size:15px;margin-bottom:12px}.badges{display:flex;gap:10px;flex-wrap:wrap}.badge{border:1px solid var(--border);border-radius:999px;color:var(--cyan);padding:7px 12px;font-size:12px;font-weight:800;background:#071929}
.grid{display:grid;grid-template-columns:repeat(4,minmax(180px,1fr));gap:14px;margin-top:18px}.card{min-height:100px;background:linear-gradient(180deg,rgba(14,36,59,.94),rgba(9,28,47,.94));border:1px solid var(--border);border-radius:14px;padding:18px}.label{color:#9cc7f5;text-transform:uppercase;letter-spacing:1.7px;font-weight:900;font-size:12px;margin-bottom:16px}.value{font-size:31px;line-height:1;font-weight:950;text-shadow:0 2px 0 rgba(0,0,0,.4);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.green{color:var(--green)}.cyan{color:var(--cyan)}.yellow{color:var(--yellow)}.red{color:var(--red)}
.audit{margin-top:14px;border:1px solid var(--border);border-radius:14px;background:rgba(5,16,28,.86);padding:16px}.audit h2{font-size:19px;margin:0 0 14px}.tablebox{max-height:310px;overflow:auto;padding-right:4px}table{border-collapse:collapse;width:100%;font-size:12px}td{padding:9px 8px;border-bottom:1px solid rgba(80,140,190,.25)}td:first-child{color:var(--cyan);font-weight:900;text-transform:uppercase}td:last-child{font-weight:800;text-align:left;color:#fff}.footer{color:#7da8ce;font-size:12px;margin-top:14px;display:flex;justify-content:space-between;gap:16px}.pulse{display:inline-block;width:8px;height:8px;border-radius:50%;background:var(--green);box-shadow:0 0 18px var(--green);margin-right:8px}
@media(max-width:1100px){.grid{grid-template-columns:repeat(2,1fr)}.hero{align-items:flex-start;flex-direction:column}.logo{max-width:100%;width:100%}}
</style>
</head>
<body>
<div class="wrap">
<section class="hero"><div class="logo"><div class="big">AL SULTAN TRADING</div><div class="small">WHERE PRECISION MEETS INTELLIGENCE</div><div class="line"></div><div class="chart">⌁↗</div></div><div><h1>r60.18 Virtual Paper Dashboard</h1><div class="subtitle">24H Virtual 10000 - Strict vs Observation Attribution. UI only. No runner restart required.</div><div class="badges"><span class="badge">Virtual: 10000</span><span class="badge">Strict vs Observation</span><span class="badge">No Real Orders</span><span class="badge">Public Data Only</span><span class="badge">Auto Refresh: <span id="refreshSeconds">3</span>s</span></div></div></section>
<section class="grid">
<div class="card"><div class="label">Session Trades</div><div class="value" id="session_trade_count">-</div></div><div class="card"><div class="label">Win Rate</div><div class="value green" id="win_rate">-</div></div><div class="card"><div class="label">Session PnL</div><div class="value" id="session_pnl_usd">-</div></div><div class="card"><div class="label">Return %</div><div class="value green" id="session_return_percent">-</div></div>
<div class="card"><div class="label">Runner Status</div><div class="value cyan" id="runner_status">-</div></div><div class="card"><div class="label">Last Regime</div><div class="value cyan" id="last_regime">-</div></div><div class="card"><div class="label">Entry Mode</div><div class="value yellow" id="position_entry_mode">-</div></div><div class="card"><div class="label">Position Open</div><div class="value" id="position_open">-</div></div>
<div class="card"><div class="label">Strict Checks</div><div class="value" id="strict_pipeline_check_count">-</div></div><div class="card"><div class="label">Strict Approvals</div><div class="value green" id="strict_pipeline_approval_count">-</div></div><div class="card"><div class="label">Observation Entries</div><div class="value yellow" id="observation_entry_count">-</div></div><div class="card"><div class="label">Blocked to Observed</div><div class="value yellow" id="blocked_strict_observation_entry_count">-</div></div>
<div class="card"><div class="label">Symbol</div><div class="value cyan" id="position_symbol">-</div></div><div class="card"><div class="label">Edge Type</div><div class="value cyan" id="position_edge_type">-</div></div><div class="card"><div class="label">Allocation</div><div class="value" id="position_allocation_usd">-</div></div><div class="card"><div class="label">HWM / LWM PnL</div><div class="value" id="hwm_lwm">-</div></div>
</section>
<section class="audit"><h2>Strict vs Observation Evidence</h2><div class="tablebox"><table><tbody id="auditRows"></tbody></table></div></section>
<div class="footer"><div><span class="pulse"></span><span id="heartbeat">waiting</span></div><div>source: latest_runtime_status.json</div></div>
</div>
<script>
const REFRESH_SECONDS=3;document.getElementById("refreshSeconds").textContent=REFRESH_SECONDS;
function fmt(v,s="",d=2){if(v===null||v===undefined||v==="")return "-";if(typeof v==="number")return v.toFixed(d)+s;return String(v)}
function cls(el,v){el.classList.remove("green","red","yellow","cyan");const n=Number(v||0);if(n>0)el.classList.add("green");else if(n<0)el.classList.add("red");else el.classList.add("cyan")}
function setText(id,val,s="",d=2){const el=document.getElementById(id);if(el)el.textContent=fmt(val,s,d)}
function setPnl(id,val,s="",d=2){const el=document.getElementById(id);if(!el)return;el.textContent=fmt(val,s,d);cls(el,val)}
function safe(v){return(v===null||v===undefined||v==="")?"-":v}
async function refresh(){
 try{
  const res=await fetch("latest_runtime_status.json?ts="+Date.now(),{cache:"no-store"}); if(!res.ok) throw new Error("status "+res.status);
  const d=await res.json();
  setText("session_trade_count",d.session_trade_count,"",0); setText("win_rate",Number(d.win_rate||0)*100,"%",1); setPnl("session_pnl_usd",d.session_pnl_usd,"",3); setPnl("session_return_percent",d.session_return_percent,"%",4);
  setText("runner_status",d.runner_status); setText("last_regime",d.last_regime); setText("position_entry_mode",d.position_entry_mode); setText("position_open",d.position_open);
  setText("strict_pipeline_check_count",d.strict_pipeline_check_count,"",0); setText("strict_pipeline_approval_count",d.strict_pipeline_approval_count,"",0); setText("observation_entry_count",d.observation_entry_count,"",0); setText("blocked_strict_observation_entry_count",d.blocked_strict_observation_entry_count,"",0);
  setText("position_symbol",d.position_symbol); setText("position_edge_type",d.position_edge_type); setText("position_allocation_usd",d.position_allocation_usd,"",2);
  document.getElementById("hwm_lwm").textContent=`${fmt(d.position_hwm_pnl_usd,"",3)} / ${fmt(d.position_lwm_pnl_usd,"",3)}`;
  const rows=[["Dashboard Status",d.dashboard_status],["Virtual Capital",d.virtual_capital_usd],["Run Started",d.run_started_utc],["Run Deadline",d.run_deadline_utc],["Last Pipeline Check",d.last_pipeline_check_utc],["Last Rejection Reasons",d.last_rejection_reasons],["Last Observation Candidate",d.last_observation_candidate],["Strict Approved At Entry",d.position_strict_approved_at_entry],["Position Direction",d.position_direction],["Position Entry Price",d.position_entry_price],["Position Risk Heat",d.position_risk_heat_usd],["Daily Loss Limit",d.daily_loss_limit_usd],["Consecutive Losses",d.consecutive_losses],["Paper Only",d.paper_only],["Public Data Only",d.public_data_only],["Private Endpoint Used",d.private_endpoint_used],["Signed Request Used",d.signed_request_used],["Order Endpoint Used",d.order_endpoint_used],["Real Order Submitted",d.real_order_submitted],["Live Trading",d.live_trading]];
  document.getElementById("auditRows").innerHTML=rows.map(([k,v])=>`<tr><td>${k}</td><td>${safe(v)}</td></tr>`).join("");
  document.getElementById("heartbeat").textContent="last update: "+new Date().toLocaleTimeString();
 }catch(e){document.getElementById("heartbeat").textContent="waiting for latest_runtime_status.json - "+e.message}
}
refresh();setInterval(refresh,REFRESH_SECONDS*1000);
</script>
</body></html>'''


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")


def install_dashboard(overwrite: bool = True) -> dict[str, Any]:
    DASHBOARD_DIR.mkdir(parents=True, exist_ok=True)
    if HTML_PATH.exists() and not overwrite:
        status = "R60_18_HTML_DASHBOARD_ALREADY_EXISTS"
    else:
        HTML_PATH.write_text(HTML_TEMPLATE, encoding="utf-8")
        status = "R60_18_HTML_DASHBOARD_INSTALLED"

    if not STATUS_PATH.exists() and FALLBACK_STATUS_PATH.exists():
        STATUS_PATH.write_text(FALLBACK_STATUS_PATH.read_text(encoding="utf-8"), encoding="utf-8")

    report = {
        "dashboard_viewer_status": status,
        "version": VERSION,
        "step_name": STEP_NAME,
        "html_path": str(HTML_PATH),
        "status_path": str(STATUS_PATH),
        "open_url": "http://localhost:8765/memory/institutional_runner_v2/r60_18_dashboard_latest/index.html",
        "server_command": "python -m http.server 8765",
        "paper_only": True,
        "public_data_only": True,
        "real_order_submitted": False,
        "live_trading": False,
    }
    write_json(SOURCE_OF_TRUTH_PATH, report)
    return report


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--install", action="store_true")
    parser.add_argument("--no-overwrite", action="store_true")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    report = install_dashboard(overwrite=not args.no_overwrite)
    print(f"dashboard_viewer_status={report['dashboard_viewer_status']}")
    print(f"html_path={report['html_path']}")
    print(f"open_url={report['open_url']}")
    print(f"server_command={report['server_command']}")


if __name__ == "__main__":
    main()
