from __future__ import annotations

import csv
import html
import json
from pathlib import Path

ROOT = Path("memory") / "auto_edge_discovery_engine_r56" / "r58_1_dashboard_latest"


def read_json(path: Path) -> dict:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def read_csv(path: Path, limit: int = 30) -> list[dict]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    return rows[-limit:]


def table(title: str, rows: list[dict]) -> str:
    if not rows:
        return f"<section><h2>{html.escape(title)}</h2><p>No data</p></section>"
    headers = list(rows[0].keys())
    body = []
    for row in rows:
        body.append("<tr>" + "".join(f"<td>{html.escape(str(row.get(h, '')))}</td>" for h in headers) + "</tr>")
    return f"<section><h2>{html.escape(title)}</h2><table><thead><tr>{''.join(f'<th>{html.escape(h)}</th>' for h in headers)}</tr></thead><tbody>{''.join(body)}</tbody></table></section>"


def render(output: Path = ROOT / "r59_0_regime_dashboard.html") -> None:
    status = read_json(ROOT / "latest_runtime_status.json")
    transitions = read_csv(ROOT / "r59_0_regime_transition_ledger.csv", 20)
    permissions = read_csv(ROOT / "r59_0_edge_permission_ledger.csv", 30)
    rejections = read_csv(ROOT / "r59_0_edge_rejections.csv", 20)
    costs = read_json(ROOT / "r59_0_cost_report_only.json")

    cards = {
        "Detected Regime": status.get("detected_regime"),
        "Active Regime": status.get("active_regime"),
        "Confidence": f"{status.get('confidence_points')}/8",
        "Cooldown": status.get("cooldown_remaining"),
        "Confirmation Remaining": status.get("confirmation_cycles_remaining"),
        "Gross PnL": status.get("gross_public_price_pnl_usd"),
        "Net Cost Report": status.get("net_after_estimated_costs_pnl_usd"),
        "Open Observations": status.get("open_observation_count"),
        "Closed Observations": status.get("closed_observation_count"),
    }

    card_html = "".join(f"<div class='card'><b>{html.escape(str(k))}</b><span>{html.escape(str(v))}</span></div>" for k, v in cards.items())

    doc = f"""<!doctype html><html><head><meta charset='utf-8'><meta http-equiv='refresh' content='10'>
<title>r59.0 Regime Dashboard</title>
<style>
body{{margin:0;background:#06101d;color:#eaf4ff;font-family:Arial;padding:24px}}
h1{{margin-top:0}} .grid{{display:grid;grid-template-columns:repeat(3,1fr);gap:14px}}
.card,section{{background:#0d1e32;border:1px solid #173755;border-radius:14px;padding:16px;margin:14px 0}}
.card span{{display:block;font-size:26px;margin-top:8px}} table{{width:100%;border-collapse:collapse;overflow:auto}}
th,td{{border-bottom:1px solid #1d3a58;padding:8px;text-align:left;white-space:nowrap}} th{{color:#76dcff}}
</style></head><body>
<h1>r59.0 Institutional Dynamic Regime System</h1>
<div class='grid'>{card_html}</div>
<section><h2>Cost Report Only</h2><pre>{html.escape(json.dumps(costs, indent=2))}</pre></section>
{table("Regime Transition Ledger", transitions)}
{table("Edge Permission Ledger", permissions)}
{table("Edge Rejections", rejections)}
</body></html>"""
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(doc, encoding="utf-8")
    print(f"r59_0_regime_dashboard_created={output}")


if __name__ == "__main__":
    render()
