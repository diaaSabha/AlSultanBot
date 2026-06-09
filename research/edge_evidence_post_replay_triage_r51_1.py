"""r51.1 Edge Evidence Post-Replay Triage + Gate Repair Diagnostic.

Mega Step r51.1
- Reads r51.0 outputs after extended aggTrade collection and ATR SL/TP replay.
- Separates replay statistical sufficiency from full information-bar coverage contracts.
- Detects whether r51.0 is blocked by insufficient evidence or by true edge failure.
- Produces direction, exit, symbol, and execution-mode attribution for the next repair step.

Hard exclusions:
- No network calls.
- No runtime parameter publishing.
- No paper start.
- No paper or real orders.
- No private endpoints, signed requests, account endpoints, or order endpoints.
- No grid search, no threshold tuning, no ML retraining, no strategy activation.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import statistics
from collections import defaultdict
from pathlib import Path
from typing import Any, DefaultDict, Dict, List, Optional, Sequence, Tuple

VERSION = "0.45.7.51-r51.1"
STEP_NAME = "Edge Evidence Post-Replay Triage + Gate Repair Diagnostic"

DEFAULT_R51_DIR = Path("memory/edge_evidence_reconstruction_r51")
DEFAULT_R51_REPORT = DEFAULT_R51_DIR / "r51_0_edge_evidence_reconstruction_report.json"
DEFAULT_R51_SUMMARY = DEFAULT_R51_DIR / "r51_0_execution_mode_summary.csv"
DEFAULT_R51_TRADES = DEFAULT_R51_DIR / "r51_0_atr_sltp_replay_trades.csv"
DEFAULT_R51_SAMPLE_AUDIT = DEFAULT_R51_DIR / "r51_0_sample_sufficiency_audit.csv"
DEFAULT_COLLECTION_REPORT = Path("memory/edge_evidence_extended_data_r51/r51_0_extended_public_aggtrade_collection_report.json")
DEFAULT_OUTPUT_DIR = Path("memory/edge_evidence_post_replay_triage_r51_1")

REPORT_NAME = "r51_1_post_replay_triage_report.json"
CONSOLE_NAME = "r51_1_console_summary.txt"
EXECUTION_TRIAGE_NAME = "r51_1_execution_mode_triage.csv"
DIRECTION_ATTRIBUTION_NAME = "r51_1_direction_attribution.csv"
EXIT_ATTRIBUTION_NAME = "r51_1_exit_reason_attribution.csv"
SYMBOL_FAMILY_ATTRIBUTION_NAME = "r51_1_symbol_family_attribution.csv"
SAMPLE_GATE_REPAIR_NAME = "r51_1_sample_gate_repair_audit.csv"
INTEGRITY_AUDIT_NAME = "r51_1_integrity_audit.csv"

MIN_REPLAY_TRADES_PER_EXECUTION_MODE = 200
MIN_EXPECTANCY_R_FOR_EDGE = 0.05
MIN_PROFIT_FACTOR_FOR_EDGE = 1.10
MIN_WIN_RATE_MARGIN_PERCENT = 2.0
DEFAULT_TARGET_REWARD_R = 1.35
DEFAULT_SYMBOL_COUNT = 9

SAFETY_FLAGS = {
    "public_data_only": True,
    "diagnostic_only": True,
    "review_only": True,
    "post_replay_triage_only": True,
    "network_used": False,
    "public_network_requests_executed": False,
    "private_endpoint_used": False,
    "signed_request_used": False,
    "account_endpoint_used": False,
    "order_endpoint_used": False,
    "api_key_required": False,
    "api_key_used": False,
    "paper_order_created": False,
    "real_order_created": False,
    "paper_trading_started": False,
    "live_trading": False,
    "runtime_parameters_published": False,
    "runtime_publish_allowed": False,
    "xgb_retrained": False,
    "sizing_modified": False,
    "strategy_runtime_enabled": False,
    "paper_start_allowed": False,
    "grid_search_allowed": False,
    "threshold_tuning_allowed": False,
    "parameter_tuning_used": False,
    "orders_disabled": True,
    "orders_not_created": True,
    "risk_engine_final_authority": True,
}


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None:
            return default
        value = str(value).strip() if isinstance(value, str) else value
        if value == "":
            return default
        f = float(value)
        if math.isnan(f) or math.isinf(f):
            return default
        return f
    except Exception:
        return default


def _safe_int(value: Any, default: int = 0) -> int:
    try:
        return int(_safe_float(value, float(default)))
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


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _write_json(path: Path, payload: Dict[str, Any]) -> None:
    _ensure_dir(path.parent)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")


def _read_csv(path: Path) -> List[Dict[str, str]]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _write_csv(path: Path, rows: Sequence[Dict[str, Any]], fieldnames: Sequence[str]) -> None:
    _ensure_dir(path.parent)
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(fieldnames))
        writer.writeheader()
        for row in rows:
            writer.writerow({k: row.get(k, "") for k in fieldnames})


def _profit_factor(pnls: Sequence[float]) -> float:
    gains = sum(x for x in pnls if x > 0)
    losses = abs(sum(x for x in pnls if x < 0))
    if gains > 0 and losses == 0:
        return 999.0
    if losses <= 0:
        return 0.0
    return gains / losses


def _mean(values: Sequence[float]) -> float:
    vals = [v for v in values if not math.isnan(v) and not math.isinf(v)]
    return statistics.fmean(vals) if vals else 0.0


def _breakeven_win_rate(target_reward_r: float) -> float:
    return 100.0 / (1.0 + max(target_reward_r, 1e-12))


def summarize_trade_group(rows: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    pnls_r = [_safe_float(r.get("pnl_net_r"), 0.0) for r in rows]
    pnls_usd = [_safe_float(r.get("pnl_net_usd"), 0.0) for r in rows]
    wins = sum(1 for x in pnls_usd if x > 0)
    losses = len(rows) - wins
    win_rate = wins / len(rows) * 100.0 if rows else 0.0
    return {
        "trade_count": len(rows),
        "win_count": wins,
        "loss_count": losses,
        "net_win_rate_percent": round(win_rate, 6),
        "expectancy_r": round(_mean(pnls_r), 9),
        "profit_factor": round(_profit_factor(pnls_usd), 9),
        "net_pnl_usd": round(sum(pnls_usd), 9),
        "average_cost_r": round(_mean([_safe_float(r.get("cost_r"), 0.0) for r in rows]), 9),
        "average_bars_held": round(_mean([_safe_float(r.get("bars_held"), 0.0) for r in rows]), 6),
    }


def group_rows(rows: Sequence[Dict[str, Any]], keys: Sequence[str]) -> List[Dict[str, Any]]:
    grouped: DefaultDict[Tuple[str, ...], List[Dict[str, Any]]] = defaultdict(list)
    for row in rows:
        if "trade_valid" in row and not _bool(row.get("trade_valid")):
            continue
        grouped[tuple(str(row.get(k, "")) for k in keys)].append(row)
    out: List[Dict[str, Any]] = []
    for key, vals in sorted(grouped.items(), key=lambda kv: (-len(kv[1]), kv[0])):
        rec = {keys[i]: key[i] for i in range(len(keys))}
        rec.update(summarize_trade_group(vals))
        out.append(rec)
    return out


def build_execution_triage(summary_rows: Sequence[Dict[str, str]], target_reward_r: float) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    breakeven = _breakeven_win_rate(target_reward_r)
    for row in summary_rows:
        trade_count = _safe_int(row.get("trade_count"), 0)
        win_rate = _safe_float(row.get("net_win_rate_percent"), 0.0)
        expectancy = _safe_float(row.get("expectancy_r"), 0.0)
        pf = _safe_float(row.get("profit_factor"), 0.0)
        sample_pass = trade_count >= MIN_REPLAY_TRADES_PER_EXECUTION_MODE
        edge_pass = sample_pass and win_rate >= breakeven + MIN_WIN_RATE_MARGIN_PERCENT and expectancy >= MIN_EXPECTANCY_R_FOR_EDGE and pf >= MIN_PROFIT_FACTOR_FOR_EDGE
        blockers: List[str] = []
        if not sample_pass:
            blockers.append("REPLAY_TRADE_COUNT_BELOW_200")
        if win_rate < breakeven + MIN_WIN_RATE_MARGIN_PERCENT:
            blockers.append("WIN_RATE_BELOW_BREAKEVEN_PLUS_MARGIN")
        if expectancy < MIN_EXPECTANCY_R_FOR_EDGE:
            blockers.append("EXPECTANCY_R_BELOW_GATE")
        if pf < MIN_PROFIT_FACTOR_FOR_EDGE:
            blockers.append("PROFIT_FACTOR_BELOW_GATE")
        out.append({
            "execution_mode": row.get("execution_mode", ""),
            "trade_count": trade_count,
            "cancel_or_block_count": _safe_int(row.get("cancel_or_block_count"), 0),
            "net_win_rate_percent": round(win_rate, 6),
            "atr_rr_breakeven_win_rate_percent": round(breakeven, 6),
            "breakeven_plus_margin_percent": round(breakeven + MIN_WIN_RATE_MARGIN_PERCENT, 6),
            "expectancy_r": round(expectancy, 9),
            "profit_factor": round(pf, 9),
            "average_cost_r": round(_safe_float(row.get("average_cost_r"), 0.0), 9),
            "sample_gate_passed_by_actual_replay_trades": sample_pass,
            "edge_metric_gate_passed_by_actual_replay_metrics": edge_pass,
            "triage_status": "EDGE_PASSED_REVIEW_ONLY" if edge_pass else "EDGE_FAILED_WITH_SUFFICIENT_SAMPLE" if sample_pass else "SAMPLE_INSUFFICIENT",
            "blocker_summary": blockers,
        })
    return out


def build_sample_gate_repair_audit(
    r51_report: Dict[str, Any],
    collection_report: Dict[str, Any],
    sample_rows: Sequence[Dict[str, str]],
    execution_triage: Sequence[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    replay_sample_passed = bool(execution_triage) and all(_bool(r.get("sample_gate_passed_by_actual_replay_trades")) for r in execution_triage)
    full_cell_contract_passed = bool(sample_rows) and all(_bool(r.get("sample_sufficiency_passed")) for r in sample_rows)
    r51_sample_passed = _bool(r51_report.get("sample_sufficiency_passed"))
    source_trade_count = _safe_int(collection_report.get("source_trade_count"), 0)
    target = _safe_int(collection_report.get("r51_target_agg_trades_per_symbol"), 0)
    requested_full_target = target * DEFAULT_SYMBOL_COUNT if target else 0
    collection_full_target_passed = source_trade_count >= requested_full_target if requested_full_target else False
    fetch_failure_count = _safe_int(collection_report.get("fetch_failure_count"), 0)
    coverage_failure_count = _safe_int(collection_report.get("coverage_failure_count"), 0)
    return [
        {"check_name": "r51_0_original_sample_sufficiency_flag", "passed": r51_sample_passed, "diagnostic_value": r51_sample_passed, "interpretation": "Original r51.0 all-cell information-bar contract flag."},
        {"check_name": "actual_replay_trade_sample_sufficiency", "passed": replay_sample_passed, "diagnostic_value": replay_sample_passed, "interpretation": "Actual replay evidence is enough when every execution mode has at least 200 trades."},
        {"check_name": "information_bar_all_symbol_family_contract", "passed": full_cell_contract_passed, "diagnostic_value": f"coverage_failure_count={coverage_failure_count}", "interpretation": "Full symbol x bar-family coverage remains a completeness contract, not proof of edge."},
        {"check_name": "requested_full_aggtrade_target_contract", "passed": collection_full_target_passed, "diagnostic_value": f"source_trade_count={source_trade_count};requested_full_target={requested_full_target}", "interpretation": "Full 9-symbol x 1M collection target completeness check."},
        {"check_name": "public_fetch_failure_free_contract", "passed": fetch_failure_count == 0, "diagnostic_value": fetch_failure_count, "interpretation": "Fetch failures remain a data-quality warning even if replay sample is already statistically large."},
        {"check_name": "mixed_gate_contract_detected", "passed": r51_sample_passed == replay_sample_passed, "diagnostic_value": f"r51_sample={r51_sample_passed};actual_replay_sample={replay_sample_passed}", "interpretation": "If false, r51.0 mixed full coverage gating with actual replay sample sufficiency."},
    ]


def build_integrity_audit(report: Dict[str, Any]) -> List[Dict[str, Any]]:
    checks = [
        ("r51_0_report_loaded", report.get("source_r51_0_report_loaded") is True),
        ("r51_0_summary_loaded", report.get("source_r51_0_summary_loaded") is True),
        ("no_network", report.get("network_used") is False and report.get("public_network_requests_executed") is False),
        ("orders_not_created", report.get("paper_order_created") is False and report.get("real_order_created") is False),
        ("runtime_not_published", report.get("runtime_parameters_published") is False and report.get("runtime_publish_allowed") is False),
        ("no_strategy_activation", report.get("strategy_runtime_enabled") is False and report.get("paper_start_allowed") is False),
        ("no_grid_or_threshold_tuning", report.get("grid_search_allowed") is False and report.get("threshold_tuning_allowed") is False),
    ]
    return [{"check_name": name, "passed": bool(passed), "failure_summary": "" if passed else "FAILED"} for name, passed in checks]


def build_console_summary(report: Dict[str, Any], execution_triage: Sequence[Dict[str, Any]]) -> str:
    lines = [
        f"r51_1_status={report.get('r51_1_status')}",
        f"r51_1_decision={report.get('r51_1_decision')}",
        f"version={VERSION}",
        f"source_r51_0_report_loaded={report.get('source_r51_0_report_loaded')}",
        f"source_r51_0_summary_loaded={report.get('source_r51_0_summary_loaded')}",
        f"source_r51_0_trade_rows_loaded={report.get('source_r51_0_trade_rows_loaded')}",
        f"r51_0_sample_sufficiency_passed={report.get('r51_0_sample_sufficiency_passed')}",
        f"actual_replay_trade_sample_sufficiency_passed={report.get('actual_replay_trade_sample_sufficiency_passed')}",
        f"mixed_sample_gate_contract_detected={report.get('mixed_sample_gate_contract_detected')}",
        f"edge_evidence_passed_after_triage={report.get('edge_evidence_passed_after_triage')}",
        f"primary_conclusion={report.get('primary_conclusion')}",
        f"next_step_allowed={report.get('next_step_allowed')}",
        f"paper_start_allowed={report.get('paper_start_allowed')}",
        f"real_order_created={report.get('real_order_created')}",
        f"blocker_summary={report.get('blocker_summary')}",
        "--- EXECUTION TRIAGE ---",
    ]
    for row in execution_triage:
        lines.append(
            f"{row.get('execution_mode')}: trades={row.get('trade_count')} win_rate={row.get('net_win_rate_percent')} "
            f"expectancy_r={row.get('expectancy_r')} pf={row.get('profit_factor')} "
            f"sample_pass={row.get('sample_gate_passed_by_actual_replay_trades')} "
            f"edge_pass={row.get('edge_metric_gate_passed_by_actual_replay_metrics')} status={row.get('triage_status')}"
        )
    return "\n".join(lines) + "\n"


def run_post_replay_triage(
    r51_report_path: Path = DEFAULT_R51_REPORT,
    r51_summary_path: Path = DEFAULT_R51_SUMMARY,
    r51_trades_path: Path = DEFAULT_R51_TRADES,
    r51_sample_audit_path: Path = DEFAULT_R51_SAMPLE_AUDIT,
    collection_report_path: Path = DEFAULT_COLLECTION_REPORT,
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    overwrite_output: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    output_dir = Path(output_dir)
    if output_dir.exists() and any(output_dir.iterdir()) and not overwrite_output:
        raise FileExistsError(f"Output directory exists and is not empty: {output_dir}")
    _ensure_dir(output_dir)

    r51_report = _read_json(Path(r51_report_path))
    collection_report = _read_json(Path(collection_report_path))
    summary_rows = _read_csv(Path(r51_summary_path))
    trade_rows = _read_csv(Path(r51_trades_path))
    sample_rows = _read_csv(Path(r51_sample_audit_path))

    target_reward_r = _safe_float(r51_report.get("target_reward_r"), DEFAULT_TARGET_REWARD_R) or DEFAULT_TARGET_REWARD_R
    execution_triage = build_execution_triage(summary_rows, target_reward_r)
    sample_gate_audit = build_sample_gate_repair_audit(r51_report, collection_report, sample_rows, execution_triage)

    actual_replay_sample_passed = bool(execution_triage) and all(_bool(r.get("sample_gate_passed_by_actual_replay_trades")) for r in execution_triage)
    any_edge_passed = any(_bool(r.get("edge_metric_gate_passed_by_actual_replay_metrics")) for r in execution_triage)
    r51_0_sample_pass = _bool(r51_report.get("sample_sufficiency_passed"))
    mixed_gate_detected = actual_replay_sample_passed != r51_0_sample_pass
    edge_failed_with_sufficient_sample = actual_replay_sample_passed and not any_edge_passed

    if not r51_report or not summary_rows:
        decision = "EDGE_EVIDENCE_POST_REPLAY_TRIAGE_HELD_MISSING_R51_OUTPUTS_NO_ACTIVATION"
        conclusion = "MISSING_R51_OUTPUTS"
        next_step = "R51_0_OUTPUT_REPAIR_REQUIRED"
    elif not actual_replay_sample_passed:
        decision = "EDGE_EVIDENCE_POST_REPLAY_TRIAGE_HELD_REPLAY_SAMPLE_INSUFFICIENT_NO_ACTIVATION"
        conclusion = "REPLAY_SAMPLE_STILL_INSUFFICIENT"
        next_step = "R51_0B_COLLECTION_OR_REPLAY_COVERAGE_REPAIR"
    elif edge_failed_with_sufficient_sample:
        decision = "EDGE_EVIDENCE_POST_REPLAY_TRIAGE_READY_FOR_DIRECTION_BRAIN_RECONSTRUCTION_NO_ACTIVATION"
        conclusion = "REPLAY_SAMPLE_SUFFICIENT_EDGE_FAILED_AFTER_ATR_SLTP"
        next_step = "R51_2_DIRECTION_AND_R48_BRAIN_GATE_RECONSTRUCTION_NO_ACTIVATION"
    else:
        decision = "EDGE_EVIDENCE_POST_REPLAY_TRIAGE_EDGE_PASSED_REVIEW_ONLY_NO_ACTIVATION"
        conclusion = "EDGE_PASSED_REVIEW_ONLY_STILL_NO_ACTIVATION"
        next_step = "R51_3_BRAIN_CONFIRMATION_AND_SHADOW_REPLAY_REVIEW_ONLY"

    blockers: List[str] = []
    if not r51_report:
        blockers.append("R51_0_REPORT_NOT_LOADED")
    if not summary_rows:
        blockers.append("R51_0_SUMMARY_NOT_LOADED")
    if not actual_replay_sample_passed:
        blockers.append("ACTUAL_REPLAY_TRADE_SAMPLE_INSUFFICIENT")
    if edge_failed_with_sufficient_sample:
        blockers.append("EDGE_FAILED_WITH_SUFFICIENT_REPLAY_SAMPLE")
    if mixed_gate_detected:
        blockers.append("R51_0_MIXED_SAMPLE_GATE_CONTRACT_DETECTED")
    if _safe_int(collection_report.get("fetch_failure_count"), 0) > 0:
        blockers.append("COLLECTION_FETCH_FAILURES_REMAIN_AS_DATA_QUALITY_WARNING")
    if _safe_int(collection_report.get("coverage_failure_count"), 0) > 0:
        blockers.append("INFORMATION_BAR_COVERAGE_CONTRACT_WARNING_REMAINS")

    direction_attr = group_rows(trade_rows, ["execution_mode", "direction", "direction_reason"])
    exit_attr = group_rows(trade_rows, ["execution_mode", "exit_reason"])
    symbol_attr = group_rows(trade_rows, ["execution_mode", "symbol", "bar_family"])

    report: Dict[str, Any] = {
        "version": VERSION,
        "step_name": STEP_NAME,
        "r51_1_status": "EDGE_EVIDENCE_POST_REPLAY_TRIAGE_COMPLETED",
        "r51_1_decision": decision,
        "r51_1_passed": bool(r51_report and summary_rows and actual_replay_sample_passed and not any_edge_passed),
        "source_r51_0_report_loaded": bool(r51_report),
        "source_r51_0_summary_loaded": bool(summary_rows),
        "source_r51_0_trade_rows_loaded": len(trade_rows),
        "source_r51_0_sample_audit_loaded": bool(sample_rows),
        "source_collection_report_loaded": bool(collection_report),
        "source_r51_0_decision": r51_report.get("r51_0_decision"),
        "r51_0_sample_sufficiency_passed": r51_0_sample_pass,
        "actual_replay_trade_sample_sufficiency_passed": actual_replay_sample_passed,
        "mixed_sample_gate_contract_detected": mixed_gate_detected,
        "r51_0_edge_evidence_passed": _bool(r51_report.get("edge_evidence_passed")),
        "edge_evidence_passed_after_triage": any_edge_passed,
        "edge_failed_with_sufficient_replay_sample": edge_failed_with_sufficient_sample,
        "target_reward_r": target_reward_r,
        "atr_rr_breakeven_win_rate_percent": round(_breakeven_win_rate(target_reward_r), 6),
        "min_replay_trades_per_execution_mode": MIN_REPLAY_TRADES_PER_EXECUTION_MODE,
        "execution_mode_count": len(execution_triage),
        "total_replay_trade_count": sum(_safe_int(r.get("trade_count"), 0) for r in execution_triage),
        "collection_source_trade_count": _safe_int(collection_report.get("source_trade_count"), 0),
        "collection_information_bar_count": _safe_int(collection_report.get("information_bar_count"), 0),
        "collection_fetch_failure_count": _safe_int(collection_report.get("fetch_failure_count"), 0),
        "collection_coverage_failure_count": _safe_int(collection_report.get("coverage_failure_count"), 0),
        "primary_conclusion": conclusion,
        "next_step_allowed": next_step,
        "blocker_summary": blockers,
        "blocker_count": len(blockers),
        "execution_triage_path": str(output_dir / EXECUTION_TRIAGE_NAME),
        "direction_attribution_path": str(output_dir / DIRECTION_ATTRIBUTION_NAME),
        "exit_attribution_path": str(output_dir / EXIT_ATTRIBUTION_NAME),
        "symbol_family_attribution_path": str(output_dir / SYMBOL_FAMILY_ATTRIBUTION_NAME),
        "sample_gate_repair_audit_path": str(output_dir / SAMPLE_GATE_REPAIR_NAME),
        "integrity_audit_path": str(output_dir / INTEGRITY_AUDIT_NAME),
        "console_summary_path": str(output_dir / CONSOLE_NAME),
        "report_path": str(output_dir / REPORT_NAME),
        **SAFETY_FLAGS,
    }

    integrity = build_integrity_audit(report)
    integrity_failures = sum(1 for row in integrity if not _bool(row.get("passed")))
    report["integrity_audit_failure_count"] = integrity_failures
    if integrity_failures:
        report["r51_1_passed"] = False
        report["r51_1_decision"] = "EDGE_EVIDENCE_POST_REPLAY_TRIAGE_HELD_INTEGRITY_AUDIT_NO_ACTIVATION"
        report["blocker_summary"] = list(report["blocker_summary"]) + ["INTEGRITY_AUDIT_FAILURES_PRESENT"]
        report["blocker_count"] = len(report["blocker_summary"])

    _write_csv(output_dir / EXECUTION_TRIAGE_NAME, execution_triage, [
        "execution_mode", "trade_count", "cancel_or_block_count", "net_win_rate_percent", "atr_rr_breakeven_win_rate_percent",
        "breakeven_plus_margin_percent", "expectancy_r", "profit_factor", "average_cost_r",
        "sample_gate_passed_by_actual_replay_trades", "edge_metric_gate_passed_by_actual_replay_metrics", "triage_status", "blocker_summary",
    ])
    _write_csv(output_dir / DIRECTION_ATTRIBUTION_NAME, direction_attr, [
        "execution_mode", "direction", "direction_reason", "trade_count", "win_count", "loss_count", "net_win_rate_percent",
        "expectancy_r", "profit_factor", "net_pnl_usd", "average_cost_r", "average_bars_held",
    ])
    _write_csv(output_dir / EXIT_ATTRIBUTION_NAME, exit_attr, [
        "execution_mode", "exit_reason", "trade_count", "win_count", "loss_count", "net_win_rate_percent", "expectancy_r",
        "profit_factor", "net_pnl_usd", "average_cost_r", "average_bars_held",
    ])
    _write_csv(output_dir / SYMBOL_FAMILY_ATTRIBUTION_NAME, symbol_attr, [
        "execution_mode", "symbol", "bar_family", "trade_count", "win_count", "loss_count", "net_win_rate_percent",
        "expectancy_r", "profit_factor", "net_pnl_usd", "average_cost_r", "average_bars_held",
    ])
    _write_csv(output_dir / SAMPLE_GATE_REPAIR_NAME, sample_gate_audit, ["check_name", "passed", "diagnostic_value", "interpretation"])
    _write_csv(output_dir / INTEGRITY_AUDIT_NAME, integrity, ["check_name", "passed", "failure_summary"])
    (output_dir / CONSOLE_NAME).write_text(build_console_summary(report, execution_triage), encoding="utf-8")
    _write_json(output_dir / REPORT_NAME, report)

    if progress:
        print(build_console_summary(report, execution_triage), end="")
    return report


def main(argv: Optional[Sequence[str]] = None) -> Dict[str, Any]:
    parser = argparse.ArgumentParser(description="r51.1 Edge Evidence Post-Replay Triage / No Activation")
    parser.add_argument("--r51-report", default=str(DEFAULT_R51_REPORT))
    parser.add_argument("--r51-summary", default=str(DEFAULT_R51_SUMMARY))
    parser.add_argument("--r51-trades", default=str(DEFAULT_R51_TRADES))
    parser.add_argument("--r51-sample-audit", default=str(DEFAULT_R51_SAMPLE_AUDIT))
    parser.add_argument("--collection-report", default=str(DEFAULT_COLLECTION_REPORT))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite-output", "--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args(argv)
    report = run_post_replay_triage(
        r51_report_path=Path(args.r51_report),
        r51_summary_path=Path(args.r51_summary),
        r51_trades_path=Path(args.r51_trades),
        r51_sample_audit_path=Path(args.r51_sample_audit),
        collection_report_path=Path(args.collection_report),
        output_dir=Path(args.output_dir),
        overwrite_output=args.overwrite_output,
        progress=args.progress,
    )
    if not args.progress:
        path = Path(str(report.get("console_summary_path", "")))
        if path.exists():
            print(path.read_text(encoding="utf-8"), end="")
    return report


if __name__ == "__main__":
    main()
