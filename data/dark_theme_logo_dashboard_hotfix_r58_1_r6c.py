from __future__ import annotations
import argparse, csv, html, json, shutil
from pathlib import Path
from datetime import datetime, timezone

DEFAULT_ROOT = Path('memory') / 'auto_edge_discovery_engine_r56' / 'r58_1_dashboard_latest'
DEFAULT_LOGO_SOURCE = Path('/mnt/data/ghostwriter_images/context/d1a206b6-b9bc-50eb-b760-4e80d43fb745.png')


def read_json(path: Path) -> dict:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding='utf-8'))


def read_csv(path: Path, limit: int | None = None) -> list[dict]:
    if not path.exists():
        return []
    with path.open('r', encoding='utf-8', newline='') as f:
        rows = list(csv.DictReader(f))
    return rows[-limit:] if limit is not None else rows


def find(root: Path, filename: str) -> Path | None:
    p = root / filename
    return p if p.exists() else None


def stat_card(title: str, value: str, sub: str) -> str:
    return f'''<div class="card"><div class="label">{html.escape(title)}</div><div class="value">{html.escape(value)}</div><div class="sub">{html.escape(sub)}</div></div>'''


def table_section(title: str, rows: list[dict], max_rows: int = 12) -> str:
    if not rows:
        return f'<section class="panel"><h3>{html.escape(title)}</h3><div class="muted">No data</div></section>'
    headers = list(rows[0].keys())
    rows = rows[-max_rows:]
    out = [f'<section class="panel"><h3>{html.escape(title)}</h3><div class="table-wrap"><table><thead><tr>']
    out += [f'<th>{html.escape(h)}</th>' for h in headers]
    out.append('</tr></thead><tbody>')
    for r in rows:
        out.append('<tr>')
        for h in headers:
            out.append(f'<td>{html.escape(str(r.get(h, "")))}</td>')
        out.append('</tr>')
    out.append('</tbody></table></div></section>')
    return ''.join(out)


def polyline(rows: list[dict], key: str = 'total_public_price_pnl_usd') -> str:
    vals = []
    for r in rows:
        try:
            vals.append(float(r.get(key, 0) or 0))
        except Exception:
            vals.append(0.0)
    if not vals:
        vals = [0.0]
    mn, mx = min(vals), max(vals)
    span = (mx - mn) or 1.0
    width, height, pad = 900, 240, 16
    pts = []
    for i, v in enumerate(vals):
        x = pad + (width - 2 * pad) * (i / max(1, len(vals)-1))
        y = height - pad - (height - 2*pad) * ((v - mn) / span)
        pts.append(f'{x:.2f},{y:.2f}')
    return ' '.join(pts)


def render(root: Path, output: Path, logo_source: Path | None = None) -> Path:
    rt = read_json(root / 'latest_runtime_status.json')
    hb = read_json(root / 'latest_supervised_heartbeat.json')
    pnl_rows = read_csv(root / 'r58_1_r6_portfolio_pnl_timeseries.csv', 180)
    open_rows = read_csv(root / 'r58_1_r6_open_observations.csv', 10)
    rej_rows = read_csv(root / 'r58_1_r6_regime_gate_rejections.csv', 10)
    edge_rows = read_csv(root / 'r58_1_r6_edge_breakdown.csv', 20)
    symbol_rows = read_csv(root / 'r58_1_r6_symbol_breakdown.csv', 20)

    logo_name = ''
    if logo_source and logo_source.exists():
        logo_name = 'alsultan_trading_logo.png'
        shutil.copyfile(logo_source, output.parent / logo_name)

    updated = rt.get('last_heartbeat_utc') or hb.get('timestamp_utc') or datetime.now(timezone.utc).isoformat()
    regime = rt.get('selected_regime_v2', 'UNKNOWN')
    cards = ''.join([
        stat_card('Closed Observations', str(rt.get('closed_observation_count', 0)), 'closed during runtime'),
        stat_card('Open Observations', str(rt.get('open_observation_count', 0)), 'current open'),
        stat_card('Win Rate', f"{rt.get('win_rate_percent', 0)}%", 'closed observations'),
        stat_card('Paper PnL', f"${rt.get('total_public_price_pnl_usd', 0)}", 'public price only'),
        stat_card('Net R', str(rt.get('net_r_total', 0)), 'risk unit based'),
        stat_card('Regime Gate', str(rt.get('regime_gate_v2_status', 'UNKNOWN')), 'blocks invalid directions'),
        stat_card('Blocked Shorts', str(rt.get('blocked_short_observation_count', rt.get('regime_gate_rejection_count', 0))), 'not opened'),
        stat_card('Heartbeat', str(hb.get('runner_status', rt.get('r58_1_r6_runtime_status', 'UNKNOWN'))), 'supervised'),
    ])
    lock_rows = {
        'paper_only': rt.get('paper_only'),
        'public_data_only': rt.get('public_data_only'),
        'private_endpoint_used': rt.get('private_endpoint_used'),
        'signed_request_used': rt.get('signed_request_used'),
        'order_endpoint_used': rt.get('order_endpoint_used'),
        'real_order_submitted': rt.get('real_order_submitted'),
        'live_trading': rt.get('live_trading'),
    }
    lock_html = ''.join(f'<tr><td>{html.escape(k)}</td><td>{html.escape(str(v))}</td></tr>' for k, v in lock_rows.items())
    logo_html = f'<img src="{logo_name}" class="logo" alt="Al Sultan Trading logo">' if logo_name else ''

    page = f'''<!doctype html>
<html><head><meta charset="utf-8"><meta http-equiv="refresh" content="10"><title>AlSultanBot r58.1-r6 Dashboard</title>
<style>
:root{{--bg:#07111d;--panel:#0d1a2a;--panel2:#0f2033;--border:#16324d;--text:#eaf4ff;--muted:#9bb3cb;--accent:#13d46f;--line:#10c8ff;--title:#ffffff;}}
*{{box-sizing:border-box}} body{{margin:0;background:radial-gradient(circle at top left,#0b1627 0%,#07111d 55%,#040b14 100%);color:var(--text);font-family:Arial,Helvetica,sans-serif}}
.page{{padding:28px 28px 50px}}
.header{{display:flex;align-items:flex-start;gap:22px;margin-bottom:18px}}
.logo{{width:310px;max-width:34vw;height:auto;border-radius:8px;background:#fff;padding:6px;box-shadow:0 8px 20px rgba(0,0,0,.35)}}
.header-copy{{flex:1;min-width:0}}
h1{{margin:0 0 10px;font-size:34px;line-height:1.15;color:var(--title)}} .subtitle{{color:var(--muted);font-size:20px}}
.grid{{display:grid;grid-template-columns:repeat(4,minmax(220px,1fr));gap:18px;margin:26px 0 22px}}
.card,.panel{{background:linear-gradient(180deg,var(--panel2),var(--panel));border:1px solid var(--border);border-radius:18px;box-shadow:0 8px 24px rgba(0,0,0,.25)}}
.card{{padding:20px 22px;min-height:120px}}
.label{{font-size:14px;color:var(--muted);margin-bottom:10px}} .value{{font-size:30px;font-weight:800;color:var(--title);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}} .sub{{font-size:13px;color:#89a3bd;margin-top:10px}}
.section-title{{font-size:18px;font-weight:800;margin:18px 0 12px;color:var(--title)}}
.panel{{padding:18px 20px;margin-bottom:20px}} .panel h3{{margin:0 0 12px;font-size:18px}}
.two{{display:grid;grid-template-columns:1.2fr .8fr;gap:20px}} .table-wrap{{overflow:auto}}
table{{width:100%;border-collapse:collapse}} th,td{{padding:10px 12px;border-bottom:1px solid #18324d;text-align:left;font-size:13px;white-space:nowrap}} th{{background:#0b1522;color:#7fdcff;position:sticky;top:0}} td{{color:#dbe8f6}}
svg{{width:100%;height:240px;border-radius:14px;background:linear-gradient(180deg,#09111c,#07111a);border:1px solid var(--border)}} .poly{{fill:none;stroke:var(--line);stroke-width:3}}
.muted{{color:var(--muted);font-size:14px}}
@media (max-width:1250px){{.grid{{grid-template-columns:repeat(2,minmax(220px,1fr))}} .two{{grid-template-columns:1fr}} .header{{flex-direction:column}} .logo{{max-width:420px;width:100%}}}}
@media (max-width:760px){{.grid{{grid-template-columns:1fr}} h1{{font-size:28px}} .subtitle{{font-size:16px}}}}
</style></head><body><div class="page">
<div class="header">{logo_html}<div class="header-copy"><h1>AlSultanBot r58.1-r6 — Regime-Gated Legacy Observation Runner</h1><div class="subtitle">Updated: {html.escape(str(updated))} · Regime: <strong>{html.escape(str(regime))}</strong></div></div></div>
<div class="grid">{cards}</div>
<div class="section-title">Recent Net-R / PnL Curve</div>
<section class="panel"><svg viewBox="0 0 900 240" preserveAspectRatio="none"><polyline class="poly" points="{polyline(pnl_rows)}"></polyline></svg></section>
<div class="two"><div>
<div class="section-title">Edge Breakdown</div>{table_section('Edge Breakdown', edge_rows, 20)}
<div class="section-title">Symbol Breakdown</div>{table_section('Symbol Breakdown', symbol_rows, 20)}
</div><div>
<div class="section-title">Execution Locks</div><section class="panel"><div class="table-wrap"><table><thead><tr><th>lock</th><th>value</th></tr></thead><tbody>{lock_html}</tbody></table></div></section>
<div class="section-title">Latest Open Observations</div>{table_section('Open Observations', open_rows, 10)}
<div class="section-title">Regime Gate Rejections</div>{table_section('Regime Gate Rejections', rej_rows, 10)}
</div></div>
</div></body></html>'''
    output.write_text(page, encoding='utf-8')
    return output


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--root', type=Path, default=DEFAULT_ROOT)
    ap.add_argument('--output', type=Path, default=DEFAULT_ROOT / 'dashboard_snapshot.html')
    ap.add_argument('--logo-source', type=Path, default=DEFAULT_LOGO_SOURCE)
    args = ap.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    render(args.root, args.output, args.logo_source)
    print('r58_1_r6c_status=R58_1_R6C_DARK_THEME_LOGO_DASHBOARD_HOTFIX_COMPLETED')
    print(f'root={args.root}')
    print(f'output={args.output}')
    print(f'logo_source={args.logo_source}')
    return 0

if __name__ == '__main__':
    raise SystemExit(main())
