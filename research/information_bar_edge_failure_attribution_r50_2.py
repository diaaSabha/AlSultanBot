"""r50.2 Information-Bar Edge Failure Attribution + Directional Signal Diagnostics.

Mega Step r50.2
- Diagnostic only: no redesign, no tuning, no runtime, no orders, no paper start.
- Consumes r50.1 redesigned edge replay outputs.
- Explains why r50.1 failed: direction bias, OFI inversion, FracDiff lag, horizon diagnostics,
  regime breakdown, alpha-gate block reasons, and maker/adverse-selection post-mortem.
- Produces attribution artifacts only; it does not create new candidates and it does not change thresholds.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple
import argparse
import csv
import json
import math
import statistics
from collections import Counter, defaultdict

VERSION = "0.45.7.50-r50.2"
STEP_NAME = "Information-Bar Edge Failure Attribution + Directional Signal Diagnostics"

DEFAULT_R50_1_DIR = Path("memory/information_bar_edge_redesign_r50_1")
DEFAULT_R50_1_REPORT = DEFAULT_R50_1_DIR / "r50_1_information_bar_edge_redesign_report.json"
DEFAULT_R50_1_SUMMARY = DEFAULT_R50_1_DIR / "r50_1_candidate_redesign_survival_summary.csv"
DEFAULT_R50_1_TRADES = DEFAULT_R50_1_DIR / "r50_1_redesigned_alpha_replay_trades.csv"
DEFAULT_R50_1_DECISIONS = DEFAULT_R50_1_DIR / "r50_1_alpha_gate_decisions.csv"
DEFAULT_EVENT_ROWS = Path("memory/institutional_atr_geometry_on_extended_information_bars/r48_9_r9_r1_atr_extended_information_bar_geometry_rows.csv")
DEFAULT_OUTPUT_DIR = Path("memory/information_bar_edge_failure_attribution_r50_2")

REPORT_NAME = "r50_2_information_bar_edge_failure_attribution_report.json"
CONSOLE_NAME = "r50_2_console_diagnostic_summary.txt"
CANDIDATE_ATTRIBUTION_NAME = "r50_2_candidate_failure_attribution.csv"
DIRECTIONAL_DIAGNOSTICS_NAME = "r50_2_directional_signal_diagnostics.csv"
ALPHA_GATE_BREAKDOWN_NAME = "r50_2_alpha_gate_failure_breakdown.csv"
HORIZON_DIAGNOSTIC_NAME = "r50_2_horizon_diagnostic.csv"
REGIME_BREAKDOWN_NAME = "r50_2_regime_breakdown.csv"
ADVERSE_POSTMORTEM_NAME = "r50_2_adverse_selection_postmortem.csv"
SOURCE_STATUS_NAME = "r50_2_source_status.csv"
INTEGRITY_AUDIT_NAME = "r50_2_integrity_audit.csv"

EXPECTED_CANDIDATE_COUNT = 5
DIAGNOSTIC_HORIZONS = (3, 6, 12, 24)
MIN_TRADES_FOR_DIRECTION_DIAGNOSTIC = 20
NO_TUNING_REASON = "DIAGNOSTIC_ONLY_HORIZON_SENSITIVITY_NOT_PARAMETER_SELECTION"

SAFETY_FLAGS = {
    "network_used": False,
    "public_network_requests_executed": False,
    "private_endpoint_used": False,
    "signed_request_used": False,
    "account_endpoint_used": False,
    "order_endpoint_used": False,
    "withdrawal_endpoint_used": False,
    "api_key_required": False,
    "api_key_used": False,
    "order_intent_created": False,
    "paper_order_created": False,
    "real_order_created": False,
    "paper_trading_started": False,
    "live_trading": False,
    "runtime_parameters_published": False,
    "runtime_publish_allowed": False,
    "xgb_retrained": False,
    "sizing_modified": False,
    "entry_logic_changed": False,
    "exit_logic_changed": False,
    "grid_search_allowed": False,
    "threshold_tuning_allowed": False,
    "parameter_tuning_used": False,
    "new_candidate_created": False,
    "redesign_created": False,
    "orders_disabled": True,
    "orders_not_created": True,
    "paper_start_disabled": True,
}


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None or value == "":
            return default
        f = float(value)
        if math.isnan(f) or math.isinf(f):
            return default
        return f
    except Exception:
        return default


def _safe_int(value: Any, default: int = 0) -> int:
    try:
        if value is None or value == "":
            return default
        return int(float(value))
    except Exception:
        return default


def _bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "y", "pass", "passed"}
    return bool(value)


def _ensure_dir(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)


def _read_csv(path: Path) -> List[Dict[str, str]]:
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _write_csv(path: Path, rows: Sequence[Dict[str, Any]], fieldnames: Sequence[str]) -> None:
    _ensure_dir(path.parent)
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        for row in rows:
            w.writerow({k: row.get(k, "") for k in fieldnames})


def _write_json(path: Path, payload: Dict[str, Any]) -> None:
    _ensure_dir(path.parent)
    with path.open("w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, sort_keys=True)


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    with path.open(encoding="utf-8") as f:
        return json.load(f)


def _mean(values: Iterable[float], default: float = 0.0) -> float:
    xs = [x for x in values if isinstance(x, (int, float)) and not math.isnan(x) and not math.isinf(x)]
    return sum(xs) / len(xs) if xs else default


def _median(values: Iterable[float], default: float = 0.0) -> float:
    xs = [x for x in values if isinstance(x, (int, float)) and not math.isnan(x) and not math.isinf(x)]
    return statistics.median(xs) if xs else default


def _stdev(values: Iterable[float], default: float = 0.0) -> float:
    xs = [x for x in values if isinstance(x, (int, float)) and not math.isnan(x) and not math.isinf(x)]
    return statistics.pstdev(xs) if len(xs) > 1 else default


def _direction_sign(direction: str) -> int:
    d = str(direction).strip().upper()
    if d == "LONG":
        return 1
    if d == "SHORT":
        return -1
    return 0


def _candidate_key(row: Dict[str, Any]) -> Tuple[str, str, str]:
    return (str(row.get("symbol", "")), str(row.get("bar_type", "")), str(row.get("candidate_rank", "")))


def _candidate_label(row: Dict[str, Any]) -> str:
    return f"{row.get('symbol','')}:{row.get('bar_type','')}:rank{row.get('candidate_rank','')}"


def _parse_block_reasons(value: str) -> List[str]:
    if not value:
        return []
    text = str(value).strip()
    if text.startswith("[") and text.endswith("]"):
        text = text[1:-1]
    text = text.replace("'", "").replace('"', "")
    return [p.strip() for p in text.replace(";", ",").split(",") if p.strip()]


def _event_key(row: Dict[str, Any]) -> Tuple[str, str]:
    return (str(row.get("symbol", "")), str(row.get("bar_type", "")))


def _build_event_index(event_rows: Sequence[Dict[str, str]]) -> Dict[Tuple[str, str], List[Dict[str, str]]]:
    by_pair: Dict[Tuple[str, str], List[Dict[str, str]]] = defaultdict(list)
    for r in event_rows:
        if not r.get("symbol") or not r.get("bar_type"):
            continue
        by_pair[_event_key(r)].append(r)
    for k in list(by_pair.keys()):
        by_pair[k].sort(key=lambda x: (_safe_int(x.get("bar_id"), -1), _safe_int(x.get("end_time_ms"), 0)))
    return by_pair


def _horizon_price_lookup(pair_rows: Sequence[Dict[str, str]]) -> Dict[int, Dict[str, str]]:
    return {_safe_int(r.get("bar_id"), -1): r for r in pair_rows}


@dataclass
class SourceBundle:
    report: Dict[str, Any]
    summary_rows: List[Dict[str, str]]
    trade_rows: List[Dict[str, str]]
    decision_rows: List[Dict[str, str]]
    event_rows: List[Dict[str, str]]
    source_status: List[Dict[str, Any]]
    source_ready: bool
    blockers: List[str]


def load_sources(
    r50_1_report_path: Path,
    r50_1_summary_path: Path,
    r50_1_trades_path: Path,
    r50_1_decisions_path: Path,
    event_rows_path: Path,
) -> SourceBundle:
    report = _read_json(r50_1_report_path)
    summary_rows = _read_csv(r50_1_summary_path)
    trade_rows = _read_csv(r50_1_trades_path)
    decision_rows = _read_csv(r50_1_decisions_path)
    event_rows = _read_csv(event_rows_path)

    blockers: List[str] = []
    status_rows: List[Dict[str, Any]] = []

    def add_source(name: str, path: Path, present: bool, schema_passed: bool, row_count: Any, failure: str, columns: Sequence[str]) -> None:
        status_rows.append({
            "source_name": name,
            "path": str(path),
            "present": present,
            "schema_passed": schema_passed,
            "row_count": row_count,
            "failure_summary": failure,
            "columns": ",".join(columns),
        })

    report_schema = bool(report) and "r50_1_status" in report and "r50_1_passed" in report
    if not report_schema:
        blockers.append("R50_1_REPORT_MISSING_OR_INVALID")
    add_source("r50_1_report", r50_1_report_path, r50_1_report_path.exists(), report_schema, 1 if report else 0, "" if report_schema else "MISSING_OR_INVALID", list(report.keys()) if report else [])

    summary_schema = bool(summary_rows) and {"symbol", "bar_type", "candidate_rank", "pnl_gross_usd", "pnl_net_usd", "status"}.issubset(summary_rows[0].keys())
    if not summary_schema:
        blockers.append("R50_1_SUMMARY_MISSING_OR_INVALID")
    add_source("r50_1_candidate_summary", r50_1_summary_path, r50_1_summary_path.exists(), summary_schema, len(summary_rows), "" if summary_schema else "MISSING_OR_INVALID", list(summary_rows[0].keys()) if summary_rows else [])

    trades_schema = bool(trade_rows) and {"symbol", "bar_type", "candidate_rank", "direction", "pnl_gross_usd", "pnl_net_usd", "signal_bar_id", "execution_vwap", "exit_price"}.issubset(trade_rows[0].keys())
    if not trades_schema:
        blockers.append("R50_1_TRADES_MISSING_OR_INVALID")
    add_source("r50_1_replay_trades", r50_1_trades_path, r50_1_trades_path.exists(), trades_schema, len(trade_rows), "" if trades_schema else "MISSING_OR_INVALID", list(trade_rows[0].keys()) if trade_rows else [])

    decisions_schema = bool(decision_rows) and {"symbol", "bar_type", "candidate_rank", "direction", "alpha_gate_passed", "block_reason", "ofi_score", "fracdiff_score", "volatility_regime_score"}.issubset(decision_rows[0].keys())
    if not decisions_schema:
        blockers.append("R50_1_ALPHA_GATE_DECISIONS_MISSING_OR_INVALID")
    add_source("r50_1_alpha_gate_decisions", r50_1_decisions_path, r50_1_decisions_path.exists(), decisions_schema, len(decision_rows), "" if decisions_schema else "MISSING_OR_INVALID", list(decision_rows[0].keys()) if decision_rows else [])

    event_schema = bool(event_rows) and {"symbol", "bar_type", "bar_id", "close"}.issubset(event_rows[0].keys())
    if not event_schema:
        blockers.append("EVENT_ROWS_MISSING_OR_INVALID")
    add_source("event_rows_for_horizon_diagnostics", event_rows_path, event_rows_path.exists(), event_schema, len(event_rows), "" if event_schema else "MISSING_OR_INVALID", list(event_rows[0].keys()) if event_rows else [])

    candidate_count = len({(r.get("symbol"), r.get("bar_type"), r.get("candidate_rank")) for r in summary_rows}) if summary_rows else 0
    if candidate_count != EXPECTED_CANDIDATE_COUNT:
        blockers.append(f"EXPECTED_5_CANDIDATES_FOUND_{candidate_count}")

    return SourceBundle(
        report=report,
        summary_rows=summary_rows,
        trade_rows=trade_rows,
        decision_rows=decision_rows,
        event_rows=event_rows,
        source_status=status_rows,
        source_ready=(not blockers),
        blockers=blockers,
    )


def candidate_failure_attribution(summary_rows: Sequence[Dict[str, str]], trade_rows: Sequence[Dict[str, str]], decision_rows: Sequence[Dict[str, str]]) -> List[Dict[str, Any]]:
    trades_by_key: Dict[Tuple[str, str, str], List[Dict[str, str]]] = defaultdict(list)
    decisions_by_key: Dict[Tuple[str, str, str], List[Dict[str, str]]] = defaultdict(list)
    for t in trade_rows:
        trades_by_key[_candidate_key(t)].append(t)
    for d in decision_rows:
        decisions_by_key[_candidate_key(d)].append(d)

    rows: List[Dict[str, Any]] = []
    for s in summary_rows:
        key = _candidate_key(s)
        trades = trades_by_key.get(key, [])
        decisions = decisions_by_key.get(key, [])
        pnl_gross = _safe_float(s.get("pnl_gross_usd"))
        pnl_net = _safe_float(s.get("pnl_net_usd"))
        cost_drag = _safe_float(s.get("cost_drag_percent"))
        gross_win = _safe_float(s.get("gross_win_rate_percent"))
        net_win = _safe_float(s.get("post_cost_net_win_rate_percent"))
        trade_count = _safe_int(s.get("trade_count"))
        gate_count = len(decisions)
        gate_pass = sum(1 for d in decisions if _bool(d.get("alpha_gate_passed")))
        pass_rate = 100.0 * gate_pass / gate_count if gate_count else 0.0
        gross_loss_share = 100.0 * sum(1 for t in trades if _safe_float(t.get("pnl_gross_usd")) < 0) / len(trades) if trades else 0.0
        avg_alpha_conf = _mean(_safe_float(t.get("alpha_confidence")) for t in trades)
        avg_expected_move = _mean(_safe_float(t.get("expected_move_bps")) for t in trades)
        avg_cost_drag_expected = _mean(_safe_float(t.get("expected_cost_drag_percent")) for t in trades)
        avg_fill_probability = _mean(_safe_float(t.get("maker_fill_probability")) for t in trades)
        avg_adverse = _mean(_safe_float(t.get("adverse_selection_score")) for t in trades)
        root_cause = "UNKNOWN"
        if pnl_gross < 0:
            root_cause = "DIRECTIONAL_ALPHA_INVERSION_OR_LAG"
        elif pnl_gross >= 0 and pnl_net < 0 and cost_drag > 20.0:
            root_cause = "COST_DRAG_STILL_DOMINANT"
        elif pnl_net >= 0 and cost_drag > 20.0:
            root_cause = "MARGINAL_EDGE_TOO_SMALL_FOR_FRICTION"
        elif trade_count < 20:
            root_cause = "TOO_FEW_TRADES_AFTER_FILTERS"
        rows.append({
            "symbol": s.get("symbol"),
            "bar_type": s.get("bar_type"),
            "candidate_rank": s.get("candidate_rank"),
            "candidate_name": s.get("candidate_name"),
            "source_candidate_name": s.get("source_candidate_name", ""),
            "trade_count": trade_count,
            "alpha_gate_decisions": gate_count,
            "alpha_gate_pass_count": gate_pass,
            "alpha_gate_pass_rate_percent": round(pass_rate, 6),
            "gross_win_rate_percent": gross_win,
            "post_cost_net_win_rate_percent": net_win,
            "pnl_gross_usd": pnl_gross,
            "friction_total_usd": _safe_float(s.get("friction_total_usd")),
            "pnl_net_usd": pnl_net,
            "cost_drag_percent": cost_drag,
            "gross_loss_share_percent": round(gross_loss_share, 6),
            "avg_alpha_confidence_on_trades": round(avg_alpha_conf, 10),
            "avg_expected_move_bps_on_trades": round(avg_expected_move, 10),
            "avg_expected_cost_drag_percent_on_trades": round(avg_cost_drag_expected, 10),
            "avg_maker_fill_probability_on_trades": round(avg_fill_probability, 10),
            "avg_adverse_selection_score_on_trades": round(avg_adverse, 10),
            "failure_status": s.get("status"),
            "primary_root_cause": root_cause,
            "redesign_allowed": False,
            "threshold_tuning_allowed": False,
            "runtime_publish_allowed": False,
        })
    return rows


def directional_signal_diagnostics(trade_rows: Sequence[Dict[str, str]]) -> List[Dict[str, Any]]:
    grouped: Dict[Tuple[str, str, str, str], List[Dict[str, str]]] = defaultdict(list)
    for t in trade_rows:
        grouped[(_candidate_key(t) + (str(t.get("direction", "")),))].append(t)
    rows: List[Dict[str, Any]] = []
    for (sym, bt, rank, direction), trades in sorted(grouped.items()):
        pnls_gross = [_safe_float(t.get("pnl_gross_usd")) for t in trades]
        pnls_net = [_safe_float(t.get("pnl_net_usd")) for t in trades]
        wins_gross = sum(1 for x in pnls_gross if x > 0)
        wins_net = sum(1 for x in pnls_net if x > 0)
        avg_ofi = _mean(_safe_float(t.get("ofi_score")) for t in trades)
        avg_frac = _mean(_safe_float(t.get("fracdiff_score")) for t in trades)
        avg_vol = _mean(_safe_float(t.get("volatility_regime_score")) for t in trades)
        # An OFI inversion proxy: direction and OFI agree, but gross outcome loses.
        inverted = 0
        aligned = 0
        for t in trades:
            ds = _direction_sign(t.get("direction"))
            ofi = _safe_float(t.get("ofi_score"))
            if ds and ofi * ds > 0:
                aligned += 1
                if _safe_float(t.get("pnl_gross_usd")) < 0:
                    inverted += 1
        inv_rate = 100.0 * inverted / aligned if aligned else 0.0
        edge_status = "DIRECTIONAL_EDGE_PRESENT" if sum(pnls_gross) > 0 and len(trades) >= MIN_TRADES_FOR_DIRECTION_DIAGNOSTIC else "DIRECTIONAL_EDGE_ABSENT"
        if inv_rate >= 55.0:
            edge_status = "OFI_DIRECTION_INVERSION_SUSPECTED"
        rows.append({
            "symbol": sym,
            "bar_type": bt,
            "candidate_rank": rank,
            "direction": direction,
            "trade_count": len(trades),
            "gross_win_rate_percent": round(100.0 * wins_gross / len(trades), 6) if trades else 0.0,
            "net_win_rate_percent": round(100.0 * wins_net / len(trades), 6) if trades else 0.0,
            "pnl_gross_usd": round(sum(pnls_gross), 6),
            "pnl_net_usd": round(sum(pnls_net), 6),
            "avg_ofi_score": round(avg_ofi, 10),
            "avg_fracdiff_score": round(avg_frac, 10),
            "avg_volatility_regime_score": round(avg_vol, 10),
            "ofi_aligned_trade_count": aligned,
            "ofi_aligned_losing_trade_count": inverted,
            "ofi_inversion_rate_percent": round(inv_rate, 6),
            "directional_diagnostic": edge_status,
        })
    return rows


def alpha_gate_failure_breakdown(decision_rows: Sequence[Dict[str, str]]) -> List[Dict[str, Any]]:
    grouped: Dict[Tuple[str, str, str], List[Dict[str, str]]] = defaultdict(list)
    for d in decision_rows:
        grouped[_candidate_key(d)].append(d)
    rows: List[Dict[str, Any]] = []
    for key, decisions in sorted(grouped.items()):
        reason_counter: Counter[str] = Counter()
        passed = 0
        for d in decisions:
            if _bool(d.get("alpha_gate_passed")):
                passed += 1
            for reason in _parse_block_reasons(d.get("block_reason", "")):
                reason_counter[reason] += 1
        total = len(decisions)
        for reason, count in reason_counter.most_common():
            rows.append({
                "symbol": key[0],
                "bar_type": key[1],
                "candidate_rank": key[2],
                "alpha_gate_decisions": total,
                "alpha_gate_pass_count": passed,
                "block_reason": reason,
                "block_count": count,
                "block_share_percent": round(100.0 * count / total, 6) if total else 0.0,
                "diagnostic_only": True,
            })
        if not reason_counter:
            rows.append({
                "symbol": key[0],
                "bar_type": key[1],
                "candidate_rank": key[2],
                "alpha_gate_decisions": total,
                "alpha_gate_pass_count": passed,
                "block_reason": "NO_BLOCK_REASON_OBSERVED",
                "block_count": 0,
                "block_share_percent": 0.0,
                "diagnostic_only": True,
            })
    return rows


def horizon_diagnostics(trade_rows: Sequence[Dict[str, str]], event_rows: Sequence[Dict[str, str]]) -> List[Dict[str, Any]]:
    by_pair = _build_event_index(event_rows)
    lookup_by_pair: Dict[Tuple[str, str], Dict[int, Dict[str, str]]] = {k: _horizon_price_lookup(v) for k, v in by_pair.items()}
    grouped_results: Dict[Tuple[str, str, str, int], List[float]] = defaultdict(list)
    grouped_counts: Dict[Tuple[str, str, str, int], int] = defaultdict(int)

    for t in trade_rows:
        sym = str(t.get("symbol"))
        bt = str(t.get("bar_type"))
        rank = str(t.get("candidate_rank"))
        signal_id = _safe_int(t.get("signal_bar_id"), -1)
        decision_price = _safe_float(t.get("decision_price"), _safe_float(t.get("execution_vwap")))
        qty = _safe_float(t.get("simulated_size_quantity"), 0.0)
        direction_sign = _direction_sign(t.get("direction"))
        if signal_id < 0 or decision_price <= 0 or qty <= 0 or direction_sign == 0:
            continue
        lookup = lookup_by_pair.get((sym, bt), {})
        for horizon in DIAGNOSTIC_HORIZONS:
            target_id = signal_id + horizon
            r = lookup.get(target_id)
            if not r:
                continue
            close_price = _safe_float(r.get("close"), 0.0)
            pnl = (close_price - decision_price) * qty * direction_sign
            grouped_results[(sym, bt, rank, horizon)].append(pnl)
            grouped_counts[(sym, bt, rank, horizon)] += 1

    rows: List[Dict[str, Any]] = []
    for (sym, bt, rank, horizon), pnls in sorted(grouped_results.items()):
        wins = sum(1 for p in pnls if p > 0)
        rows.append({
            "symbol": sym,
            "bar_type": bt,
            "candidate_rank": rank,
            "diagnostic_horizon_event_bars": horizon,
            "diagnostic_trade_count": len(pnls),
            "diagnostic_gross_win_rate_percent": round(100.0 * wins / len(pnls), 6) if pnls else 0.0,
            "diagnostic_pnl_gross_usd": round(sum(pnls), 6),
            "diagnostic_avg_pnl_gross_usd": round(_mean(pnls), 10),
            "diagnostic_pnl_stdev_usd": round(_stdev(pnls), 10),
            "horizon_diagnostic_only": True,
            "no_tuning_reason": NO_TUNING_REASON,
            "selected_for_runtime": False,
        })
    return rows


def regime_breakdown(trade_rows: Sequence[Dict[str, str]]) -> List[Dict[str, Any]]:
    def bucket(row: Dict[str, str]) -> str:
        v = _safe_float(row.get("volatility_regime_score"), 0.0)
        if v >= 0.80:
            return "HIGH_VOLATILITY_CONFIRMATION"
        if v >= 0.55:
            return "MID_VOLATILITY_CONFIRMATION"
        return "LOW_OR_UNCONFIRMED_VOLATILITY"

    grouped: Dict[Tuple[str, str, str, str], List[Dict[str, str]]] = defaultdict(list)
    for t in trade_rows:
        grouped[_candidate_key(t) + (bucket(t),)].append(t)

    rows: List[Dict[str, Any]] = []
    for (sym, bt, rank, reg), trades in sorted(grouped.items()):
        gross = [_safe_float(t.get("pnl_gross_usd")) for t in trades]
        net = [_safe_float(t.get("pnl_net_usd")) for t in trades]
        rows.append({
            "symbol": sym,
            "bar_type": bt,
            "candidate_rank": rank,
            "volatility_regime_bucket": reg,
            "trade_count": len(trades),
            "gross_win_rate_percent": round(100.0 * sum(1 for x in gross if x > 0) / len(gross), 6) if gross else 0.0,
            "net_win_rate_percent": round(100.0 * sum(1 for x in net if x > 0) / len(net), 6) if net else 0.0,
            "pnl_gross_usd": round(sum(gross), 6),
            "pnl_net_usd": round(sum(net), 6),
            "avg_alpha_confidence": round(_mean(_safe_float(t.get("alpha_confidence")) for t in trades), 10),
            "avg_expected_move_bps": round(_mean(_safe_float(t.get("expected_move_bps")) for t in trades), 10),
            "regime_failure_suspected": sum(gross) < 0,
        })
    return rows


def adverse_selection_postmortem(trade_rows: Sequence[Dict[str, str]]) -> List[Dict[str, Any]]:
    grouped: Dict[Tuple[str, str, str], List[Dict[str, str]]] = defaultdict(list)
    for t in trade_rows:
        grouped[_candidate_key(t)].append(t)
    rows: List[Dict[str, Any]] = []
    for key, trades in sorted(grouped.items()):
        adverse_scores = [_safe_float(t.get("adverse_selection_score"), 0.0) for t in trades]
        fill_probs = [_safe_float(t.get("maker_fill_probability"), 0.0) for t in trades]
        adverse_costs = [_safe_float(t.get("adverse_selection_cost_usd"), 0.0) for t in trades]
        losses = [t for t in trades if _safe_float(t.get("pnl_gross_usd")) < 0]
        high_adverse_losses = [t for t in losses if _safe_float(t.get("adverse_selection_score")) >= 0.50]
        low_fill_losses = [t for t in losses if _safe_float(t.get("maker_fill_probability")) < 0.65]
        rows.append({
            "symbol": key[0],
            "bar_type": key[1],
            "candidate_rank": key[2],
            "trade_count": len(trades),
            "avg_adverse_selection_score": round(_mean(adverse_scores), 10),
            "median_adverse_selection_score": round(_median(adverse_scores), 10),
            "avg_maker_fill_probability": round(_mean(fill_probs), 10),
            "median_maker_fill_probability": round(_median(fill_probs), 10),
            "adverse_selection_cost_usd": round(sum(adverse_costs), 6),
            "gross_losing_trade_count": len(losses),
            "high_adverse_losing_trade_count": len(high_adverse_losses),
            "low_fill_probability_losing_trade_count": len(low_fill_losses),
            "high_adverse_loss_share_percent": round(100.0 * len(high_adverse_losses) / len(losses), 6) if losses else 0.0,
            "low_fill_loss_share_percent": round(100.0 * len(low_fill_losses) / len(losses), 6) if losses else 0.0,
            "maker_adverse_selection_failure_suspected": bool(losses and (len(high_adverse_losses) / len(losses) >= 0.35 or len(low_fill_losses) / len(losses) >= 0.35)),
        })
    return rows


def build_integrity_audit(bundle: SourceBundle, report: Dict[str, Any]) -> List[Dict[str, Any]]:
    checks = [
        ("r50_1_report_loaded", bool(bundle.report), ""),
        ("r50_1_failure_loaded", bundle.report.get("r50_1_passed") is False or str(bundle.report.get("r50_1_passed", "")).lower() == "false", "r50.2 expects failed/held r50.1 for attribution"),
        ("summary_loaded", bool(bundle.summary_rows), ""),
        ("trade_log_loaded", bool(bundle.trade_rows), ""),
        ("alpha_gate_decisions_loaded", bool(bundle.decision_rows), ""),
        ("event_rows_loaded_for_horizon_diagnostic", bool(bundle.event_rows), ""),
        ("candidate_count_exactly_five", report.get("candidate_count") == EXPECTED_CANDIDATE_COUNT, ""),
        ("diagnostic_only_no_redesign", report.get("redesign_created") is False, ""),
        ("no_tuning", report.get("grid_search_allowed") is False and report.get("threshold_tuning_allowed") is False and report.get("parameter_tuning_used") is False, ""),
        ("no_runtime_publish", report.get("runtime_publish_allowed") is False and report.get("runtime_parameters_published") is False, ""),
        ("orders_not_created", report.get("orders_not_created") is True and report.get("order_intent_created") is False, ""),
        ("paper_start_disabled", report.get("paper_start_disabled") is True and report.get("paper_trading_started") is False, ""),
        ("private_endpoint_not_used", report.get("private_endpoint_used") is False, ""),
        ("directional_signal_diagnostics_created", report.get("directional_signal_diagnostics_created") is True, ""),
        ("ofi_inversion_diagnostic_created", report.get("ofi_inversion_diagnostic_created") is True, ""),
        ("fracdiff_lag_diagnostic_created", report.get("fracdiff_lag_diagnostic_created") is True, ""),
        ("horizon_diagnostic_only_created", report.get("horizon_diagnostic_only_created") is True, ""),
        ("regime_breakdown_created", report.get("regime_breakdown_created") is True, ""),
        ("adverse_selection_postmortem_created", report.get("adverse_selection_postmortem_created") is True, ""),
    ]
    return [{"check_name": name, "passed": bool(ok), "failure_summary": "" if ok else detail} for name, ok, detail in checks]


def build_console(report: Dict[str, Any], candidate_rows: Sequence[Dict[str, Any]]) -> str:
    lines = [
        f"r50_2_status={report['r50_2_status']}",
        f"r50_2_decision={report['r50_2_decision']}",
        f"version={VERSION}",
        "--- DIAGNOSTIC CONSTRAINTS ---",
        "diagnostic_mode=FAILURE_ATTRIBUTION_ONLY",
        "redesign_created=False",
        "grid_search_allowed=False",
        "threshold_tuning_allowed=False",
        "network_used=False",
        "orders_disabled=True",
        "paper_start_disabled=True",
        "--- SOURCE METRICS ---",
        f"candidate_count={report.get('candidate_count', 0)}",
        f"trade_count_loaded={report.get('trade_count_loaded', 0)}",
        f"alpha_gate_decisions_loaded={report.get('alpha_gate_decisions_loaded', 0)}",
        f"event_rows_loaded={report.get('event_rows_loaded', 0)}",
        "--- PRIMARY FAILURE ATTRIBUTION ---",
    ]
    for idx, row in enumerate(candidate_rows, 1):
        lines.extend([
            f"--- CANDIDATE {idx} ({row.get('candidate_name')}) ---",
            f"symbol={row.get('symbol')}",
            f"bar_type={row.get('bar_type')}",
            f"trade_count={row.get('trade_count')}",
            f"pnl_gross_usd={row.get('pnl_gross_usd')}",
            f"pnl_net_usd={row.get('pnl_net_usd')}",
            f"cost_drag_percent={row.get('cost_drag_percent')}",
            f"primary_root_cause={row.get('primary_root_cause')}",
        ])
    lines.extend([
        "--- FINAL VERDICT ---",
        f"blocker_count={report.get('blocker_count', 0)}",
        f"r50_2_passed={report.get('r50_2_passed')}",
        f"next_step_allowed={report.get('next_step_allowed')}",
    ])
    return "\n".join(lines) + "\n"


def run_information_bar_edge_failure_attribution(
    r50_1_report_path: Path = DEFAULT_R50_1_REPORT,
    r50_1_summary_path: Path = DEFAULT_R50_1_SUMMARY,
    r50_1_trades_path: Path = DEFAULT_R50_1_TRADES,
    r50_1_decisions_path: Path = DEFAULT_R50_1_DECISIONS,
    event_rows_path: Path = DEFAULT_EVENT_ROWS,
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    overwrite_output: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    _ensure_dir(output_dir)
    if any(output_dir.iterdir()) and not overwrite_output:
        raise FileExistsError(f"Output directory is not empty: {output_dir}. Use --overwrite-output.")

    bundle = load_sources(r50_1_report_path, r50_1_summary_path, r50_1_trades_path, r50_1_decisions_path, event_rows_path)

    candidate_rows = candidate_failure_attribution(bundle.summary_rows, bundle.trade_rows, bundle.decision_rows) if bundle.summary_rows and bundle.trade_rows else []
    directional_rows = directional_signal_diagnostics(bundle.trade_rows) if bundle.trade_rows else []
    gate_rows = alpha_gate_failure_breakdown(bundle.decision_rows) if bundle.decision_rows else []
    horizon_rows = horizon_diagnostics(bundle.trade_rows, bundle.event_rows) if bundle.trade_rows and bundle.event_rows else []
    regime_rows = regime_breakdown(bundle.trade_rows) if bundle.trade_rows else []
    adverse_rows = adverse_selection_postmortem(bundle.trade_rows) if bundle.trade_rows else []

    # Aggregate diagnostic flags.
    candidate_count = len({(r.get("symbol"), r.get("bar_type"), str(r.get("candidate_rank"))) for r in candidate_rows})
    gross_negative_count = sum(1 for r in candidate_rows if _safe_float(r.get("pnl_gross_usd")) < 0)
    killed_by_direction_count = sum(1 for r in candidate_rows if r.get("primary_root_cause") == "DIRECTIONAL_ALPHA_INVERSION_OR_LAG")
    high_ofi_inversion_rows = [r for r in directional_rows if _safe_float(r.get("ofi_inversion_rate_percent")) >= 55.0]
    fracdiff_lag_suspected = any(_safe_float(r.get("avg_fracdiff_score")) >= 0.7 and _safe_float(r.get("pnl_gross_usd")) < 0 for r in directional_rows)
    adverse_suspected = any(_bool(r.get("maker_adverse_selection_failure_suspected")) for r in adverse_rows)

    source_ready = bundle.source_ready
    blockers = list(bundle.blockers)
    if not source_ready:
        decision = "EDGE_FAILURE_ATTRIBUTION_BLOCKED_SOURCE_CONTRACT_NO_RUNTIME_CHANGE"
        next_step = "SOURCE_CONTRACT_REPAIR_REQUIRED"
        passed = False
    else:
        # This step passes as diagnostic if it generated all required attribution layers.
        required_layers_ready = bool(candidate_rows and directional_rows and gate_rows and horizon_rows and regime_rows and adverse_rows)
        if required_layers_ready:
            decision = "EDGE_FAILURE_ATTRIBUTION_READY_FOR_REDESIGN_ITERATION_REVIEW_NO_RUNTIME_CHANGE"
            next_step = "R50_3_EDGE_REDESIGN_ITERATION_ALLOWED_AFTER_OPERATOR_REVIEW"
            passed = True
        else:
            decision = "EDGE_FAILURE_ATTRIBUTION_INCOMPLETE_NO_RUNTIME_CHANGE"
            next_step = "ATTRIBUTION_REPAIR_REQUIRED"
            passed = False
            blockers.append("REQUIRED_ATTRIBUTION_LAYER_MISSING")

    report: Dict[str, Any] = {
        "step_name": STEP_NAME,
        "version": VERSION,
        "r50_2_status": "INFORMATION_BAR_EDGE_FAILURE_ATTRIBUTION_COMPLETED",
        "r50_2_decision": decision,
        "r50_2_passed": passed,
        "diagnostic_only": True,
        "failure_attribution_only": True,
        "redesign_created": False,
        "new_candidate_created": False,
        "candidate_count": candidate_count,
        "expected_candidate_count": EXPECTED_CANDIDATE_COUNT,
        "trade_count_loaded": len(bundle.trade_rows),
        "alpha_gate_decisions_loaded": len(bundle.decision_rows),
        "event_rows_loaded": len(bundle.event_rows),
        "source_ready": source_ready,
        "source_blocker_count": len(bundle.blockers),
        "source_blockers": bundle.blockers,
        "blocker_count": len(blockers),
        "blocker_summary": blockers,
        "r50_1_report_loaded": bool(bundle.report),
        "r50_1_passed_source_value": bundle.report.get("r50_1_passed"),
        "gross_negative_candidate_count": gross_negative_count,
        "directional_alpha_failure_candidate_count": killed_by_direction_count,
        "ofi_inversion_suspected_row_count": len(high_ofi_inversion_rows),
        "fracdiff_lag_suspected": fracdiff_lag_suspected,
        "maker_adverse_selection_failure_suspected": adverse_suspected,
        "directional_signal_diagnostics_created": bool(directional_rows),
        "ofi_inversion_diagnostic_created": bool(directional_rows),
        "fracdiff_lag_diagnostic_created": bool(directional_rows),
        "horizon_diagnostic_only_created": bool(horizon_rows),
        "regime_breakdown_created": bool(regime_rows),
        "adverse_selection_postmortem_created": bool(adverse_rows),
        "alpha_gate_failure_breakdown_created": bool(gate_rows),
        "no_redesign_yet": True,
        "no_tuning": True,
        "next_step_allowed": next_step,
        "report_path": str(output_dir / REPORT_NAME),
        "console_summary_path": str(output_dir / CONSOLE_NAME),
        "candidate_attribution_path": str(output_dir / CANDIDATE_ATTRIBUTION_NAME),
        "directional_diagnostics_path": str(output_dir / DIRECTIONAL_DIAGNOSTICS_NAME),
        "alpha_gate_breakdown_path": str(output_dir / ALPHA_GATE_BREAKDOWN_NAME),
        "horizon_diagnostic_path": str(output_dir / HORIZON_DIAGNOSTIC_NAME),
        "regime_breakdown_path": str(output_dir / REGIME_BREAKDOWN_NAME),
        "adverse_postmortem_path": str(output_dir / ADVERSE_POSTMORTEM_NAME),
        "source_status_path": str(output_dir / SOURCE_STATUS_NAME),
        "integrity_audit_path": str(output_dir / INTEGRITY_AUDIT_NAME),
        **SAFETY_FLAGS,
    }

    integrity_rows = build_integrity_audit(bundle, report)
    audit_failure_count = sum(1 for r in integrity_rows if not _bool(r.get("passed")))
    report["contract_audit_failure_count"] = audit_failure_count
    if audit_failure_count:
        report["r50_2_passed"] = False
        report["r50_2_decision"] = "EDGE_FAILURE_ATTRIBUTION_FAILED_INTEGRITY_AUDIT_NO_RUNTIME_CHANGE"
        report["next_step_allowed"] = "ATTRIBUTION_REPAIR_REQUIRED"
        report["blocker_summary"] = list(report.get("blocker_summary", [])) + ["INTEGRITY_AUDIT_FAILURES_PRESENT"]
        report["blocker_count"] = len(report["blocker_summary"])

    _write_json(output_dir / REPORT_NAME, report)
    (output_dir / CONSOLE_NAME).write_text(build_console(report, candidate_rows), encoding="utf-8")

    _write_csv(output_dir / CANDIDATE_ATTRIBUTION_NAME, candidate_rows, [
        "symbol", "bar_type", "candidate_rank", "candidate_name", "source_candidate_name", "trade_count",
        "alpha_gate_decisions", "alpha_gate_pass_count", "alpha_gate_pass_rate_percent", "gross_win_rate_percent",
        "post_cost_net_win_rate_percent", "pnl_gross_usd", "friction_total_usd", "pnl_net_usd", "cost_drag_percent",
        "gross_loss_share_percent", "avg_alpha_confidence_on_trades", "avg_expected_move_bps_on_trades",
        "avg_expected_cost_drag_percent_on_trades", "avg_maker_fill_probability_on_trades",
        "avg_adverse_selection_score_on_trades", "failure_status", "primary_root_cause", "redesign_allowed",
        "threshold_tuning_allowed", "runtime_publish_allowed",
    ])
    _write_csv(output_dir / DIRECTIONAL_DIAGNOSTICS_NAME, directional_rows, [
        "symbol", "bar_type", "candidate_rank", "direction", "trade_count", "gross_win_rate_percent", "net_win_rate_percent",
        "pnl_gross_usd", "pnl_net_usd", "avg_ofi_score", "avg_fracdiff_score", "avg_volatility_regime_score",
        "ofi_aligned_trade_count", "ofi_aligned_losing_trade_count", "ofi_inversion_rate_percent", "directional_diagnostic",
    ])
    _write_csv(output_dir / ALPHA_GATE_BREAKDOWN_NAME, gate_rows, [
        "symbol", "bar_type", "candidate_rank", "alpha_gate_decisions", "alpha_gate_pass_count", "block_reason", "block_count", "block_share_percent", "diagnostic_only",
    ])
    _write_csv(output_dir / HORIZON_DIAGNOSTIC_NAME, horizon_rows, [
        "symbol", "bar_type", "candidate_rank", "diagnostic_horizon_event_bars", "diagnostic_trade_count", "diagnostic_gross_win_rate_percent",
        "diagnostic_pnl_gross_usd", "diagnostic_avg_pnl_gross_usd", "diagnostic_pnl_stdev_usd", "horizon_diagnostic_only", "no_tuning_reason", "selected_for_runtime",
    ])
    _write_csv(output_dir / REGIME_BREAKDOWN_NAME, regime_rows, [
        "symbol", "bar_type", "candidate_rank", "volatility_regime_bucket", "trade_count", "gross_win_rate_percent", "net_win_rate_percent",
        "pnl_gross_usd", "pnl_net_usd", "avg_alpha_confidence", "avg_expected_move_bps", "regime_failure_suspected",
    ])
    _write_csv(output_dir / ADVERSE_POSTMORTEM_NAME, adverse_rows, [
        "symbol", "bar_type", "candidate_rank", "trade_count", "avg_adverse_selection_score", "median_adverse_selection_score",
        "avg_maker_fill_probability", "median_maker_fill_probability", "adverse_selection_cost_usd", "gross_losing_trade_count",
        "high_adverse_losing_trade_count", "low_fill_probability_losing_trade_count", "high_adverse_loss_share_percent",
        "low_fill_loss_share_percent", "maker_adverse_selection_failure_suspected",
    ])
    _write_csv(output_dir / SOURCE_STATUS_NAME, bundle.source_status, ["source_name", "path", "present", "schema_passed", "row_count", "failure_summary", "columns"])
    _write_csv(output_dir / INTEGRITY_AUDIT_NAME, integrity_rows, ["check_name", "passed", "failure_summary"])

    if progress:
        print(f"r50_2_status={report['r50_2_status']}")
        print(f"r50_2_decision={report['r50_2_decision']}")
        print(f"version={VERSION}")
        print("--- DIAGNOSTIC METRICS ---")
        print(f"candidate_count={report['candidate_count']}")
        print(f"trade_count_loaded={report['trade_count_loaded']}")
        print(f"alpha_gate_decisions_loaded={report['alpha_gate_decisions_loaded']}")
        print(f"gross_negative_candidate_count={report['gross_negative_candidate_count']}")
        print(f"directional_alpha_failure_candidate_count={report['directional_alpha_failure_candidate_count']}")
        print(f"ofi_inversion_suspected_row_count={report['ofi_inversion_suspected_row_count']}")
        print(f"fracdiff_lag_suspected={report['fracdiff_lag_suspected']}")
        print(f"maker_adverse_selection_failure_suspected={report['maker_adverse_selection_failure_suspected']}")
        print("--- FINAL VERDICT ---")
        print(f"blocker_count={report['blocker_count']}")
        print(f"r50_2_passed={report['r50_2_passed']}")
        print(f"next_step_allowed={report['next_step_allowed']}")

    return report


def main(argv: Optional[Sequence[str]] = None) -> Dict[str, Any]:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--r50-1-report", default=str(DEFAULT_R50_1_REPORT))
    parser.add_argument("--r50-1-summary", default=str(DEFAULT_R50_1_SUMMARY))
    parser.add_argument("--r50-1-trades", default=str(DEFAULT_R50_1_TRADES))
    parser.add_argument("--r50-1-decisions", default=str(DEFAULT_R50_1_DECISIONS))
    parser.add_argument("--event-rows", default=str(DEFAULT_EVENT_ROWS))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite-output", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args(argv)
    return run_information_bar_edge_failure_attribution(
        r50_1_report_path=Path(args.r50_1_report),
        r50_1_summary_path=Path(args.r50_1_summary),
        r50_1_trades_path=Path(args.r50_1_trades),
        r50_1_decisions_path=Path(args.r50_1_decisions),
        event_rows_path=Path(args.event_rows),
        output_dir=Path(args.output_dir),
        overwrite_output=args.overwrite_output,
        progress=args.progress,
    )


if __name__ == "__main__":
    main()
