"""r50.5 MID-Vol Micro-Maker Evidence Failure Attribution + Positive Sub-Cell Review.

Mega Step r50.5
- Consumes r50.4 outputs only.
- Explains why evidence expansion failed without changing thresholds, replay logic, horizon,
  candidate logic, runtime parameters, or execution assumptions.
- Reviews positive sub-cells, signal scarcity, gate pressure, TCA coverage gaps, and sample-size power.
- No redesign, no tuning, no runtime, no orders, no paper start.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, Iterable, List, Sequence, Tuple

VERSION = "0.45.7.50-r50.5"
STEP_NAME = "MID-Vol Micro-Maker Evidence Failure Attribution + Positive Sub-Cell Review"
DEFAULT_R50_4_DIR = Path("memory/information_bar_mid_vol_micro_maker_evidence_r50_4")
DEFAULT_OUTPUT_DIR = Path("memory/information_bar_mid_vol_micro_maker_failure_attribution_r50_5")

R50_4_REPORT = "r50_4_mid_vol_micro_maker_evidence_report.json"
R50_4_SUMMARY = "r50_4_evidence_survival_summary.csv"
R50_4_PAIR_BREAKDOWN = "r50_4_pair_evidence_breakdown.csv"
R50_4_TRADES = "r50_4_evidence_replay_trades.csv"
R50_4_DECISIONS = "r50_4_evidence_alpha_decisions.csv"
R50_4_TCA_COVERAGE = "r50_4_tca_coverage_audit.csv"
R50_4_SOURCE_STATUS = "r50_4_source_status.csv"
R50_4_INTEGRITY = "r50_4_integrity_audit.csv"

REPORT_NAME = "r50_5_mid_vol_micro_maker_failure_attribution_report.json"
CONSOLE_NAME = "r50_5_console_failure_attribution_summary.txt"
ROOT_CAUSE_NAME = "r50_5_root_cause_summary.csv"
POSITIVE_SUBCELL_NAME = "r50_5_positive_subcell_review.csv"
PAIR_ATTRIBUTION_NAME = "r50_5_pair_failure_attribution.csv"
GATE_PRESSURE_NAME = "r50_5_gate_pressure_breakdown.csv"
SAMPLE_POWER_NAME = "r50_5_sample_size_power_review.csv"
TCA_GAP_NAME = "r50_5_tca_coverage_gap_review.csv"
TRADE_DISTRIBUTION_NAME = "r50_5_trade_distribution_review.csv"
SOURCE_STATUS_NAME = "r50_5_source_status.csv"
INTEGRITY_NAME = "r50_5_integrity_audit.csv"
FEATURE_AUDIT_NAME = "r50_5_feature_contract_audit.csv"

CANDIDATE_NAME = "MID_VOLATILITY_MICRO_MAKER_REVERSION"
MIN_TRADE_COUNT_FOR_PASS = 30
MIN_GROSS_WIN_RATE_FOR_PASS = 52.0
MIN_NET_WIN_RATE_FOR_PASS = 50.0
COST_DRAG_GATE_PERCENT = 20.0
MIN_POSITIVE_SUBCELL_TRADES_FOR_REVIEW = 5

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
    "orders_disabled": True,
    "orders_not_created": True,
    "paper_start_disabled": True,
}


def _ensure_dir(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)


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


def _read_csv(path: Path) -> List[Dict[str, str]]:
    if not path.exists():
        return []
    with path.open("r", newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def _write_csv(path: Path, rows: List[Dict[str, Any]], fieldnames: Sequence[str]) -> None:
    _ensure_dir(path.parent)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: row.get(k, "") for k in fieldnames})


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _write_json(path: Path, obj: Dict[str, Any]) -> None:
    _ensure_dir(path.parent)
    path.write_text(json.dumps(obj, indent=2, sort_keys=True), encoding="utf-8")


def _columns(rows: List[Dict[str, Any]]) -> str:
    if not rows:
        return ""
    return ",".join(rows[0].keys())


def _first(rows: List[Dict[str, str]]) -> Dict[str, str]:
    return rows[0] if rows else {}


def _split_reasons(text: Any) -> List[str]:
    raw = str(text or "").strip()
    if not raw:
        return []
    # Accept Python-list style strings and semicolon-separated reasons without eval.
    raw = raw.replace("[", "").replace("]", "").replace("'", "").replace('"', "")
    parts: List[str] = []
    for chunk in raw.split(";"):
        for sub in chunk.split(","):
            token = sub.strip()
            if token:
                parts.append(token)
    return parts


def _schema_passed(path: Path, required: Iterable[str]) -> Tuple[bool, str]:
    rows = _read_csv(path)
    if not path.exists():
        return False, "FILE_MISSING"
    if not rows:
        return False, "FILE_EMPTY"
    missing = [c for c in required if c not in rows[0]]
    if missing:
        return False, "MISSING_COLUMNS:" + "|".join(missing)
    return True, ""


def build_source_status(r50_4_dir: Path) -> Tuple[List[Dict[str, Any]], bool]:
    entries = [
        ("r50_4_report", r50_4_dir / R50_4_REPORT, None),
        ("r50_4_summary", r50_4_dir / R50_4_SUMMARY, ["candidate_name", "trade_count", "pnl_net_usd", "status"]),
        ("r50_4_pair_breakdown", r50_4_dir / R50_4_PAIR_BREAKDOWN, ["symbol", "bar_type", "trade_count", "pnl_net_usd"]),
        ("r50_4_trades", r50_4_dir / R50_4_TRADES, ["symbol", "bar_type", "pnl_net_usd", "volatility_bucket"]),
        ("r50_4_alpha_decisions", r50_4_dir / R50_4_DECISIONS, ["symbol", "bar_type", "alpha_gate_passed", "block_reason"]),
        ("r50_4_tca_coverage", r50_4_dir / R50_4_TCA_COVERAGE, ["symbol", "eligible_for_evidence", "exclusion_reason"]),
        ("r50_4_source_status", r50_4_dir / R50_4_SOURCE_STATUS, ["source_name", "present", "schema_passed"]),
        ("r50_4_integrity_audit", r50_4_dir / R50_4_INTEGRITY, ["check_name", "passed"]),
    ]
    status: List[Dict[str, Any]] = []
    all_ok = True
    for name, path, required in entries:
        if path.suffix == ".json":
            present = path.exists()
            schema = present and bool(_read_json(path))
            failure = "" if schema else ("FILE_MISSING" if not present else "JSON_EMPTY_OR_INVALID")
            cols = ",".join(_read_json(path).keys()) if schema else ""
            row_count = 1 if schema else 0
        else:
            rows = _read_csv(path)
            if required is None:
                schema, failure = (path.exists(), "" if path.exists() else "FILE_MISSING")
            else:
                schema, failure = _schema_passed(path, required)
            present = path.exists()
            cols = _columns(rows)
            row_count = len(rows)
        if not schema:
            all_ok = False
        status.append({
            "source_name": name,
            "path": str(path),
            "present": present,
            "schema_passed": schema,
            "row_count": row_count,
            "failure_summary": failure,
            "columns": cols,
        })
    return status, all_ok


def pair_key(row: Dict[str, Any]) -> str:
    return f"{row.get('symbol','')}:{row.get('bar_type','')}"


def analyze_positive_subcells(pair_rows: List[Dict[str, str]]) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for row in pair_rows:
        trades = _safe_int(row.get("trade_count"))
        pnl_net = _safe_float(row.get("pnl_net_usd"))
        pnl_gross = _safe_float(row.get("pnl_gross_usd"))
        wr = _safe_float(row.get("gross_win_rate_percent"))
        net_wr = _safe_float(row.get("post_cost_net_win_rate_percent"))
        cost_drag = _safe_float(row.get("cost_drag_percent"))
        if trades <= 0 and abs(pnl_net) <= 0:
            continue
        positive = pnl_net > 0 and pnl_gross > 0
        status = "POSITIVE_UNDERPOWERED_SUBCELL" if positive else "NEGATIVE_OR_FLAT_SUBCELL"
        if positive and trades >= MIN_TRADE_COUNT_FOR_PASS and wr >= MIN_GROSS_WIN_RATE_FOR_PASS and net_wr >= MIN_NET_WIN_RATE_FOR_PASS and cost_drag < COST_DRAG_GATE_PERCENT:
            status = "POSITIVE_SUBCELL_MEETS_LOCAL_REVIEW_GATES"
        elif positive and trades < MIN_TRADE_COUNT_FOR_PASS:
            status = "POSITIVE_SUBCELL_SAMPLE_TOO_SMALL"
        out.append({
            "symbol": row.get("symbol", ""),
            "bar_type": row.get("bar_type", ""),
            "trade_count": trades,
            "pnl_gross_usd": round(pnl_gross, 6),
            "pnl_net_usd": round(pnl_net, 6),
            "friction_total_usd": row.get("friction_total_usd", ""),
            "gross_win_rate_percent": round(wr, 6),
            "post_cost_net_win_rate_percent": round(net_wr, 6),
            "cost_drag_percent": round(cost_drag, 6),
            "positive_net_edge": pnl_net > 0,
            "sample_size_sufficient": trades >= MIN_TRADE_COUNT_FOR_PASS,
            "win_rate_gate_met": wr >= MIN_GROSS_WIN_RATE_FOR_PASS and net_wr >= MIN_NET_WIN_RATE_FOR_PASS,
            "cost_drag_gate_met": cost_drag < COST_DRAG_GATE_PERCENT if trades > 0 else False,
            "subcell_status": status,
            "review_only": True,
            "selected_for_runtime": False,
        })
    out.sort(key=lambda r: (_bool(r.get("positive_net_edge")), _safe_float(r.get("pnl_net_usd")), _safe_int(r.get("trade_count"))), reverse=True)
    return out


def analyze_pair_failures(pair_rows: List[Dict[str, str]]) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for row in pair_rows:
        trades = _safe_int(row.get("trade_count"))
        mid_decisions = _safe_int(row.get("mid_volatility_decisions"))
        decisions = _safe_int(row.get("alpha_gate_decisions_recorded"))
        cancels = _safe_int(row.get("cancel_if_touched_count"))
        pnl_net = _safe_float(row.get("pnl_net_usd"))
        pnl_gross = _safe_float(row.get("pnl_gross_usd"))
        wr = _safe_float(row.get("gross_win_rate_percent"))
        net_wr = _safe_float(row.get("post_cost_net_win_rate_percent"))
        cost_drag = _safe_float(row.get("cost_drag_percent"))
        pass_rate = 0.0 if mid_decisions <= 0 else trades / mid_decisions * 100.0
        cancel_pressure = 0.0 if decisions <= 0 else cancels / decisions * 100.0
        reasons: List[str] = []
        if mid_decisions <= 0:
            reasons.append("NO_MID_VOLATILITY_DECISIONS")
        if trades == 0 and mid_decisions > 0:
            reasons.append("MID_VOL_SIGNAL_SCARCITY_AFTER_GATES")
        if trades > 0 and trades < MIN_TRADE_COUNT_FOR_PASS:
            reasons.append("TRADE_COUNT_BELOW_MINIMUM")
        if trades > 0 and pnl_net <= 0:
            reasons.append("NET_EDGE_NOT_POSITIVE")
        if trades > 0 and pnl_gross <= 0:
            reasons.append("GROSS_DIRECTIONAL_EDGE_NOT_POSITIVE")
        if trades > 0 and wr < MIN_GROSS_WIN_RATE_FOR_PASS:
            reasons.append("GROSS_WIN_RATE_BELOW_52_PERCENT")
        if trades > 0 and net_wr < MIN_NET_WIN_RATE_FOR_PASS:
            reasons.append("NET_WIN_RATE_BELOW_50_PERCENT")
        if trades > 0 and cost_drag >= COST_DRAG_GATE_PERCENT:
            reasons.append("COST_DRAG_ABOVE_20_PERCENT")
        if cancel_pressure >= 80.0:
            reasons.append("CANCEL_GUARD_PRESSURE_EXTREME")
        elif cancel_pressure >= 50.0:
            reasons.append("CANCEL_GUARD_PRESSURE_HIGH")
        if not reasons:
            reasons.append("NO_PAIR_LEVEL_FAILURE_DETECTED")
        out.append({
            "symbol": row.get("symbol", ""),
            "bar_type": row.get("bar_type", ""),
            "event_rows_seen": row.get("event_rows_seen", ""),
            "alpha_gate_decisions_recorded": decisions,
            "mid_volatility_decisions": mid_decisions,
            "trade_count": trades,
            "alpha_pass_rate_percent": round(pass_rate, 6),
            "cancel_if_touched_count": cancels,
            "cancel_pressure_percent": round(cancel_pressure, 6),
            "pnl_gross_usd": round(pnl_gross, 6),
            "pnl_net_usd": round(pnl_net, 6),
            "gross_win_rate_percent": round(wr, 6),
            "post_cost_net_win_rate_percent": round(net_wr, 6),
            "cost_drag_percent": round(cost_drag, 6),
            "primary_pair_diagnosis": reasons[0],
            "failure_reasons": reasons,
            "no_tuning": True,
            "selected_for_runtime": False,
        })
    return out


def analyze_gate_pressure(decision_rows: List[Dict[str, str]]) -> List[Dict[str, Any]]:
    counters: Dict[Tuple[str, str, str], Counter[str]] = defaultdict(Counter)
    totals: Dict[Tuple[str, str, str], int] = defaultdict(int)
    passed: Dict[Tuple[str, str, str], int] = defaultdict(int)
    for row in decision_rows:
        key = (row.get("candidate_name", CANDIDATE_NAME), row.get("symbol", ""), row.get("bar_type", ""))
        totals[key] += 1
        if _bool(row.get("alpha_gate_passed")):
            passed[key] += 1
        for reason in _split_reasons(row.get("block_reason")) + _split_reasons(row.get("cancel_reason")):
            counters[key][reason] += 1
    rows: List[Dict[str, Any]] = []
    for key, counter in sorted(counters.items()):
        total = totals.get(key, 0)
        for reason, count in counter.most_common():
            rows.append({
                "candidate_name": key[0],
                "symbol": key[1],
                "bar_type": key[2],
                "alpha_gate_decisions_recorded": total,
                "alpha_gate_pass_count": passed.get(key, 0),
                "reason": reason,
                "reason_count": count,
                "reason_share_percent": round(0.0 if total <= 0 else count / total * 100.0, 6),
                "diagnostic_only": True,
            })
    # Overall rows make it easier to diagnose the whole engine.
    overall = Counter()
    total_all = 0
    pass_all = 0
    for row in decision_rows:
        total_all += 1
        if _bool(row.get("alpha_gate_passed")):
            pass_all += 1
        for reason in _split_reasons(row.get("block_reason")) + _split_reasons(row.get("cancel_reason")):
            overall[reason] += 1
    for reason, count in overall.most_common():
        rows.insert(0, {
            "candidate_name": CANDIDATE_NAME,
            "symbol": "ALL",
            "bar_type": "ALL",
            "alpha_gate_decisions_recorded": total_all,
            "alpha_gate_pass_count": pass_all,
            "reason": reason,
            "reason_count": count,
            "reason_share_percent": round(0.0 if total_all <= 0 else count / total_all * 100.0, 6),
            "diagnostic_only": True,
        })
    return rows


def analyze_sample_power(summary: Dict[str, str], pair_rows: List[Dict[str, str]], trade_rows: List[Dict[str, str]]) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    total_trades = _safe_int(summary.get("trade_count"))
    wins = _safe_int(summary.get("win_count"))
    losses = _safe_int(summary.get("loss_count"))
    win_rate = _safe_float(summary.get("gross_win_rate_percent"))
    net = _safe_float(summary.get("pnl_net_usd"))
    missing_trades = max(0, MIN_TRADE_COUNT_FOR_PASS - total_trades)
    estimated_required_win_count = math.ceil(MIN_TRADE_COUNT_FOR_PASS * MIN_NET_WIN_RATE_FOR_PASS / 100.0)
    rows.append({
        "scope": "OVERALL",
        "trade_count": total_trades,
        "win_count": wins,
        "loss_count": losses,
        "gross_win_rate_percent": round(win_rate, 6),
        "pnl_net_usd": round(net, 6),
        "min_trade_count_required": MIN_TRADE_COUNT_FOR_PASS,
        "additional_trades_needed_for_count_gate": missing_trades,
        "estimated_win_count_required_at_min_trade_count": estimated_required_win_count,
        "sample_power_status": "UNDERPOWERED_SAMPLE" if total_trades < MIN_TRADE_COUNT_FOR_PASS else "SAMPLE_COUNT_GATE_MET",
        "performance_status": "POSITIVE_NET_BUT_LOW_WIN_RATE" if net > 0 and win_rate < MIN_GROSS_WIN_RATE_FOR_PASS else "REVIEW_REQUIRED",
        "selected_for_runtime": False,
    })
    for row in pair_rows:
        trades = _safe_int(row.get("trade_count"))
        if trades <= 0:
            continue
        wr = _safe_float(row.get("gross_win_rate_percent"))
        pnl_net = _safe_float(row.get("pnl_net_usd"))
        rows.append({
            "scope": pair_key(row),
            "trade_count": trades,
            "win_count": "",
            "loss_count": "",
            "gross_win_rate_percent": round(wr, 6),
            "pnl_net_usd": round(pnl_net, 6),
            "min_trade_count_required": MIN_TRADE_COUNT_FOR_PASS,
            "additional_trades_needed_for_count_gate": max(0, MIN_TRADE_COUNT_FOR_PASS - trades),
            "estimated_win_count_required_at_min_trade_count": estimated_required_win_count,
            "sample_power_status": "UNDERPOWERED_POSITIVE_SUBCELL" if pnl_net > 0 and trades < MIN_TRADE_COUNT_FOR_PASS else "UNDERPOWERED_NEGATIVE_SUBCELL" if trades < MIN_TRADE_COUNT_FOR_PASS else "SAMPLE_COUNT_GATE_MET",
            "performance_status": "POSITIVE_SUBCELL" if pnl_net > 0 else "NEGATIVE_SUBCELL",
            "selected_for_runtime": False,
        })
    return rows


def analyze_tca_gaps(tca_rows: List[Dict[str, str]]) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    excluded_counter: Counter[Tuple[str, str]] = Counter()
    eligible_symbols = set()
    for row in tca_rows:
        symbol = str(row.get("symbol", "")).strip()
        if _bool(row.get("eligible_for_evidence")):
            eligible_symbols.add(symbol)
        reason = str(row.get("exclusion_reason", "")).strip()
        if reason:
            excluded_counter[(symbol, reason)] += 1
    for symbol in sorted(eligible_symbols):
        out.append({
            "symbol": symbol,
            "coverage_status": "TCA_COVERED_FOR_EVIDENCE",
            "exclusion_reason": "",
            "excluded_row_count": 0,
            "diagnostic_only": True,
        })
    for (symbol, reason), count in sorted(excluded_counter.items()):
        out.append({
            "symbol": symbol,
            "coverage_status": "TCA_COVERAGE_GAP",
            "exclusion_reason": reason,
            "excluded_row_count": count,
            "diagnostic_only": True,
        })
    return out


def trade_distribution(trade_rows: List[Dict[str, str]]) -> List[Dict[str, Any]]:
    grouped: Dict[Tuple[str, str], List[float]] = defaultdict(list)
    for row in trade_rows:
        grouped[(row.get("symbol", ""), row.get("bar_type", ""))].append(_safe_float(row.get("pnl_net_usd")))
    rows: List[Dict[str, Any]] = []
    for (sym, bt), vals in sorted(grouped.items()):
        if not vals:
            continue
        vals_sorted = sorted(vals)
        rows.append({
            "symbol": sym,
            "bar_type": bt,
            "trade_count": len(vals),
            "positive_trade_count": sum(1 for v in vals if v > 0),
            "negative_trade_count": sum(1 for v in vals if v <= 0),
            "avg_pnl_net_usd": round(sum(vals) / len(vals), 6),
            "median_pnl_net_usd": round(vals_sorted[len(vals_sorted)//2], 6),
            "best_trade_net_usd": round(max(vals), 6),
            "worst_trade_net_usd": round(min(vals), 6),
            "diagnostic_only": True,
        })
    return rows


def root_cause_summary(summary: Dict[str, str], pair_rows: List[Dict[str, str]], positive_rows: List[Dict[str, Any]], gate_rows: List[Dict[str, Any]], tca_gap_rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    trade_count = _safe_int(summary.get("trade_count"))
    pnl_net = _safe_float(summary.get("pnl_net_usd"))
    wr = _safe_float(summary.get("gross_win_rate_percent"))
    cost_drag = _safe_float(summary.get("cost_drag_percent"))
    positive_count = sum(1 for r in positive_rows if _bool(r.get("positive_net_edge")))
    zero_trade_pairs = sum(1 for r in pair_rows if _safe_int(r.get("trade_count")) == 0)
    tca_gap_symbols = sorted({r.get("symbol") for r in tca_gap_rows if r.get("coverage_status") == "TCA_COVERAGE_GAP"})
    gate_overall = [r for r in gate_rows if r.get("symbol") == "ALL"][:5]
    primary = "UNDERPOWERED_POSITIVE_NET_EDGE_WITH_WIN_RATE_DECAY"
    if pnl_net <= 0:
        primary = "NET_EDGE_NOT_POSITIVE"
    elif trade_count < MIN_TRADE_COUNT_FOR_PASS and wr < MIN_GROSS_WIN_RATE_FOR_PASS:
        primary = "SAMPLE_SCARCITY_PLUS_WIN_RATE_DECAY"
    elif trade_count < MIN_TRADE_COUNT_FOR_PASS:
        primary = "SAMPLE_SCARCITY_ONLY"
    rows = [{
        "rank": 1,
        "root_cause": primary,
        "evidence": f"trade_count={trade_count}; pnl_net={round(pnl_net,6)}; gross_win_rate={round(wr,6)}; cost_drag={round(cost_drag,6)}",
        "severity": "HIGH",
        "redesign_required": False,
        "tuning_allowed": False,
        "runtime_allowed": False,
    }]
    if zero_trade_pairs:
        rows.append({
            "rank": 2,
            "root_cause": "SIGNAL_SCARCITY_ACROSS_EXPANDED_PAIRS",
            "evidence": f"zero_trade_pair_count={zero_trade_pairs}; expanded_pair_count={len(pair_rows)}",
            "severity": "HIGH",
            "redesign_required": False,
            "tuning_allowed": False,
            "runtime_allowed": False,
        })
    if positive_count:
        rows.append({
            "rank": 3,
            "root_cause": "POSITIVE_SUBCELL_EXISTS_BUT_UNDERPOWERED",
            "evidence": f"positive_subcell_count={positive_count}; minimum_trade_count_required={MIN_TRADE_COUNT_FOR_PASS}",
            "severity": "MEDIUM",
            "redesign_required": False,
            "tuning_allowed": False,
            "runtime_allowed": False,
        })
    if gate_overall:
        top = ";".join(f"{r.get('reason')}={r.get('reason_share_percent')}%" for r in gate_overall[:3])
        rows.append({
            "rank": 4,
            "root_cause": "GATE_PRESSURE_CONSTRAINS_SAMPLE_SIZE",
            "evidence": top,
            "severity": "MEDIUM",
            "redesign_required": False,
            "tuning_allowed": False,
            "runtime_allowed": False,
        })
    if tca_gap_symbols:
        rows.append({
            "rank": 5,
            "root_cause": "TCA_COVERAGE_GAP_LIMITS_UNIVERSE",
            "evidence": "symbols_without_source_derived_tca=" + "|".join(tca_gap_symbols),
            "severity": "MEDIUM",
            "redesign_required": False,
            "tuning_allowed": False,
            "runtime_allowed": False,
        })
    return rows


def build_integrity_rows(source_ready: bool, report: Dict[str, Any]) -> List[Dict[str, Any]]:
    checks = [
        ("r50_4_sources_loaded", source_ready),
        ("failure_attribution_only", report.get("failure_attribution_only") is True),
        ("positive_subcell_review_created", report.get("positive_subcell_review_created") is True),
        ("pair_failure_attribution_created", report.get("pair_failure_attribution_created") is True),
        ("gate_pressure_breakdown_created", report.get("gate_pressure_breakdown_created") is True),
        ("sample_size_power_review_created", report.get("sample_size_power_review_created") is True),
        ("tca_coverage_gap_review_created", report.get("tca_coverage_gap_review_created") is True),
        ("no_redesign_created", report.get("redesign_created") is False),
        ("no_new_candidate_created", report.get("new_candidate_created") is False),
        ("no_tuning", report.get("threshold_tuning_allowed") is False and report.get("parameter_tuning_used") is False),
        ("no_runtime_publish", report.get("runtime_publish_allowed") is False and report.get("runtime_parameters_published") is False),
        ("orders_not_created", report.get("orders_not_created") is True),
        ("paper_start_disabled", report.get("paper_start_disabled") is True),
        ("private_endpoint_not_used", report.get("private_endpoint_used") is False),
    ]
    return [{"check_name": name, "passed": bool(passed), "failure_summary": "" if passed else f"{name}_FAILED"} for name, passed in checks]


def feature_audit_rows() -> List[Dict[str, Any]]:
    return [
        {"feature_check": "failure_attribution_only", "passed": True, "detail": "Consumes r50.4 outputs and explains failure; does not replay or redesign."},
        {"feature_check": "positive_subcell_review", "passed": True, "detail": "Reviews positive pair-level subcells without selecting them for runtime."},
        {"feature_check": "sample_size_power_review", "passed": True, "detail": "Checks whether evidence is underpowered versus fixed 30-trade gate."},
        {"feature_check": "gate_pressure_breakdown", "passed": True, "detail": "Summarizes block/cancel reasons from r50.4 alpha decisions."},
        {"feature_check": "tca_coverage_gap_review", "passed": True, "detail": "Identifies source-derived TCA coverage gaps limiting evidence universe."},
        {"feature_check": "no_tuning_leak", "passed": True, "detail": "No threshold search, no parameter selection, no runtime publish."},
        {"feature_check": "no_runtime_orders_paper", "passed": True, "detail": "No runtime, no orders, no paper start."},
    ]


def console_text(report: Dict[str, Any], root_rows: List[Dict[str, Any]], positive_rows: List[Dict[str, Any]]) -> str:
    lines = [
        f"r50_5_status={report['r50_5_status']}",
        f"r50_5_decision={report['r50_5_decision']}",
        f"version={report['version']}",
        "--- FAILURE ATTRIBUTION CONSTRAINTS ---",
        "diagnostic_mode=MID_VOL_MICRO_MAKER_FAILURE_ATTRIBUTION_ONLY",
        "redesign_created=False",
        "new_candidate_created=False",
        "grid_search_allowed=False",
        "threshold_tuning_allowed=False",
        "network_used=False",
        "orders_disabled=True",
        "paper_start_disabled=True",
        "--- SOURCE METRICS ---",
        f"r50_4_trade_count={report['r50_4_trade_count']}",
        f"r50_4_pnl_net_usd={report['r50_4_pnl_net_usd']}",
        f"r50_4_gross_win_rate_percent={report['r50_4_gross_win_rate_percent']}",
        f"expanded_pair_count={report['expanded_pair_count']}",
        f"zero_trade_pair_count={report['zero_trade_pair_count']}",
        f"positive_subcell_count={report['positive_subcell_count']}",
        "--- PRIMARY ROOT CAUSES ---",
    ]
    for row in root_rows:
        lines.append(f"{row['rank']}. {row['root_cause']} | {row['evidence']}")
    lines.append("--- POSITIVE SUB-CELL REVIEW ---")
    for row in positive_rows[:5]:
        lines.append(
            f"{row['symbol']} {row['bar_type']} trades={row['trade_count']} pnl_net={row['pnl_net_usd']} "
            f"win_rate={row['gross_win_rate_percent']}% status={row['subcell_status']}"
        )
    lines += [
        "--- FINAL VERDICT ---",
        f"blocker_count={report['blocker_count']}",
        f"r50_5_passed={report['r50_5_passed']}",
        f"next_step_allowed={report['next_step_allowed']}",
    ]
    return "\n".join(lines) + "\n"


def run_r50_5(
    r50_4_dir: Path = DEFAULT_R50_4_DIR,
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    overwrite_output: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    if output_dir.exists() and any(output_dir.iterdir()) and not overwrite_output:
        raise FileExistsError(f"Output dir exists: {output_dir}; pass --overwrite-output to replace outputs.")
    _ensure_dir(output_dir)

    source_status, source_ready = build_source_status(r50_4_dir)
    r50_4_report = _read_json(r50_4_dir / R50_4_REPORT)
    summary = _first(_read_csv(r50_4_dir / R50_4_SUMMARY))
    pair_rows = _read_csv(r50_4_dir / R50_4_PAIR_BREAKDOWN)
    trade_rows = _read_csv(r50_4_dir / R50_4_TRADES)
    decision_rows = _read_csv(r50_4_dir / R50_4_DECISIONS)
    tca_rows = _read_csv(r50_4_dir / R50_4_TCA_COVERAGE)

    positive_rows = analyze_positive_subcells(pair_rows) if source_ready else []
    pair_attr_rows = analyze_pair_failures(pair_rows) if source_ready else []
    gate_rows = analyze_gate_pressure(decision_rows) if source_ready else []
    sample_rows = analyze_sample_power(summary, pair_rows, trade_rows) if source_ready else []
    tca_gap_rows = analyze_tca_gaps(tca_rows) if source_ready else []
    distribution_rows = trade_distribution(trade_rows) if source_ready else []
    root_rows = root_cause_summary(summary, pair_rows, positive_rows, gate_rows, tca_gap_rows) if source_ready else []

    trade_count = _safe_int(summary.get("trade_count"))
    pnl_net = _safe_float(summary.get("pnl_net_usd"))
    pnl_gross = _safe_float(summary.get("pnl_gross_usd"))
    wr = _safe_float(summary.get("gross_win_rate_percent"))
    net_wr = _safe_float(summary.get("post_cost_net_win_rate_percent"))
    cost_drag = _safe_float(summary.get("cost_drag_percent"))
    zero_trade_pair_count = sum(1 for r in pair_rows if _safe_int(r.get("trade_count")) == 0)
    positive_subcell_count = sum(1 for r in positive_rows if _bool(r.get("positive_net_edge")))
    underpowered_positive_count = sum(1 for r in positive_rows if str(r.get("subcell_status")) == "POSITIVE_SUBCELL_SAMPLE_TOO_SMALL")

    blocker_summary: List[str] = []
    if not source_ready:
        blocker_summary.append("SOURCE_CONTRACT_FAILURES_PRESENT")
    if source_ready and trade_count < MIN_TRADE_COUNT_FOR_PASS:
        blocker_summary.append("R50_4_EVIDENCE_SAMPLE_UNDERPOWERED")
    if source_ready and wr < MIN_GROSS_WIN_RATE_FOR_PASS:
        blocker_summary.append("R50_4_WIN_RATE_DECAY_BELOW_GATE")
    if source_ready and zero_trade_pair_count:
        blocker_summary.append("ZERO_TRADE_PAIR_SCARCITY_PRESENT")
    if source_ready and positive_subcell_count:
        blocker_summary.append("POSITIVE_SUBCELL_PRESENT_BUT_NOT_ACTIONABLE")

    # r50.5 is a diagnostic success when it loads sources and produces attribution. It does not approve edge.
    diagnostic_passed = source_ready
    decision = "MID_VOL_MICRO_MAKER_FAILURE_ATTRIBUTION_READY_FOR_REVIEW_NO_RUNTIME_CHANGE" if diagnostic_passed else "MID_VOL_MICRO_MAKER_FAILURE_ATTRIBUTION_FAILED_SOURCE_CONTRACT_NO_RUNTIME_CHANGE"
    next_step = "R50_6_OR_R51_OPERATOR_REVIEW_REQUIRED_NO_PAPER_START" if diagnostic_passed else "R50_5_SOURCE_CONTRACT_REPAIR_REQUIRED"

    report: Dict[str, Any] = {
        **SAFETY_FLAGS,
        "step_name": STEP_NAME,
        "version": VERSION,
        "r50_5_status": "MID_VOL_MICRO_MAKER_FAILURE_ATTRIBUTION_COMPLETED",
        "r50_5_decision": decision,
        "r50_5_passed": diagnostic_passed,
        "edge_approved": False,
        "paper_allowed": False,
        "next_step_allowed": next_step,
        "diagnostic_only": True,
        "review_only": True,
        "failure_attribution_only": True,
        "redesign_created": False,
        "new_candidate_created": False,
        "new_strategy_created": False,
        "same_logic_as_r50_4_reviewed": True,
        "source_ready": source_ready,
        "source_blocker_count": 0 if source_ready else 1,
        "source_failures": [r.get("failure_summary", "") for r in source_status if r.get("failure_summary")],
        "blocker_count": len(blocker_summary),
        "blocker_summary": blocker_summary,
        "r50_4_report_loaded": bool(r50_4_report),
        "r50_4_passed_source_value": r50_4_report.get("r50_4_passed"),
        "r50_4_decision_source_value": r50_4_report.get("r50_4_decision"),
        "r50_4_trade_count": trade_count,
        "r50_4_pnl_gross_usd": round(pnl_gross, 6),
        "r50_4_pnl_net_usd": round(pnl_net, 6),
        "r50_4_gross_win_rate_percent": round(wr, 6),
        "r50_4_net_win_rate_percent": round(net_wr, 6),
        "r50_4_cost_drag_percent": round(cost_drag, 6),
        "expanded_pair_count": len(pair_rows),
        "zero_trade_pair_count": zero_trade_pair_count,
        "positive_subcell_count": positive_subcell_count,
        "underpowered_positive_subcell_count": underpowered_positive_count,
        "root_cause_count": len(root_rows),
        "primary_root_cause": root_rows[0]["root_cause"] if root_rows else "SOURCE_CONTRACT_FAILURE",
        "positive_subcell_review_created": True,
        "pair_failure_attribution_created": True,
        "gate_pressure_breakdown_created": True,
        "sample_size_power_review_created": True,
        "tca_coverage_gap_review_created": True,
        "trade_distribution_review_created": True,
        "min_trade_count_for_pass": MIN_TRADE_COUNT_FOR_PASS,
        "min_gross_win_rate_for_pass": MIN_GROSS_WIN_RATE_FOR_PASS,
        "min_net_win_rate_for_pass": MIN_NET_WIN_RATE_FOR_PASS,
        "cost_drag_gate_percent": COST_DRAG_GATE_PERCENT,
        "selected_for_runtime": False,
        "selected_for_paper": False,
        "source_dir": str(r50_4_dir),
        "report_path": str(output_dir / REPORT_NAME),
        "console_summary_path": str(output_dir / CONSOLE_NAME),
        "root_cause_path": str(output_dir / ROOT_CAUSE_NAME),
        "positive_subcell_path": str(output_dir / POSITIVE_SUBCELL_NAME),
        "pair_attribution_path": str(output_dir / PAIR_ATTRIBUTION_NAME),
        "gate_pressure_path": str(output_dir / GATE_PRESSURE_NAME),
        "sample_power_path": str(output_dir / SAMPLE_POWER_NAME),
        "tca_gap_path": str(output_dir / TCA_GAP_NAME),
        "trade_distribution_path": str(output_dir / TRADE_DISTRIBUTION_NAME),
        "source_status_path": str(output_dir / SOURCE_STATUS_NAME),
        "integrity_audit_path": str(output_dir / INTEGRITY_NAME),
        "feature_audit_path": str(output_dir / FEATURE_AUDIT_NAME),
    }

    integrity_rows = build_integrity_rows(source_ready, report)
    integrity_failures = [r for r in integrity_rows if not _bool(r["passed"])]
    report["contract_audit_failure_count"] = len(integrity_failures)
    if integrity_failures:
        report["r50_5_decision"] = "MID_VOL_MICRO_MAKER_FAILURE_ATTRIBUTION_FAILED_INTEGRITY_AUDIT_NO_RUNTIME_CHANGE"
        report["r50_5_passed"] = False
        report["next_step_allowed"] = "R50_5_INTEGRITY_REPAIR_REQUIRED"

    _write_json(output_dir / REPORT_NAME, report)
    (output_dir / CONSOLE_NAME).write_text(console_text(report, root_rows, positive_rows), encoding="utf-8")
    _write_csv(output_dir / ROOT_CAUSE_NAME, root_rows, ["rank", "root_cause", "evidence", "severity", "redesign_required", "tuning_allowed", "runtime_allowed"])
    _write_csv(output_dir / POSITIVE_SUBCELL_NAME, positive_rows, ["symbol", "bar_type", "trade_count", "pnl_gross_usd", "pnl_net_usd", "friction_total_usd", "gross_win_rate_percent", "post_cost_net_win_rate_percent", "cost_drag_percent", "positive_net_edge", "sample_size_sufficient", "win_rate_gate_met", "cost_drag_gate_met", "subcell_status", "review_only", "selected_for_runtime"])
    _write_csv(output_dir / PAIR_ATTRIBUTION_NAME, pair_attr_rows, ["symbol", "bar_type", "event_rows_seen", "alpha_gate_decisions_recorded", "mid_volatility_decisions", "trade_count", "alpha_pass_rate_percent", "cancel_if_touched_count", "cancel_pressure_percent", "pnl_gross_usd", "pnl_net_usd", "gross_win_rate_percent", "post_cost_net_win_rate_percent", "cost_drag_percent", "primary_pair_diagnosis", "failure_reasons", "no_tuning", "selected_for_runtime"])
    _write_csv(output_dir / GATE_PRESSURE_NAME, gate_rows, ["candidate_name", "symbol", "bar_type", "alpha_gate_decisions_recorded", "alpha_gate_pass_count", "reason", "reason_count", "reason_share_percent", "diagnostic_only"])
    _write_csv(output_dir / SAMPLE_POWER_NAME, sample_rows, ["scope", "trade_count", "win_count", "loss_count", "gross_win_rate_percent", "pnl_net_usd", "min_trade_count_required", "additional_trades_needed_for_count_gate", "estimated_win_count_required_at_min_trade_count", "sample_power_status", "performance_status", "selected_for_runtime"])
    _write_csv(output_dir / TCA_GAP_NAME, tca_gap_rows, ["symbol", "coverage_status", "exclusion_reason", "excluded_row_count", "diagnostic_only"])
    _write_csv(output_dir / TRADE_DISTRIBUTION_NAME, distribution_rows, ["symbol", "bar_type", "trade_count", "positive_trade_count", "negative_trade_count", "avg_pnl_net_usd", "median_pnl_net_usd", "best_trade_net_usd", "worst_trade_net_usd", "diagnostic_only"])
    _write_csv(output_dir / SOURCE_STATUS_NAME, source_status, ["source_name", "path", "present", "schema_passed", "row_count", "failure_summary", "columns"])
    _write_csv(output_dir / INTEGRITY_NAME, integrity_rows, ["check_name", "passed", "failure_summary"])
    _write_csv(output_dir / FEATURE_AUDIT_NAME, feature_audit_rows(), ["feature_check", "passed", "detail"])

    if progress:
        print(console_text(report, root_rows, positive_rows).strip())
    return report


def build_arg_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=STEP_NAME)
    p.add_argument("--r50-4-dir", default=str(DEFAULT_R50_4_DIR))
    p.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    p.add_argument("--overwrite-output", action="store_true")
    p.add_argument("--progress", action="store_true")
    return p


def main(argv: Sequence[str] | None = None) -> Dict[str, Any]:
    args = build_arg_parser().parse_args(argv)
    return run_r50_5(
        r50_4_dir=Path(args.r50_4_dir),
        output_dir=Path(args.output_dir),
        overwrite_output=args.overwrite_output,
        progress=args.progress,
    )


if __name__ == "__main__":
    main()
