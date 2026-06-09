from __future__ import annotations

import argparse
import csv
import json
import math
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

VERSION = "0.45.6.14-r10.3"
STEP_NAME = "Step r10.3 — Decision Stack Walk-Forward Review"

DEFAULT_INPUT_DIR = Path("memory/smart_growth_orchestrator_virtual_trader_review")
DEFAULT_INTEGRITY_INPUT_DIR = Path("memory/smart_growth_decision_stack_integrity_no_leakage_review")
DEFAULT_OUTPUT_DIR = Path("memory/smart_growth_decision_stack_walk_forward_review")

DECISION_CSV = "smart_growth_orchestrator_virtual_trader_decisions.csv"
SOURCE_REPORT = "smart_growth_orchestrator_virtual_trader_review_report.json"
INTEGRITY_REPORT = "decision_stack_integrity_no_leakage_review_report.json"

READY_DECISION = "DECISION_STACK_WALK_FORWARD_REVIEW_READY_FOR_MONTE_CARLO"
HELD_DECISION = "DECISION_STACK_WALK_FORWARD_REVIEW_HELD_FOR_REPAIR"
COMPLETED_STATUS = "DECISION_STACK_WALK_FORWARD_REVIEW_COMPLETED"

REQUIRED_DECISION_COLUMNS = {
    "candidate_id",
    "symbol",
    "timeframe",
    "final_decision",
    "stack_score",
    "opportunity_score",
    "market_context_score",
    "risk_score",
    "capital_score",
    "leverage_score",
    "exit_quality_score",
    "confidence",
    "expected_edge_score",
    "paper_trade_review_only",
    "watch_review_only",
    "skip_review_only",
    "scale_review_only",
    "no_real_order_request_created",
    "no_real_order_submitted",
    "decision_reason",
}

TRADE_DECISIONS = {"PAPER_TRADE_REVIEW_ONLY", "SCALE_REVIEW_ONLY"}
WATCH_DECISIONS = {"WATCH_REVIEW_ONLY"}
SKIP_DECISIONS = {"SKIP_REVIEW_ONLY"}

GOVERNANCE_FALSE_FLAGS = {
    "paper_execution_enabled",
    "paperbroker_activation_allowed",
    "paper_order_request_created",
    "real_order_request_created",
    "real_order_submitted",
    "live_trading_enabled",
    "network_used",
    "api_key_required",
    "private_endpoint_used",
    "signed_request_used",
    "config_write_allowed",
    "runtime_publish_allowed",
    "next_paperbroker_activation_allowed",
    "next_live_readiness_allowed",
}


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _read_json(path: Path) -> Dict[str, Any]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}
    return payload if isinstance(payload, dict) else {}


def _read_csv(path: Path) -> Tuple[List[Dict[str, str]], List[str]]:
    try:
        with path.open("r", encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            fieldnames = [str(name) for name in (reader.fieldnames or [])]
            return [dict(row) for row in reader if row], fieldnames
    except Exception:
        return [], []


def _write_json(path: Path, payload: Mapping[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False, sort_keys=True), encoding="utf-8")


def _write_csv(path: Path, rows: Sequence[Mapping[str, Any]], fieldnames: Sequence[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(fieldnames))
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key, "") for key in fieldnames})


def _boolish(value: Any) -> Optional[bool]:
    if isinstance(value, bool):
        return value
    if value is None:
        return None
    text = str(value).strip().lower()
    if text in {"true", "1", "yes", "y", "pass", "passed", "ready", "ok"}:
        return True
    if text in {"false", "0", "no", "n", "fail", "failed", "held", "blocked"}:
        return False
    return None


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return default
    if math.isnan(parsed) or math.isinf(parsed):
        return default
    return parsed


def _mean(values: Sequence[float]) -> float:
    return round(sum(values) / len(values), 6) if values else 0.0


def _share(count: int, total: int) -> float:
    return round((count / total) * 100.0, 6) if total else 0.0


def _chunk_rows(rows: Sequence[Mapping[str, Any]], requested_window_count: int = 8) -> List[List[Mapping[str, Any]]]:
    if not rows:
        return []
    window_count = max(1, min(requested_window_count, len(rows)))
    base = len(rows) // window_count
    remainder = len(rows) % window_count
    windows: List[List[Mapping[str, Any]]] = []
    start = 0
    for idx in range(window_count):
        size = base + (1 if idx < remainder else 0)
        end = start + size
        windows.append(list(rows[start:end]))
        start = end
    return [window for window in windows if window]


def _window_row(window_id: str, rows: Sequence[Mapping[str, Any]], global_average_score: float) -> Dict[str, Any]:
    total = len(rows)
    decisions = [str(row.get("final_decision", "UNKNOWN")) for row in rows]
    stack_scores = [_safe_float(row.get("stack_score"), 0.0) for row in rows]
    edge_scores = [_safe_float(row.get("expected_edge_score"), 0.0) for row in rows]
    paper_count = sum(1 for value in decisions if value in TRADE_DECISIONS)
    watch_count = sum(1 for value in decisions if value in WATCH_DECISIONS)
    skip_count = sum(1 for value in decisions if value in SKIP_DECISIONS)
    avg_stack = _mean(stack_scores)
    score_degradation = max(0.0, round(global_average_score - avg_stack, 6))
    score_degradation_percent = round((score_degradation / global_average_score) * 100.0, 6) if global_average_score > 0 else 0.0
    symbol_count = len({str(row.get("symbol", "UNKNOWN")) for row in rows})
    timeframe_count = len({str(row.get("timeframe", "UNKNOWN")) for row in rows})
    reason_counter = Counter(str(row.get("decision_reason", "UNKNOWN")) for row in rows)
    dominant_reason, dominant_reason_count = reason_counter.most_common(1)[0] if reason_counter else ("UNKNOWN", 0)
    return {
        "window_id": window_id,
        "window_method": "ROW_ORDER_WALK_FORWARD_PROXY_REAL_DATA_DECISION_STACK",
        "decision_count": total,
        "paper_trade_review_count": paper_count,
        "watch_review_count": watch_count,
        "skip_review_count": skip_count,
        "paper_trade_share_percent": _share(paper_count, total),
        "watch_share_percent": _share(watch_count, total),
        "skip_share_percent": _share(skip_count, total),
        "average_stack_score": avg_stack,
        "minimum_stack_score": round(min(stack_scores), 6) if stack_scores else 0.0,
        "maximum_stack_score": round(max(stack_scores), 6) if stack_scores else 0.0,
        "average_expected_edge_score": _mean(edge_scores),
        "score_degradation_vs_global": score_degradation,
        "score_degradation_percent_vs_global": score_degradation_percent,
        "symbol_count": symbol_count,
        "timeframe_count": timeframe_count,
        "dominant_decision_reason": dominant_reason,
        "dominant_decision_reason_share_percent": _share(dominant_reason_count, total),
        "window_has_trade_candidate": paper_count > 0,
        "window_stability_passed": bool(total > 0 and score_degradation_percent <= 40.0),
        "no_order_created": True,
    }


def _counter_rows(counter: Counter[str], key_name: str) -> List[Dict[str, Any]]:
    total = sum(counter.values())
    return [
        {key_name: key, "count": count, "share_percent": _share(count, total)}
        for key, count in sorted(counter.items(), key=lambda item: (-item[1], item[0]))
    ]


def run_decision_stack_walk_forward_review(
    input_dir: Path | str = DEFAULT_INPUT_DIR,
    integrity_input_dir: Path | str = DEFAULT_INTEGRITY_INPUT_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
    window_count: int = 8,
) -> Dict[str, Any]:
    input_dir = Path(input_dir)
    integrity_input_dir = Path(integrity_input_dir)
    output_dir = Path(output_dir)
    if output_dir.exists() and any(output_dir.iterdir()) and not overwrite:
        raise FileExistsError(f"output directory already exists: {output_dir}; pass overwrite=True")
    output_dir.mkdir(parents=True, exist_ok=True)

    source_report = _read_json(input_dir / SOURCE_REPORT)
    integrity_report = _read_json(integrity_input_dir / INTEGRITY_REPORT)
    decisions, decision_columns = _read_csv(input_dir / DECISION_CSV)

    blockers: List[str] = []
    if not source_report:
        blockers.append("SOURCE_SMART_GROWTH_REPORT_NOT_FOUND")
    if not integrity_report:
        blockers.append("SOURCE_INTEGRITY_REPORT_NOT_FOUND")
    if not decisions:
        blockers.append("SOURCE_DECISION_RECORDS_NOT_FOUND")

    missing_columns = sorted(REQUIRED_DECISION_COLUMNS.difference(set(decision_columns)))
    if missing_columns:
        blockers.append("DECISION_STACK_WALK_FORWARD_SCHEMA_MISSING_COLUMNS")

    source_ready = source_report.get("smart_growth_orchestrator_decision") == "SMART_GROWTH_ORCHESTRATOR_VIRTUAL_TRADER_REVIEW_READY_FOR_REVIEW"
    integrity_ready = integrity_report.get("decision_stack_integrity_decision") == "DECISION_STACK_INTEGRITY_NO_LEAKAGE_REVIEW_READY_FOR_WALK_FORWARD"
    integrity_clean = bool(integrity_report.get("leakage_column_audit_passed", False)) and not bool(integrity_report.get("post_trade_column_used_for_decision", True))
    if source_report and not source_ready:
        blockers.append("SOURCE_SMART_GROWTH_NOT_READY_FOR_WALK_FORWARD")
    if integrity_report and not integrity_ready:
        blockers.append("SOURCE_INTEGRITY_REVIEW_NOT_READY_FOR_WALK_FORWARD")
    if integrity_report and not integrity_clean:
        blockers.append("SOURCE_INTEGRITY_LEAKAGE_AUDIT_NOT_CLEAN")

    governance_failures: List[str] = []
    merged_governance = dict(source_report)
    merged_governance.update({f"integrity_{k}": v for k, v in integrity_report.items()})
    for flag in sorted(GOVERNANCE_FALSE_FLAGS):
        values = [source_report.get(flag), integrity_report.get(flag)]
        for value in values:
            if value is not None and _boolish(value) is not False:
                governance_failures.append(f"{flag}_NOT_FALSE")
                break
    if governance_failures:
        blockers.append("SOURCE_GOVERNANCE_FLAGS_FAILED")

    total_scores = [_safe_float(row.get("stack_score"), 0.0) for row in decisions]
    global_average_stack_score = _mean(total_scores)
    windows = _chunk_rows(decisions, window_count)
    window_rows = [_window_row(f"WF_WINDOW_{idx + 1:02d}", window, global_average_stack_score) for idx, window in enumerate(windows)]

    if decisions and not window_rows:
        blockers.append("WALK_FORWARD_WINDOWS_NOT_CREATED")

    positive_windows = sum(1 for row in window_rows if bool(row["window_has_trade_candidate"]))
    stability_passed_windows = sum(1 for row in window_rows if bool(row["window_stability_passed"]))
    positive_window_share = _share(positive_windows, len(window_rows))
    stability_window_share = _share(stability_passed_windows, len(window_rows))
    max_degradation = max((float(row["score_degradation_percent_vs_global"]) for row in window_rows), default=0.0)
    avg_degradation = _mean([float(row["score_degradation_percent_vs_global"]) for row in window_rows])

    decision_counter = Counter(str(row.get("final_decision", "UNKNOWN")) for row in decisions)
    symbol_counter = Counter(str(row.get("symbol", "UNKNOWN")) for row in decisions)
    timeframe_counter = Counter(str(row.get("timeframe", "UNKNOWN")) for row in decisions)
    reason_counter = Counter(str(row.get("decision_reason", "UNKNOWN")) for row in decisions)

    decision_stability_passed = bool(window_rows and stability_window_share >= 75.0 and max_degradation <= 40.0)
    window_distribution_created = bool(window_rows)
    oos_degradation_review_created = bool(window_rows)
    if window_rows and not decision_stability_passed:
        blockers.append("DECISION_STACK_WINDOW_STABILITY_REVIEW_FAILED")

    report: Dict[str, Any] = {
        "decision_stack_walk_forward_status": COMPLETED_STATUS,
        "decision_stack_walk_forward_decision": READY_DECISION if not blockers else HELD_DECISION,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _utc_now(),
        "input_dir": str(input_dir),
        "integrity_input_dir": str(integrity_input_dir),
        "output_dir": str(output_dir),
        "source_smart_growth_ready": source_ready,
        "source_integrity_review_ready": integrity_ready,
        "source_integrity_leakage_clean": integrity_clean,
        "evaluated_decision_count": len(decisions),
        "walk_forward_window_count": len(window_rows),
        "requested_window_count": int(window_count),
        "positive_trade_candidate_window_count": positive_windows,
        "positive_trade_candidate_window_share_percent": positive_window_share,
        "stability_passed_window_count": stability_passed_windows,
        "stability_passed_window_share_percent": stability_window_share,
        "global_average_stack_score": global_average_stack_score,
        "average_oos_degradation_percent": avg_degradation,
        "maximum_oos_degradation_percent": round(max_degradation, 6),
        "decision_stability_review_created": True,
        "decision_stability_passed": decision_stability_passed,
        "window_distribution_created": window_distribution_created,
        "oos_degradation_review_created": oos_degradation_review_created,
        "decision_distribution_created": True,
        "symbol_timeframe_distribution_created": True,
        "blocked_reason_distribution_created": True,
        "missing_required_decision_column_count": len(missing_columns),
        "missing_required_decision_columns": missing_columns,
        "source_governance_failure_count": len(governance_failures),
        "source_governance_failures": sorted(set(governance_failures)),
        "real_data_only": True,
        "virtual_trader_only": True,
        "paper_execution_enabled": False,
        "paperbroker_activation_allowed": False,
        "paper_order_request_created": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading_enabled": False,
        "network_used": False,
        "api_key_required": False,
        "private_endpoint_used": False,
        "signed_request_used": False,
        "config_write_allowed": False,
        "runtime_publish_allowed": False,
        "next_decision_stack_monte_carlo_review_required": not blockers,
        "next_paperbroker_activation_allowed": False,
        "next_live_readiness_allowed": False,
        "blocker_summary": blockers,
        "output_files": {
            "report": str(output_dir / "decision_stack_walk_forward_review_report.json"),
            "windows": str(output_dir / "decision_stack_walk_forward_windows.csv"),
            "decision_distribution": str(output_dir / "decision_stack_walk_forward_decision_distribution.csv"),
            "symbol_distribution": str(output_dir / "decision_stack_walk_forward_symbol_distribution.csv"),
            "timeframe_distribution": str(output_dir / "decision_stack_walk_forward_timeframe_distribution.csv"),
            "blocked_reason_distribution": str(output_dir / "decision_stack_walk_forward_blocked_reason_distribution.csv"),
        },
    }

    _write_json(output_dir / "decision_stack_walk_forward_review_report.json", report)
    _write_csv(output_dir / "decision_stack_walk_forward_windows.csv", window_rows, [
        "window_id",
        "window_method",
        "decision_count",
        "paper_trade_review_count",
        "watch_review_count",
        "skip_review_count",
        "paper_trade_share_percent",
        "watch_share_percent",
        "skip_share_percent",
        "average_stack_score",
        "minimum_stack_score",
        "maximum_stack_score",
        "average_expected_edge_score",
        "score_degradation_vs_global",
        "score_degradation_percent_vs_global",
        "symbol_count",
        "timeframe_count",
        "dominant_decision_reason",
        "dominant_decision_reason_share_percent",
        "window_has_trade_candidate",
        "window_stability_passed",
        "no_order_created",
    ])
    _write_csv(output_dir / "decision_stack_walk_forward_decision_distribution.csv", _counter_rows(decision_counter, "final_decision"), ["final_decision", "count", "share_percent"])
    _write_csv(output_dir / "decision_stack_walk_forward_symbol_distribution.csv", _counter_rows(symbol_counter, "symbol"), ["symbol", "count", "share_percent"])
    _write_csv(output_dir / "decision_stack_walk_forward_timeframe_distribution.csv", _counter_rows(timeframe_counter, "timeframe"), ["timeframe", "count", "share_percent"])
    _write_csv(output_dir / "decision_stack_walk_forward_blocked_reason_distribution.csv", _counter_rows(reason_counter, "decision_reason"), ["decision_reason", "count", "share_percent"])
    _write_json(output_dir / "decision_stack_walk_forward_artifact_manifest.json", {
        "version": VERSION,
        "created_utc": report["created_utc"],
        "artifacts": list(report["output_files"].values()) + [str(output_dir / "decision_stack_walk_forward_artifact_manifest.json")],
        "governance": {
            "real_data_only": True,
            "virtual_trader_only": True,
            "paper_execution_enabled": False,
            "real_order_request_created": False,
            "real_order_submitted": False,
            "live_trading_enabled": False,
        },
    })

    if progress:
        for key in [
            "decision_stack_walk_forward_status",
            "decision_stack_walk_forward_decision",
            "version",
            "source_smart_growth_ready",
            "source_integrity_review_ready",
            "source_integrity_leakage_clean",
            "evaluated_decision_count",
            "walk_forward_window_count",
            "positive_trade_candidate_window_share_percent",
            "stability_passed_window_share_percent",
            "average_oos_degradation_percent",
            "maximum_oos_degradation_percent",
            "decision_stability_review_created",
            "decision_stability_passed",
            "window_distribution_created",
            "oos_degradation_review_created",
            "next_decision_stack_monte_carlo_review_required",
            "next_paperbroker_activation_allowed",
            "next_live_readiness_allowed",
            "blocker_summary",
            "output_dir",
        ]:
            print(f"{key}={report[key]}")
    return report


def run_default_decision_stack_walk_forward_review(*args: Any, **kwargs: Any) -> Dict[str, Any]:
    return run_decision_stack_walk_forward_review(*args, **kwargs)


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--input-dir", default=str(DEFAULT_INPUT_DIR))
    parser.add_argument("--integrity-input-dir", default=str(DEFAULT_INTEGRITY_INPUT_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--window-count", type=int, default=8)
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args(argv)
    report = run_decision_stack_walk_forward_review(
        input_dir=Path(args.input_dir),
        integrity_input_dir=Path(args.integrity_input_dir),
        output_dir=Path(args.output_dir),
        overwrite=args.overwrite,
        progress=args.progress,
        window_count=args.window_count,
    )
    return 0 if not report.get("blocker_summary") else 1


if __name__ == "__main__":
    raise SystemExit(main())
