from __future__ import annotations
import argparse, csv, html, json, os
from pathlib import Path
from datetime import datetime, timezone

DEFAULT_ROOT = Path('memory') / 'auto_edge_discovery_engine_r56' / 'r58_1_dashboard_latest'


def read_json(path: Path) -> dict:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding='utf-8'))


def read_csv_rows(path: Path, limit: int | None = None) -> list[dict]:
    if not path.exists():
        return []
    with path.open('r', encoding='utf-8', newline='') as f:
        rows = list(csv.DictReader(f))
    if limit is not None:
        return rows[-limit:]
    return rows


def find_file(root: Path, names: list[str]) -> Path | None:
    for name in names:
        p = root / name
        if p.exists():
            return p
    return None


def make_table(rows: list[dict], title: str, max_rows: int = 20) -> str:
    if not rows:
        return f'<section class="panel"><h3>{html.escape(title)}</h3><div class="muted">No data</div></section>'
    rows = rows[-max_rows:]
    headers = list(rows[0].keys())
    out = [f'<section class="panel"><h3>{html.escape(title)}</h3><div class="table-wrap"><table><thead><tr>']
    for h in headers:
        out.append(f'<th>{html.escape(h)}</th>')
    out.append('</tr></thead><tbody>')
    for r in rows:
        out.append('<tr>')
        for h in headers:
            out.append(f'<td>{html.escape(str(r.get(h, "")))}</td>')
        out.append('</tr>')
    out.append('</tbody></table></div></section>')
    return ''.join(out)


def points_from_timeseries(rows: list[dict], key: str) -> str:
    vals = []
    for r in rows:
        try:
            vals.append(float(r.get(key, 0) or 0))
        except Exception:
            vals.append(0.0)
    if not vals:
        vals = [0.0]
    mn, mx = min(vals), max(vals)
    rng = (mx - mn) or 1.0
    coords = []
    width, height, pad = 900, 220, 14
    for i, v in enumerate(vals):
        x = pad + (width - 2 * pad) * (i / max(len(vals) - 1, 1))
        y = height - pad - (height - 2 * pad) * ((v - mn) / rng)
        coords.append(f"{x:.2f},{y:.2f}")
    return ' '.join(coords)


def stat_card(title: str, value: str, sub: str = '') -> str:
    return f'''<div class="card"><div class="card-title">{html.escape(title)}</div><div class="card-value">{html.escape(value)}</div><div class="card-sub">{html.escape(sub)}</div></div>'''


def render(root: Path, output: Path) -> None:
    rt = read_json(root / 'latest_runtime_status.json')
    hb = read_json(root / 'latest_supervised_heartbeat.json')
    open_p = find_file(root, ['r58_1_r6_open_observations.csv'])
    rej_p = find_file(root, ['r58_1_r6_regime_gate_rejections.csv'])
    pnl_p = find_file(root, ['r58_1_r6_portfolio_pnl_timeseries.csv'])
    edge_p = find_file(root, ['r58_1_r6_edge_breakdown.csv'])
    sym_p = find_file(root, ['r58_1_r6_symbol_breakdown.csv'])

    open_rows = read_csv_rows(open_p, 20) if open_p else []
    rej_rows = read_csv_rows(rej_p, 20) if rej_p else []
    pnl_rows = read_csv_rows(pnl_p, 120) if pnl_p else []
    edge_rows = read_csv_rows(edge_p, 20) if edge_p else []
    sym_rows = read_csv_rows(sym_p, 20) if sym_p else []

    updated = rt.get('last_heartbeat_utc') or hb.get('timestamp_utc') or datetime.now(timezone.utc).isoformat()
    regime = rt.get('selected_regime_v2', 'UNKNOWN')
    runner_title = 'AlSultanBot r58.1-r6 — Regime-Gated Legacy Observation Runner'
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

    locks = {
        'paper_only': rt.get('paper_only'),
        'public_data_only': rt.get('public_data_only'),
        'private_endpoint_used': rt.get('private_endpoint_used'),
        'signed_request_used': rt.get('signed_request_used'),
        'order_endpoint_used': rt.get('order_endpoint_used'),
        'real_order_submitted': rt.get('real_order_submitted'),
        'live_trading': rt.get('live_trading'),
    }
    lock_rows = ''.join(f'<tr><td>{html.escape(k)}</td><td>{html.escape(str(v))}</td></tr>' for k, v in locks.items())
    line_points = points_from_timeseries(pnl_rows, 'total_public_price_pnl_usd')

    html_out = f'''<!doctype html>
<html><head><meta charset="utf-8"><meta http-equiv="refresh" content="10"><title>{runner_title}</title>
<style>
body{{margin:0;background:#081220;color:#e6eef8;font-family:Arial,Helvetica,sans-serif}}
.page{{padding:28px}}
h1{{margin:0 0 8px;font-size:42px;line-height:1.15}}
.subtitle{{color:#9fb6cc;font-size:18px;margin-bottom:28px}}
.grid{{display:grid;grid-template-columns:repeat(4,minmax(220px,1fr));gap:18px;margin-bottom:24px}}
.card,.panel{{background:linear-gradient(180deg,#0d1c2f,#0a1728);border:1px solid #16304d;border-radius:16px;box-shadow:0 10px 25px rgba(0,0,0,.18)}}
.card{{padding:18px 22px;min-height:104px}}
.card-title{{font-size:14px;color:#9bb3cb;margin-bottom:10px}}
.card-value{{font-size:28px;font-weight:700;color:#f3f8ff;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}}
.card-sub{{font-size:13px;color:#87a1ba;margin-top:8px}}
.panel{{padding:18px 22px;margin-bottom:22px}}
.panel h3{{margin:0 0 14px;font-size:18px}}
.table-wrap{{overflow:auto}}
table{{width:100%;border-collapse:collapse}}
th,td{{padding:10px 12px;border-bottom:1px solid #17314d;font-size:13px;text-align:left;white-space:nowrap}}
th{{color:#7fdcff;background:#091426;position:sticky;top:0}}
td{{color:#dbe8f6}}
.section-title{{font-size:20px;font-weight:700;margin:14px 0}}
.two{{display:grid;grid-template-columns:1.25fr .75fr;gap:22px}}
.linebox{{padding:12px 0 0}}
svg{{width:100%;height:220px;background:linear-gradient(180deg,#0a1728,#09111e);border-radius:12px;border:1px solid #18324f}}
.poly{{fill:none;stroke:#16d4ff;stroke-width:3}}
.note{{font-size:12px;color:#7e98b0}}
@media (max-width:1200px){{.grid{{grid-template-columns:repeat(2,minmax(220px,1fr))}}.two{{grid-template-columns:1fr}}}}
@media (max-width:700px){{.grid{{grid-template-columns:1fr}}h1{{font-size:30px}}}}
</style></head><body><div class="page">
<h1>{runner_title}</h1>
<div class="subtitle">Updated: {html.escape(updated)} · Regime: {html.escape(str(regime))}</div>
<div class="grid">{cards}</div>
<div class="section-title">Recent Net-R / PnL Curve</div>
<section class="panel"><div class="linebox"><svg viewBox="0 0 900 220" preserveAspectRatio="none"><polyline class="poly" points="{line_points}"></polyline></svg></div><div class="note">Source: r58.1-r6 portfolio timeseries</div></section>
<div class="two">
<div>
<div class="section-title">Edge Breakdown</div>
{make_table(edge_rows, 'Edge Breakdown', 25)}
<div class="section-title">Symbol Breakdown</div>
{make_table(sym_rows, 'Symbol Breakdown', 25)}
</div>
<div>
<div class="section-title">Execution Locks</div>
<section class="panel"><div class="table-wrap"><table><thead><tr><th>lock</th><th>value</th></tr></thead><tbody>{lock_rows}</tbody></table></div></section>
<div class="section-title">Latest Open Observations</div>
{make_table(open_rows, 'Open Observations', 10)}
<div class="section-title">Regime Gate Rejections</div>
{make_table(rej_rows, 'Regime Gate Rejections', 10)}
</div>
</div>
</div></body></html>'''
    output.write_text(html_out, encoding='utf-8')


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--root', type=Path, default=DEFAULT_ROOT)
    ap.add_argument('--output', type=Path, default=DEFAULT_ROOT / 'dashboard_snapshot.html')
    args = ap.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    render(args.root, args.output)
    print(f'r58_1_r6b_status=R58_1_R6B_LEGACY_DASHBOARD_STYLE_RESTORATION_COMPLETED')
    print(f'root={args.root}')
    print(f'output={args.output}')
    return 0

if __name__ == '__main__':
    raise SystemExit(main())
