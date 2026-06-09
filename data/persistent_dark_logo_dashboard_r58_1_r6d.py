
from __future__ import annotations

import argparse
import base64
import csv
import html
import json
import time
from datetime import datetime, timezone
from pathlib import Path

DEFAULT_ROOT = Path("memory") / "auto_edge_discovery_engine_r56" / "r58_1_dashboard_latest"
DEFAULT_OUTPUT = DEFAULT_ROOT / "dashboard_dark.html"
DEFAULT_SNAPSHOT_OUTPUT = DEFAULT_ROOT / "dashboard_snapshot.html"
DEFAULT_LOGO = Path(__file__).resolve().parents[1] / "assets" / "alsultan_trading_logo.png"


def read_json(path: Path) -> dict:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def read_csv(path: Path, limit: int | None = None) -> list[dict]:
    if not path.exists():
        return []
    try:
        with path.open("r", encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
    except Exception:
        return []
    return rows[-limit:] if limit is not None else rows


def logo_data_uri(logo_path: Path) -> str:
    if not logo_path.exists():
        return ""
    raw = logo_path.read_bytes()
    encoded = base64.b64encode(raw).decode("ascii")
    return f"data:image/png;base64,{encoded}"


def card(title: str, value: object, sub: str = "") -> str:
    return f"""
    <div class="metric-card">
      <div class="metric-label">{html.escape(str(title))}</div>
      <div class="metric-value">{html.escape(str(value))}</div>
      <div class="metric-sub">{html.escape(str(sub))}</div>
    </div>
    """


def table(title: str, rows: list[dict], max_rows: int = 14) -> str:
    if not rows:
        return f'<section class="panel"><h3>{html.escape(title)}</h3><div class="empty">No data yet</div></section>'
    rows = rows[-max_rows:]
    headers = list(rows[0].keys())
    parts = [f'<section class="panel"><h3>{html.escape(title)}</h3><div class="table-wrap"><table><thead><tr>']
    for h in headers:
        parts.append(f"<th>{html.escape(str(h))}</th>")
    parts.append("</tr></thead><tbody>")
    for r in rows:
        parts.append("<tr>")
        for h in headers:
            val = str(r.get(h, ""))
            cls = ""
            if h.lower() == "direction" and val.upper() == "SHORT":
                cls = ' class="danger"'
            elif h.lower() == "direction" and val.upper() == "LONG":
                cls = ' class="good"'
            elif "rejection" in h.lower():
                cls = ' class="warn"'
            parts.append(f"<td{cls}>{html.escape(val)}</td>")
        parts.append("</tr>")
    parts.append("</tbody></table></div></section>")
    return "".join(parts)


def curve_points(rows: list[dict], key: str = "total_public_price_pnl_usd") -> str:
    vals: list[float] = []
    for r in rows:
        try:
            vals.append(float(r.get(key, 0) or 0))
        except Exception:
            vals.append(0.0)
    if not vals:
        vals = [0.0]
    mn, mx = min(vals), max(vals)
    span = (mx - mn) or 1.0
    w, h, pad = 1000, 260, 18
    pts = []
    for i, v in enumerate(vals):
        x = pad + (w - 2 * pad) * (i / max(1, len(vals) - 1))
        y = h - pad - (h - 2 * pad) * ((v - mn) / span)
        pts.append(f"{x:.2f},{y:.2f}")
    return " ".join(pts)


def render(root: Path, output: Path, logo_path: Path, mirror_snapshot: bool = False) -> None:
    rt = read_json(root / "latest_runtime_status.json")
    hb = read_json(root / "latest_supervised_heartbeat.json")

    pnl_rows = read_csv(root / "r58_1_r6_portfolio_pnl_timeseries.csv", 220)
    open_rows = read_csv(root / "r58_1_r6_open_observations.csv", 12)
    rej_rows = read_csv(root / "r58_1_r6_regime_gate_rejections.csv", 12)
    edge_rows = read_csv(root / "r58_1_r6_edge_breakdown.csv", 20)
    symbol_rows = read_csv(root / "r58_1_r6_symbol_breakdown.csv", 20)

    updated = rt.get("last_heartbeat_utc") or hb.get("timestamp_utc") or datetime.now(timezone.utc).isoformat()
    regime = rt.get("selected_regime_v2", "UNKNOWN")
    runner_status = hb.get("runner_status") or rt.get("r58_1_r6_runtime_status", "UNKNOWN")
    logo_uri = logo_data_uri(logo_path)

    cards = "".join([
        card("Closed Observations", rt.get("closed_observation_count", 0), "closed during runtime"),
        card("Open Observations", rt.get("open_observation_count", 0), "current open"),
        card("Win Rate", f'{rt.get("win_rate_percent", 0)}%', "closed observations"),
        card("Paper PnL", f'${rt.get("total_public_price_pnl_usd", 0)}', "public price only"),
        card("Net R", rt.get("net_r_total", 0), "risk unit based"),
        card("Regime Gate", rt.get("regime_gate_v2_status", "UNKNOWN"), "direction filter"),
        card("Blocked Shorts", rt.get("blocked_short_observation_count", rt.get("regime_gate_rejection_count", 0)), "not opened"),
        card("Heartbeat", runner_status, "supervised"),
    ])

    lock_rows = {
        "paper_only": rt.get("paper_only"),
        "public_data_only": rt.get("public_data_only"),
        "private_endpoint_used": rt.get("private_endpoint_used"),
        "signed_request_used": rt.get("signed_request_used"),
        "order_endpoint_used": rt.get("order_endpoint_used"),
        "real_order_submitted": rt.get("real_order_submitted"),
        "live_trading": rt.get("live_trading"),
    }
    lock_html = "".join(
        f"<tr><td>{html.escape(k)}</td><td>{html.escape(str(v))}</td></tr>"
        for k, v in lock_rows.items()
    )

    logo_html = f'<img class="logo" src="{logo_uri}" alt="Al Sultan Trading Logo">' if logo_uri else ""

    doc = f"""<!doctype html>
<html>
<head>
<meta charset="utf-8">
<meta http-equiv="refresh" content="10">
<title>AlSultanBot r58.1-r6 Dark Dashboard</title>
<style>
:root {{
  --bg0:#050a12;
  --bg1:#07111f;
  --bg2:#0b1829;
  --card:#0e1e32;
  --card2:#0a1727;
  --border:#173755;
  --text:#eef7ff;
  --muted:#9eb7cf;
  --accent:#00bd6f;
  --cyan:#15d6ff;
  --danger:#ff667a;
  --warn:#ffd166;
}}
* {{ box-sizing:border-box; }}
html, body {{
  margin:0;
  min-height:100%;
  background: var(--bg0) !important;
  color:var(--text) !important;
  font-family: Arial, Helvetica, sans-serif;
}}
body {{
  background:
    radial-gradient(circle at 12% 0%, rgba(0,189,111,.18), transparent 28%),
    radial-gradient(circle at 88% 12%, rgba(21,214,255,.10), transparent 32%),
    linear-gradient(180deg, var(--bg1), var(--bg0) 58%, #03070d) !important;
}}
.page {{
  padding:24px 28px 48px;
}}
.header {{
  display:flex;
  align-items:center;
  gap:22px;
  margin-bottom:22px;
}}
.logo {{
  width:300px;
  max-width:31vw;
  height:auto;
  background:#ffffff;
  border:1px solid #111;
  border-radius:10px;
  padding:7px;
  box-shadow:0 16px 34px rgba(0,0,0,.42);
}}
.title-box {{
  min-width:0;
}}
h1 {{
  margin:0 0 8px;
  font-size:36px;
  line-height:1.12;
  color:#ffffff !important;
  letter-spacing:.5px;
}}
.subtitle {{
  color:var(--muted);
  font-size:18px;
}}
.regime {{
  color:var(--accent);
  font-weight:800;
}}
.grid {{
  display:grid;
  grid-template-columns:repeat(4,minmax(220px,1fr));
  gap:16px;
  margin:20px 0 22px;
}}
.metric-card, .panel {{
  background:linear-gradient(180deg, var(--card), var(--card2)) !important;
  border:1px solid var(--border);
  border-radius:18px;
  box-shadow:0 12px 28px rgba(0,0,0,.30);
}}
.metric-card {{
  padding:18px 20px;
  min-height:112px;
}}
.metric-label {{
  color:var(--muted);
  font-size:14px;
  margin-bottom:10px;
}}
.metric-value {{
  color:#ffffff;
  font-size:29px;
  font-weight:900;
  white-space:nowrap;
  overflow:hidden;
  text-overflow:ellipsis;
}}
.metric-sub {{
  color:#87a4bf;
  font-size:13px;
  margin-top:9px;
}}
.section-title {{
  color:#ffffff;
  margin:18px 0 12px;
  font-size:20px;
  font-weight:900;
}}
.panel {{
  padding:18px 20px;
  margin-bottom:18px;
}}
.panel h3 {{
  margin:0 0 12px;
  font-size:18px;
  color:#ffffff;
}}
svg {{
  width:100%;
  height:260px;
  border-radius:14px;
  background:linear-gradient(180deg,#06101d,#030910);
  border:1px solid var(--border);
}}
.poly {{
  fill:none;
  stroke:var(--cyan);
  stroke-width:3.2;
  filter:drop-shadow(0 0 4px rgba(21,214,255,.65));
}}
.two {{
  display:grid;
  grid-template-columns:1.18fr .82fr;
  gap:20px;
}}
.table-wrap {{
  overflow:auto;
}}
table {{
  width:100%;
  border-collapse:collapse;
}}
th, td {{
  padding:10px 12px;
  border-bottom:1px solid #17324e;
  text-align:left;
  white-space:nowrap;
  font-size:13px;
}}
th {{
  background:#07111f;
  color:#76dcff;
  position:sticky;
  top:0;
}}
td {{
  color:#dceeff;
}}
.good {{ color:#35e18a !important; font-weight:800; }}
.danger {{ color:var(--danger) !important; font-weight:900; }}
.warn {{ color:var(--warn) !important; }}
.empty {{
  color:var(--muted);
  font-size:14px;
}}
.footer-note {{
  color:#6f8aa3;
  font-size:12px;
  margin-top:14px;
}}
@media (max-width: 1250px) {{
  .grid {{ grid-template-columns:repeat(2,minmax(220px,1fr)); }}
  .two {{ grid-template-columns:1fr; }}
  .header {{ align-items:flex-start; flex-direction:column; }}
  .logo {{ width:420px; max-width:100%; }}
}}
@media (max-width: 720px) {{
  .grid {{ grid-template-columns:1fr; }}
  h1 {{ font-size:28px; }}
}}
</style>
</head>
<body>
<div class="page">
  <div class="header">
    {logo_html}
    <div class="title-box">
      <h1>AlSultanBot r58.1-r6 — Regime-Gated Legacy Observation Runner</h1>
      <div class="subtitle">Updated: {html.escape(str(updated))} · Regime: <span class="regime">{html.escape(str(regime))}</span></div>
    </div>
  </div>

  <div class="grid">{cards}</div>

  <div class="section-title">Recent Net-R / PnL Curve</div>
  <section class="panel">
    <svg viewBox="0 0 1000 260" preserveAspectRatio="none">
      <polyline class="poly" points="{curve_points(pnl_rows)}"></polyline>
    </svg>
    <div class="footer-note">Source: r58.1-r6 portfolio timeseries · local files only</div>
  </section>

  <div class="two">
    <div>
      <div class="section-title">Edge Breakdown</div>
      {table("Edge Breakdown", edge_rows, 20)}

      <div class="section-title">Symbol Breakdown</div>
      {table("Symbol Breakdown", symbol_rows, 20)}
    </div>
    <div>
      <div class="section-title">Execution Locks</div>
      <section class="panel">
        <div class="table-wrap">
          <table><thead><tr><th>lock</th><th>value</th></tr></thead><tbody>{lock_html}</tbody></table>
        </div>
      </section>

      <div class="section-title">Latest Open Observations</div>
      {table("Open Observations", open_rows, 10)}

      <div class="section-title">Regime Gate Rejections</div>
      {table("Regime Gate Rejections", rej_rows, 10)}
    </div>
  </div>
</div>
</body>
</html>"""
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(doc, encoding="utf-8")
    if mirror_snapshot and output != DEFAULT_SNAPSHOT_OUTPUT:
        DEFAULT_SNAPSHOT_OUTPUT.write_text(doc, encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--logo", type=Path, default=DEFAULT_LOGO)
    parser.add_argument("--also-write-snapshot", action="store_true")
    parser.add_argument("--watch", action="store_true")
    parser.add_argument("--interval-seconds", type=float, default=5.0)
    args = parser.parse_args()

    while True:
        render(args.root, args.output, args.logo, mirror_snapshot=args.also_write_snapshot)
        print("r58_1_r6d_status=R58_1_R6D_PERSISTENT_DARK_LOGO_DASHBOARD_RENDERED")
        print(f"output={args.output}")
        print(f"snapshot_mirror={args.also_write_snapshot}")
        if not args.watch:
            return 0
        time.sleep(args.interval_seconds)


if __name__ == "__main__":
    raise SystemExit(main())
