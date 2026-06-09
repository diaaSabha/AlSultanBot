"""
AlSultanBot r56 live dashboard patch.

Read-only dashboard add-on for r56 portfolio monitoring before r56.9.
It reads local memory artifacts only and renders a live paper-mode HTML block.
No credentials, no network calls, no private endpoints, no signed requests,
no paper orders, no real orders, and no live trading activation.
"""
from __future__ import annotations

import csv
import json
import math
from datetime import datetime, timezone
from html import escape
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

LEDGER_EDGE_1 = Path(
    "memory/bybit_derivatives_controlled_public_paper_observation_runner_r55_7/"
    "r55_7_controlled_paper_observation_ledger.csv"
)
LEDGER_EDGE_2 = Path(
    "memory/auto_edge_discovery_engine_r56/"
    "r56_paper_edge2_observation_ledger.csv"
)
TTL_LEDGER = Path(
    "memory/auto_edge_discovery_engine_r56/"
    "r56_6_ttl_enrollment_ledger.csv"
)
PORTFOLIO_MANIFEST = Path(
    "memory/auto_edge_discovery_engine_r56/"
    "r56_6_portfolio_manifest.json"
)

VERSION = "0.45.7"
PAPER_MODE_ONLY = True
AUTO_REFRESH_MS = 5000
EQUITY_USD = 20_000.0
RISK_PER_TRADE_USD = 200.0
PORTFOLIO_KELLY_FRACTION_DEFAULT = 0.03259594

OOS_BASELINE_EDGE_1 = 0.52406417
OOS_BASELINE_EDGE_2 = 0.549
EDGE_1_MECHANISM = "Liquidation Cascade"
EDGE_2_MECHANISM = "Funding Rate Reversion"
EDGE_1_TIER = "STANDARD"
EDGE_2_TIER = "STRICT"
EDGE_1_WR_FLOOR = 0.42
EDGE_2_WR_FLOOR = 0.44
EDGE_1_HALT_CONSECUTIVE_LOSS = 8
EDGE_2_HALT_CONSECUTIVE_LOSS = 5
EDGE_1_CARD_RED_CONSECUTIVE_LOSS = 6
EDGE_2_CARD_RED_CONSECUTIVE_LOSS = 4
EDGE_1_BREACH_THRESHOLD = 0.25
EDGE_2_BREACH_THRESHOLD = 0.40


def _read_csv(path: Path) -> List[Dict[str, Any]]:
    if not path.exists():
        return []
    try:
        with path.open("r", encoding="utf-8", newline="") as handle:
            return list(csv.DictReader(handle))
    except Exception:
        return []


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None or value == "":
            return default
        return float(value)
    except Exception:
        return default


def _maybe_float(value: Any) -> Optional[float]:
    try:
        if value is None or value == "":
            return None
        return float(value)
    except Exception:
        return None


def _parse_time(value: Any) -> Optional[datetime]:
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    if text.isdigit():
        try:
            raw = int(text)
            if raw > 10_000_000_000:
                return datetime.fromtimestamp(raw / 1000, tz=timezone.utc)
            return datetime.fromtimestamp(raw, tz=timezone.utc)
        except Exception:
            return None
    text = text.replace("Z", "+00:00")
    for candidate in (text, text.split(".")[0] + "+00:00" if "+" not in text else text):
        try:
            dt = datetime.fromisoformat(candidate)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt.astimezone(timezone.utc)
        except Exception:
            pass
    return None


def _timestamp(row: Dict[str, Any]) -> str:
    for key in (
        "timestamp", "signal_time", "event_time", "label_time", "open_time", "open_time_utc",
        "close_time", "created_at", "time", "datetime", "entry_time", "exit_time",
    ):
        if row.get(key):
            return str(row.get(key))
    return ""


def _timestamp_sort_key(row: Dict[str, Any]) -> Tuple[int, str]:
    dt = _parse_time(_timestamp(row))
    if dt:
        return (1, dt.isoformat())
    return (0, _timestamp(row))


def _direction(row: Dict[str, Any], default: str = "SHORT") -> str:
    for key in ("direction", "signal_direction", "side", "trade_direction", "position_side"):
        value = str(row.get(key, "")).upper().strip()
        if value in {"LONG", "SHORT"}:
            return value
        if value in {"BUY", "BID"}:
            return "LONG"
        if value in {"SELL", "ASK"}:
            return "SHORT"
    return default


def _net_r(row: Dict[str, Any], default_direction: str = "SHORT") -> float:
    direction = _direction(row, default_direction)
    if direction == "LONG":
        directional = _maybe_float(row.get("long_net_r"))
        if directional is not None:
            return directional
    if direction == "SHORT":
        directional = _maybe_float(row.get("short_net_r"))
        if directional is not None:
            return directional
    for key in (
        "net_r", "observed_net_r", "paper_net_r", "realized_net_r", "result_net_r",
        "pnl_r", "outcome_r", "r_multiple", "net_result_r", "trade_net_r",
    ):
        val = _maybe_float(row.get(key))
        if val is not None:
            return val
    outcome = str(row.get("outcome", row.get("result", ""))).upper().strip()
    if outcome == "WIN":
        return 1.0
    if outcome == "LOSS":
        return -1.0
    return 0.0


def _is_win(row: Dict[str, Any], default_direction: str = "SHORT") -> bool:
    outcome = str(row.get("outcome", row.get("result", row.get("trade_result", "")))).upper().strip()
    if outcome == "WIN":
        return True
    if outcome == "LOSS":
        return False
    return _net_r(row, default_direction) > 0


def _entry(row: Dict[str, Any]) -> str:
    for key in ("entry", "entry_price", "entry_px", "signal_price", "open", "entry_mid"):
        if row.get(key) not in (None, ""):
            return str(row.get(key))
    return "—"


def _exit(row: Dict[str, Any]) -> str:
    for key in ("exit", "exit_price", "exit_px", "close", "fill_price", "exit_mid"):
        if row.get(key) not in (None, ""):
            return str(row.get(key))
    return "—"


def _symbol(row: Dict[str, Any]) -> str:
    return str(row.get("symbol", row.get("asset", "—"))) or "—"


def load_r56_data(root: Path = Path(".")) -> Dict[str, Any]:
    root = Path(root)
    edge1 = _read_csv(root / LEDGER_EDGE_1)
    edge2 = _read_csv(root / LEDGER_EDGE_2)
    ttl = _read_csv(root / TTL_LEDGER)
    manifest = _read_json(root / PORTFOLIO_MANIFEST)
    data = {
        "edge1_signals": edge1,
        "edge2_signals": edge2,
        "ttl_rows": ttl,
        "portfolio_manifest": manifest,
        "source_paths": {
            "edge1": str(LEDGER_EDGE_1),
            "edge2": str(LEDGER_EDGE_2),
            "ttl": str(TTL_LEDGER),
            "portfolio": str(PORTFOLIO_MANIFEST),
        },
        "loaded_at_utc": datetime.now(timezone.utc).isoformat(),
    }
    # Backward-compatible aliases for the first r56 dashboard patch tests.
    data["e1_signals"] = edge1
    data["e2_signals"] = edge2
    data["ttl"] = ttl
    data["manifest"] = manifest
    return data


def _normalize_r56_data(data: Dict[str, Any]) -> Dict[str, Any]:
    if not isinstance(data, dict):
        data = {}
    if "edge1_signals" not in data and "e1_signals" in data:
        data = dict(data)
        data["edge1_signals"] = data.get("e1_signals", [])
    if "edge2_signals" not in data and "e2_signals" in data:
        data = dict(data)
        data["edge2_signals"] = data.get("e2_signals", [])
    if "ttl_rows" not in data and "ttl" in data:
        data = dict(data)
        data["ttl_rows"] = data.get("ttl", [])
    if "portfolio_manifest" not in data and "manifest" in data:
        data = dict(data)
        data["portfolio_manifest"] = data.get("manifest", {})
    return data


def _edge_metrics(rows: List[Dict[str, Any]], edge_id: str, default_direction: str = "SHORT") -> Dict[str, Any]:
    normalized: List[Dict[str, Any]] = []
    for row in rows:
        nr = _net_r(row, default_direction)
        normalized.append({
            "edge_id": edge_id,
            "time": _timestamp(row),
            "sort_key": _timestamp_sort_key(row),
            "symbol": _symbol(row),
            "direction": _direction(row, default_direction),
            "entry": _entry(row),
            "exit": _exit(row),
            "net_r": nr,
            "outcome": "WIN" if _is_win(row, default_direction) else "LOSS",
            "raw": row,
        })
    normalized.sort(key=lambda r: r["sort_key"])
    count = len(normalized)
    wins = sum(1 for row in normalized if row["outcome"] == "WIN")
    losses = count - wins
    win_rate = wins / count if count else None
    net_r = sum(row["net_r"] for row in normalized)
    consecutive_loss = 0
    for row in reversed(normalized):
        if row["outcome"] == "LOSS":
            consecutive_loss += 1
        else:
            break
    first_dt = None
    for row in normalized:
        first_dt = _parse_time(row["time"])
        if first_dt:
            break
    return {
        "edge_id": edge_id,
        "count": count,
        "wins": wins,
        "losses": losses,
        "win_rate": win_rate,
        "net_r": net_r,
        "pnl_usd": net_r * RISK_PER_TRADE_USD,
        "consecutive_loss": consecutive_loss,
        "signals": normalized,
        "first_signal_utc": first_dt,
    }


def _portfolio_metrics(e1: Dict[str, Any], e2: Dict[str, Any]) -> Dict[str, Any]:
    total_signals = e1["count"] + e2["count"]
    total_wins = e1["wins"] + e2["wins"]
    portfolio_wr = total_wins / total_signals if total_signals else None
    total_net_r = e1["net_r"] + e2["net_r"]
    total_pnl = total_net_r * RISK_PER_TRADE_USD
    all_first = [dt for dt in (e1["first_signal_utc"], e2["first_signal_utc"]) if dt]
    days_since_start = None
    if all_first:
        delta = datetime.now(timezone.utc) - min(all_first)
        days_since_start = max(delta.total_seconds() / 86400.0, 1.0)
    roi_ann = None
    pnl_ann = None
    if total_signals >= 10 and days_since_start:
        roi_ann = (total_net_r / total_signals) * (365.0 / days_since_start) * (RISK_PER_TRADE_USD / EQUITY_USD) * 100.0
        pnl_ann = (roi_ann / 100.0) * EQUITY_USD
    return {
        "total_signals": total_signals,
        "total_wins": total_wins,
        "portfolio_win_rate": portfolio_wr,
        "total_net_r": total_net_r,
        "total_pnl_usd": total_pnl,
        "days_since_start": days_since_start,
        "annualized_roi_pct": roi_ann,
        "annualized_pnl_usd": pnl_ann,
    }


def _ttl_for_edge(ttl_rows: List[Dict[str, Any]], edge_prefix: str, default_breach: float, default_days: int) -> Dict[str, Any]:
    row = next((r for r in ttl_rows if str(r.get("edge_id", "")).startswith(edge_prefix)), {})
    raw_alpha = row.get("alpha_remaining", row.get("alpha_remaining_pct", ""))
    alpha = _maybe_float(raw_alpha)
    if alpha is None:
        alpha = 1.0
    if alpha > 1.0:
        alpha = alpha / 100.0
    alpha = max(0.0, min(1.0, alpha))
    breach = _float(row.get("breach_threshold"), default_breach)
    status = str(row.get("ttl_status", "")).upper().strip()
    if not status:
        if alpha < breach:
            status = "DEPRECATED"
        elif alpha < 0.50:
            status = "WARNING"
        elif alpha < 0.75:
            status = "WATCH"
        else:
            status = "HEALTHY"
    review_days = int(_float(row.get("review_frequency_days", row.get("monitoring_review_frequency_days", default_days)), default_days))
    next_review_text = str(row.get("next_review", row.get("next_review_utc", ""))).strip()
    days_remaining = review_days
    next_dt = _parse_time(next_review_text)
    if next_dt:
        days_remaining = max(0, int(math.ceil((next_dt - datetime.now(timezone.utc)).total_seconds() / 86400.0)))
    return {
        "edge_id": row.get("edge_id", edge_prefix),
        "alpha": alpha,
        "alpha_pct": alpha * 100.0,
        "breach_threshold": breach,
        "breach_pct": breach * 100.0,
        "status": status,
        "review_frequency_days": review_days,
        "days_remaining": days_remaining,
        "next_review": next_review_text or f"{days_remaining} days remaining",
    }


def _color_for_wr(win_rate: Optional[float]) -> str:
    if win_rate is None:
        return "#91a4b7"
    if win_rate >= 0.50:
        return "#2ee66b"
    if win_rate >= 0.47:
        return "#ffcc44"
    return "#ff4d5e"


def _color_for_net(value: float) -> str:
    return "#2ee66b" if value >= 0 else "#ff4d5e"


def _color_for_ttl(alpha_pct: float) -> str:
    if alpha_pct > 75:
        return "#2ee66b"
    if alpha_pct >= 50:
        return "#ffcc44"
    return "#ff4d5e"


def _status_color(status: str) -> str:
    status = status.upper()
    if status == "HEALTHY":
        return "#2ee66b"
    if status == "WATCH":
        return "#08d9ff"
    if status == "WARNING":
        return "#ffcc44"
    if status == "DEPRECATED":
        return "#ff4d5e"
    return "#91a4b7"


def _fmt_pct(value: Optional[float], digits: int = 1) -> str:
    if value is None:
        return "—"
    return f"{value * 100:.{digits}f}%"


def _fmt_usd(value: Optional[float]) -> str:
    if value is None:
        return "—"
    sign = "+" if value >= 0 else "-"
    return f"{sign}${abs(value):,.0f}"


def _fmt_r(value: float) -> str:
    sign = "+" if value >= 0 else ""
    return f"{sign}{value:.2f}R"


def _cumulative_points(signals: List[Dict[str, Any]]) -> List[float]:
    values: List[float] = []
    acc = 0.0
    for row in signals:
        acc += float(row["net_r"])
        values.append(acc)
    return values


def _polyline(values: List[float], width: int, height: int, y_min: float, y_max: float) -> str:
    if not values:
        return ""
    if len(values) == 1:
        values = [0.0, values[0]]
    y_span = y_max - y_min if y_max != y_min else 1.0
    x_span = max(len(values) - 1, 1)
    points: List[str] = []
    for idx, value in enumerate(values):
        x = (idx / x_span) * width
        y = height - ((value - y_min) / y_span) * height
        points.append(f"{x:.1f},{y:.1f}")
    return " ".join(points)


def _chart_svg(e1: Dict[str, Any], e2: Dict[str, Any]) -> str:
    width = 760
    height = 220
    e1_vals = _cumulative_points(e1["signals"])
    e2_vals = _cumulative_points(e2["signals"])
    combined_signals = sorted(e1["signals"] + e2["signals"], key=lambda r: r["sort_key"])
    combined_vals = _cumulative_points(combined_signals)
    all_vals = e1_vals + e2_vals + combined_vals + [0.0]
    y_min = min(all_vals)
    y_max = max(all_vals)
    if y_min == y_max:
        y_min -= 1.0
        y_max += 1.0
    pad = (y_max - y_min) * 0.12
    y_min -= pad
    y_max += pad
    line1 = _polyline(e1_vals, width, height, y_min, y_max)
    line2 = _polyline(e2_vals, width, height, y_min, y_max)
    line3 = _polyline(combined_vals, width, height, y_min, y_max)
    zero_y = height - ((0.0 - y_min) / (y_max - y_min)) * height
    if not combined_vals:
        empty = '<div class="r56-chart-empty">No signal data yet — chart will populate after paper ledgers receive observations.</div>'
    else:
        empty = ""
    return f"""
      <div class="r56-chart-legend">
        <span><i class="r56-dot blue"></i>Edge #1 cumulative</span>
        <span><i class="r56-dot green"></i>Edge #2 cumulative</span>
        <span><i class="r56-dot gold"></i>Combined cumulative</span>
      </div>
      <div class="r56-chart-wrap">
        {empty}
        <svg viewBox="0 0 {width} {height}" class="r56-chart-svg" role="img" aria-label="Cumulative Net R chart">
          <line x1="0" y1="{zero_y:.1f}" x2="{width}" y2="{zero_y:.1f}" class="r56-zero-line" />
          <polyline points="{line1}" class="r56-line r56-line-e1" />
          <polyline points="{line2}" class="r56-line r56-line-e2" />
          <polyline points="{line3}" class="r56-line r56-line-combined" />
        </svg>
        <div class="r56-chart-axis"><span>Signal index / time</span><span>Cumulative Net R</span></div>
      </div>
    """


def _alert_list(e1: Dict[str, Any], e2: Dict[str, Any], ttl1: Dict[str, Any], ttl2: Dict[str, Any]) -> List[Dict[str, str]]:
    alerts: List[Dict[str, str]] = []
    if e1["consecutive_loss"] >= EDGE_1_HALT_CONSECUTIVE_LOSS:
        alerts.append({"level": "red", "text": f"ALERT_CONSECUTIVE_LOSS: Edge #1 reached {e1['consecutive_loss']} consecutive losses — HALT threshold {EDGE_1_HALT_CONSECUTIVE_LOSS}."})
    if e2["consecutive_loss"] >= EDGE_2_HALT_CONSECUTIVE_LOSS:
        alerts.append({"level": "red", "text": f"ALERT_CONSECUTIVE_LOSS: Edge #2 reached {e2['consecutive_loss']} consecutive losses — HALT threshold {EDGE_2_HALT_CONSECUTIVE_LOSS}."})
    if e1["count"] >= 20 and e1["win_rate"] is not None and e1["win_rate"] < EDGE_1_WR_FLOOR:
        alerts.append({"level": "yellow", "text": f"ALERT_WIN_RATE_FLOOR: Edge #1 live WR {_fmt_pct(e1['win_rate'])} below 42% after 20+ signals."})
    if e2["count"] >= 20 and e2["win_rate"] is not None and e2["win_rate"] < EDGE_2_WR_FLOOR:
        alerts.append({"level": "yellow", "text": f"ALERT_WIN_RATE_FLOOR: Edge #2 live WR {_fmt_pct(e2['win_rate'])} below 44% after 20+ signals."})
    for idx, ttl in ((1, ttl1), (2, ttl2)):
        alpha = ttl["alpha"]
        if alpha < ttl["breach_threshold"]:
            alerts.append({"level": "red", "text": f"ALERT_DEPRECATED: Edge #{idx} alpha remaining {ttl['alpha_pct']:.1f}% below breach threshold {ttl['breach_pct']:.0f}%."})
        elif alpha < 0.50:
            alerts.append({"level": "yellow", "text": f"ALERT_TTL_WARNING: Edge #{idx} alpha remaining {ttl['alpha_pct']:.1f}% below 50%."})
        elif alpha < 0.75:
            alerts.append({"level": "blue", "text": f"ALERT_TTL_WATCH: Edge #{idx} alpha remaining {ttl['alpha_pct']:.1f}% below 75%."})
    if not alerts:
        alerts.append({"level": "green", "text": "NO_ALERTS: Both edges within normal parameters."})
    return alerts


def _alert_html(alerts: List[Dict[str, str]]) -> str:
    return "\n".join(
        f'<div class="r56-alert r56-alert-{escape(a["level"])}">{escape(a["text"])}</div>'
        for a in alerts
    )


def _recent_rows(e1: Dict[str, Any], e2: Dict[str, Any]) -> str:
    rows = sorted(e1["signals"] + e2["signals"], key=lambda r: r["sort_key"], reverse=True)[:10]
    if not rows:
        return '<tr><td colspan="8" class="r56-empty-row">No signals yet — no recent signals yet.</td></tr>'
    out: List[str] = []
    for row in rows:
        color_class = "r56-win" if row["outcome"] == "WIN" else "r56-loss"
        time_text = escape(str(row["time"])[:19] or "—")
        out.append(
            "<tr>"
            f"<td>{time_text}</td>"
            f"<td>{escape(row['edge_id'])}</td>"
            f"<td>{escape(row['symbol'])}</td>"
            f"<td>{escape(row['direction'])}</td>"
            f"<td>{escape(row['entry'])}</td>"
            f"<td>{escape(row['exit'])}</td>"
            f"<td class=\"{color_class}\">{escape(row['outcome'])}</td>"
            f"<td class=\"{color_class}\">{row['net_r']:+.3f}R</td>"
            "</tr>"
        )
    return "\n".join(out)


def _edge_card(edge_no: int, metrics: Dict[str, Any], ttl: Dict[str, Any], tier: str, oos: float, mechanism: str) -> str:
    badge_class = "standard" if tier == "STANDARD" else "strict"
    red_threshold = EDGE_1_CARD_RED_CONSECUTIVE_LOSS if edge_no == 1 else EDGE_2_CARD_RED_CONSECUTIVE_LOSS
    loss_class = "r56-danger" if metrics["consecutive_loss"] >= red_threshold else "r56-ok"
    live_wr = _fmt_pct(metrics["win_rate"])
    live_wr_color = _color_for_wr(metrics["win_rate"])
    net_color = _color_for_net(metrics["net_r"])
    return f"""
    <section class="r56-edge-card">
      <div class="r56-edge-card-head">
        <h3>Edge #{edge_no}</h3>
        <span class="r56-tier-badge {badge_class}">{tier.title()}</span>
      </div>
      <div class="r56-edge-row"><span>OOS baseline</span><strong>{oos*100:.1f}%</strong></div>
      <div class="r56-edge-row"><span>Live WR</span><strong style="color:{live_wr_color}">{live_wr}</strong></div>
      <div class="r56-edge-row"><span>Signals</span><strong>{metrics['count']}</strong></div>
      <div class="r56-edge-row"><span>Net R</span><strong style="color:{net_color}">{_fmt_r(metrics['net_r'])}</strong></div>
      <div class="r56-edge-row"><span>Consecutive Loss</span><strong class="{loss_class}">{metrics['consecutive_loss']}</strong></div>
      <div class="r56-edge-row"><span>Mechanism</span><strong>{escape(mechanism)}</strong></div>
      <div class="r56-ttl-inline">
        <div><span>TTL</span><strong style="color:{_status_color(ttl['status'])}">{escape(ttl['status'])}</strong></div>
        <div class="r56-ttl-bar"><i style="width:{ttl['alpha_pct']:.1f}%;background:{_color_for_ttl(ttl['alpha_pct'])}"></i></div>
      </div>
    </section>
    """


def _metric_card(title: str, value: str, subtitle: str, color: str = "#e8f3ff") -> str:
    return f"""
    <section class="r56-metric-card">
      <div class="r56-card-title">{escape(title)}</div>
      <div class="r56-card-value" style="color:{color}">{value}</div>
      <div class="r56-card-subtitle">{escape(subtitle)}</div>
    </section>
    """


def build_r56_html_block(r56: Dict[str, Any]) -> str:
    e1 = _edge_metrics(r56.get("edge1_signals", []), "Edge #1", "SHORT")
    e2 = _edge_metrics(r56.get("edge2_signals", []), "Edge #2", "SHORT")
    ttl1 = _ttl_for_edge(r56.get("ttl_rows", []), "EDGE_1", EDGE_1_BREACH_THRESHOLD, 30)
    ttl2 = _ttl_for_edge(r56.get("ttl_rows", []), "EDGE_2", EDGE_2_BREACH_THRESHOLD, 14)
    portfolio = _portfolio_metrics(e1, e2)
    manifest = r56.get("portfolio_manifest", {}) or {}
    kelly_fraction = _float(manifest.get("portfolio_kelly_fraction"), PORTFOLIO_KELLY_FRACTION_DEFAULT)
    live_mode_enabled = bool(manifest.get("live_trading", manifest.get("live_trading_enabled", False)))
    wr = portfolio["portfolio_win_rate"]
    wr_color = _color_for_wr(wr)
    pnl_color = _color_for_net(portfolio["total_pnl_usd"])
    roi_value = "—" if portfolio["annualized_roi_pct"] is None else f"{portfolio['annualized_roi_pct']:+.1f}%"
    pnl_ann_value = _fmt_usd(portfolio["annualized_pnl_usd"])
    days_text = "Requires 10+ signals" if portfolio["total_signals"] < 10 else f"Based on {portfolio['total_signals']} signals"
    alerts = _alert_list(e1, e2, ttl1, ttl2)
    live_badge = '<span class="r56-badge live">● Live Mode</span>' if live_mode_enabled else ""
    last_update = escape(str(r56.get("loaded_at_utc", ""))[:19])
    return f"""
<style id="r56-live-dashboard-style">
  #r56-live-dashboard {{ --bg:#050b12; --panel:#08131f; --panel2:#0b1826; --line:#16324a; --muted:#8aa5b8; --text:#e8f3ff; --green:#2ee66b; --red:#ff4d5e; --yellow:#ffcc44; --blue:#08d9ff; --gold:#e2b84b; margin:18px 0 26px; color:var(--text); font-family:Inter,Segoe UI,Arial,sans-serif; }}
  #r56-live-dashboard * {{ box-sizing:border-box; }}
  .r56-shell {{ background:linear-gradient(180deg,#07111d,#050b12); border:1px solid var(--line); border-radius:18px; padding:18px; box-shadow:0 12px 34px #0007; }}
  .r56-header {{ display:flex; align-items:center; justify-content:space-between; gap:16px; margin-bottom:16px; }}
  .r56-brand {{ display:flex; align-items:center; gap:12px; }}
  .r56-logo {{ width:42px; height:42px; border-radius:13px; background:radial-gradient(circle at 30% 20%,#16e6ff,#07324d 52%,#06101a); display:flex; align-items:center; justify-content:center; font-weight:900; color:#fff; border:1px solid #1ca4d066; }}
  .r56-title h1 {{ margin:0; font-size:23px; letter-spacing:.2px; }}
  .r56-title p {{ margin:3px 0 0; color:var(--muted); font-size:12px; }}
  .r56-badges {{ display:flex; gap:8px; flex-wrap:wrap; justify-content:flex-end; }}
  .r56-badge {{ border-radius:999px; padding:6px 11px; font-size:12px; font-weight:800; border:1px solid #ffffff22; }}
  .r56-badge.paper {{ color:#06110b; background:var(--green); }} .r56-badge.live {{ color:#fff; background:var(--red); }} .r56-badge.refresh {{ color:#bcecff; background:#092840; border-color:#08d9ff44; }}
  .r56-metrics {{ display:grid; grid-template-columns:repeat(4,minmax(0,1fr)); gap:12px; margin-bottom:14px; }}
  .r56-metric-card,.r56-edge-card,.r56-panel {{ background:var(--panel); border:1px solid var(--line); border-radius:14px; padding:14px; }}
  .r56-card-title {{ color:var(--muted); text-transform:uppercase; letter-spacing:.6px; font-size:11px; }} .r56-card-value {{ font-size:25px; font-weight:900; margin:7px 0 3px; }} .r56-card-subtitle {{ color:#69879a; font-size:11px; }}
  .r56-edges {{ display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:14px; margin-bottom:14px; }}
  .r56-edge-card-head {{ display:flex; align-items:center; justify-content:space-between; margin-bottom:10px; }} .r56-edge-card h3 {{ margin:0; font-size:17px; }}
  .r56-tier-badge {{ font-size:11px; font-weight:900; border-radius:999px; padding:4px 10px; }} .r56-tier-badge.standard {{ color:#bdeeff; background:#092840; border:1px solid #08d9ff55; }} .r56-tier-badge.strict {{ color:#fff1bc; background:#342500; border:1px solid #ffcc4455; }}
  .r56-edge-row {{ display:flex; justify-content:space-between; gap:12px; border-top:1px solid #ffffff0c; padding:7px 0; font-size:13px; }} .r56-edge-row span {{ color:var(--muted); }} .r56-ok {{ color:var(--green); }} .r56-danger {{ color:var(--red); }}
  .r56-ttl-inline {{ margin-top:10px; }} .r56-ttl-inline>div:first-child {{ display:flex; justify-content:space-between; color:var(--muted); font-size:12px; margin-bottom:5px; }} .r56-ttl-bar {{ height:8px; background:#0d2133; border-radius:999px; overflow:hidden; }} .r56-ttl-bar i {{ display:block; height:100%; border-radius:999px; }}
  .r56-chart-legend {{ display:flex; gap:18px; color:var(--muted); font-size:12px; margin-bottom:8px; flex-wrap:wrap; }} .r56-dot {{ display:inline-block; width:9px; height:9px; border-radius:50%; margin-right:6px; }} .r56-dot.blue {{ background:#37a2ff; }} .r56-dot.green {{ background:#2ee66b; }} .r56-dot.gold {{ background:#e2b84b; }}
  .r56-chart-wrap {{ position:relative; background:#050e18; border:1px solid #12334e; border-radius:12px; padding:10px; }} .r56-chart-svg {{ width:100%; height:250px; display:block; }} .r56-line {{ fill:none; stroke-width:3; stroke-linecap:round; stroke-linejoin:round; }} .r56-line-e1 {{ stroke:#37a2ff; }} .r56-line-e2 {{ stroke:#2ee66b; }} .r56-line-combined {{ stroke:#e2b84b; stroke-dasharray:9 7; }} .r56-zero-line {{ stroke:#ffffff22; stroke-dasharray:4 4; }} .r56-chart-axis {{ display:flex; justify-content:space-between; color:#6c8798; font-size:11px; }} .r56-chart-empty {{ position:absolute; inset:0; display:flex; align-items:center; justify-content:center; color:#7f95a6; font-size:13px; pointer-events:none; }}
  .r56-two-col {{ display:grid; grid-template-columns:1fr 1fr; gap:14px; margin-top:14px; }} .r56-panel h3 {{ margin:0 0 10px; font-size:15px; }} .r56-roi-grid {{ display:grid; grid-template-columns:repeat(3,1fr); gap:10px; }} .r56-roi-box {{ background:var(--panel2); border:1px solid #14324b; border-radius:10px; padding:11px; }} .r56-roi-box span {{ color:var(--muted); font-size:11px; }} .r56-roi-box strong {{ display:block; margin-top:5px; font-size:19px; }}
  .r56-alert {{ border-radius:10px; padding:9px 10px; margin:7px 0; font-size:12px; border:1px solid #ffffff18; }} .r56-alert-red {{ color:#ffd8dd; background:#3b0711; border-color:#ff4d5e55; }} .r56-alert-yellow {{ color:#fff5cd; background:#332800; border-color:#ffcc4455; }} .r56-alert-blue {{ color:#c8f4ff; background:#062535; border-color:#08d9ff55; }} .r56-alert-green {{ color:#caffd9; background:#062b16; border-color:#2ee66b55; }}
  .r56-table {{ width:100%; border-collapse:collapse; font-size:12px; }} .r56-table th {{ text-align:left; color:#8aa5b8; border-bottom:1px solid #1b3a52; padding:8px 7px; }} .r56-table td {{ border-bottom:1px solid #ffffff0b; padding:8px 7px; }} .r56-win {{ color:var(--green); font-weight:900; }} .r56-loss {{ color:var(--red); font-weight:900; }} .r56-empty-row {{ text-align:center; color:#7f95a6; padding:18px!important; }}
  @media (max-width:900px) {{ .r56-metrics,.r56-edges,.r56-two-col {{ grid-template-columns:1fr; }} .r56-header {{ align-items:flex-start; flex-direction:column; }} }}
</style>
<section id="r56-portfolio" data-compat="dashboard-r56-patch-v1">
  <span style="display:none">Portfolio — Edge Performance (r56) · No signals yet · TTL Alpha · Kelly fraction</span>
<section id="r56-live-dashboard" data-auto-refresh-ms="{AUTO_REFRESH_MS}" data-paper-mode-only="true">
  <div class="r56-shell">
    <header class="r56-header">
      <div class="r56-brand"><div class="r56-logo">AS</div><div class="r56-title"><h1>AlSultanBot Paper Trading Dashboard</h1><p>Paper Trading Dashboard v{VERSION} · Last update UTC: {last_update}</p></div></div>
      <div class="r56-badges"><span class="r56-badge paper">● Paper Mode</span>{live_badge}<span class="r56-badge refresh">Auto refresh: 5s</span></div>
    </header>
    <div class="r56-metrics">
      {_metric_card('Total Signals', str(portfolio['total_signals']), 'Edge #1 + Edge #2 ledgers')}
      {_metric_card('Portfolio Win Rate', _fmt_pct(wr), 'Target: ≥ 50%', wr_color)}
      {_metric_card('Net R (total)', _fmt_r(portfolio['total_net_r']), 'R-multiples', _color_for_net(portfolio['total_net_r']))}
      {_metric_card('P&L ($)', _fmt_usd(portfolio['total_pnl_usd']), '$200 risk per trade', pnl_color)}
    </div>
    <div class="r56-edges">
      {_edge_card(1, e1, ttl1, EDGE_1_TIER, OOS_BASELINE_EDGE_1, EDGE_1_MECHANISM)}
      {_edge_card(2, e2, ttl2, EDGE_2_TIER, OOS_BASELINE_EDGE_2, EDGE_2_MECHANISM)}
    </div>
    <section class="r56-panel"><h3>Cumulative Net R</h3>{_chart_svg(e1, e2)}</section>
    <div class="r56-two-col">
      <section class="r56-panel"><h3>TTL Health Bars</h3>
        <div class="r56-edge-row"><span>Edge #1 Status</span><strong style="color:{_status_color(ttl1['status'])}">{escape(ttl1['status'])}</strong></div>
        <div class="r56-ttl-bar"><i style="width:{ttl1['alpha_pct']:.1f}%;background:{_color_for_ttl(ttl1['alpha_pct'])}"></i></div>
        <div class="r56-edge-row"><span>Breach threshold</span><strong>{ttl1['breach_pct']:.0f}%</strong></div>
        <div class="r56-edge-row"><span>Next review</span><strong>{ttl1['days_remaining']} days remaining</strong></div>
        <br>
        <div class="r56-edge-row"><span>Edge #2 Status</span><strong style="color:{_status_color(ttl2['status'])}">{escape(ttl2['status'])}</strong></div>
        <div class="r56-ttl-bar"><i style="width:{ttl2['alpha_pct']:.1f}%;background:{_color_for_ttl(ttl2['alpha_pct'])}"></i></div>
        <div class="r56-edge-row"><span>Breach threshold</span><strong>{ttl2['breach_pct']:.0f}%</strong></div>
        <div class="r56-edge-row"><span>Next review</span><strong>{ttl2['days_remaining']} days remaining</strong></div>
      </section>
      <section class="r56-panel"><h3>ROI Projection</h3>
        <div class="r56-roi-grid">
          <div class="r56-roi-box"><span>Annualized ROI %</span><strong>{roi_value}</strong></div>
          <div class="r56-roi-box"><span>Annualized P&L ($)</span><strong>{pnl_ann_value}</strong></div>
          <div class="r56-roi-box"><span>Kelly Fraction</span><strong>{kelly_fraction*100:.2f}%</strong><small>Review only — not activated</small></div>
        </div>
        <p style="color:#7895a7;font-size:12px;margin:10px 0 0">{escape(days_text)} · Formula uses Net R, days since start, $200 risk, and $20,000 paper equity.</p>
      </section>
    </div>
    <section class="r56-panel" style="margin-top:14px"><h3>System Alerts</h3>{_alert_html(alerts)}</section>
    <section class="r56-panel" style="margin-top:14px"><h3>Recent Signals Table</h3><table class="r56-table"><thead><tr><th>Time</th><th>Edge</th><th>Symbol</th><th>Direction</th><th>Entry</th><th>Exit</th><th>Outcome</th><th>Net R</th></tr></thead><tbody>{_recent_rows(e1, e2)}</tbody></table></section>
  </div>
</section>
</section>
<script id="r56-live-dashboard-autorefresh">
(function(){{
  window.R56_LIVE_AUTO_REFRESH_MS = {AUTO_REFRESH_MS};
  if (!window.__r56AutoRefreshInstalled) {{
    window.__r56AutoRefreshInstalled = true;
    setInterval(function(){{
      if (window.r56AutoRefreshPaused === true) return;
      location.reload();
    }}, window.R56_LIVE_AUTO_REFRESH_MS);
  }}
}})();
</script>
"""


def patch_dashboard_html(original_html: str, r56: Dict[str, Any]) -> str:
    block = build_r56_html_block(r56)
    if 'id="r56-live-dashboard"' not in original_html:
        if "</main>" in original_html:
            original_html = original_html.replace("</main>", block + "\n</main>", 1)
        else:
            original_html += block
    heartbeat_patterns = [
        "setInterval(()=>{if(autoRefresh)fetch('/api/heartbeat').catch(()=>{});},5000);",
        "setInterval(()=>{{if(autoRefresh)fetch('/api/heartbeat').catch(()=>{{}});}},5000);",
        'setInterval(()=>{if(autoRefresh)fetch("/api/heartbeat").catch(()=>{});},5000);',
        'setInterval(()=>{{if(autoRefresh)fetch("/api/heartbeat").catch(()=>{{}});}},5000);',
    ]
    for pattern in heartbeat_patterns:
        original_html = original_html.replace(pattern, "setInterval(()=>{if(autoRefresh)location.reload();},5000);")
    if "location.reload()" not in original_html:
        original_html += "\n<script>setInterval(function(){location.reload();},5000);</script>\n"
    return original_html
