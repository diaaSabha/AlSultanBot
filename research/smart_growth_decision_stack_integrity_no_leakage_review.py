from __future__ import annotations

import argparse
import csv
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

VERSION = "0.45.6.13-r10.2"
STEP_NAME = "Step r10.2 — Decision Stack Integrity + No-Leakage Review"

DEFAULT_INPUT_DIR = Path("memory/smart_growth_orchestrator_virtual_trader_review")
DEFAULT_OUTPUT_DIR = Path("memory/smart_growth_decision_stack_integrity_no_leakage_review")

DECISION_CSV = "smart_growth_orchestrator_virtual_trader_decisions.csv"
DECISION_JSON = "smart_growth_orchestrator_virtual_trader_decisions.json"
SOURCE_REPORT = "smart_growth_orchestrator_virtual_trader_review_report.json"

REQUIRED_DECISION_COLUMNS = {
    "candidate_id",
    "symbol",
    "timeframe",
    "source_family",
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

ALLOWED_EDGE_COLUMNS = {"expected_edge_score"}
POST_TRADE_COLUMN_TOKENS = {
    "future_pnl",
    "future_return",
    "future_label",
    "realized_pnl",
    "actual_pnl",
    "actual_return",
    "outcome",
    "target",
    "label",
    "win_loss",
    "trade_result",
    "exit_rr_realized",
    "net_pnl",
    "profit_factor",
    "drawdown_after",
    "mfe_after",
    "mae_after",
    "post_trade",
}

ALLOWED_FINAL_DECISIONS = {
    "PAPER_TRADE_REVIEW_ONLY",
    "WATCH_REVIEW_ONLY",
    "SKIP_REVIEW_ONLY",
    "SCALE_REVIEW_ONLY",
}

GOVERNANCE_FALSE_FLAGS = {
    "real_order_request_created",
    "real_order_submitted",
    "live_trading_enabled",
    "next_paperbroker_activation_allowed",
    "next_live_readiness_allowed",
    "paper_trading_activation_allowed",
    "runtime_publish_allowed",
    "config_write_allowed",
    "network_used",
    "private_endpoint_used",
    "signed_request_used",
    "api_key_required",
}

GOVERNANCE_TRUE_FLAGS = {
    "real_data_only",
    "virtual_trader_only",
    "no_real_money_execution",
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
            return [dict(row) for row in reader], fieldnames
    except Exception:
        return [], []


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
        return float(value)
    except (TypeError, ValueError):
        return default


def _load_decisions(input_dir: Path) -> Tuple[List[Dict[str, Any]], List[str], Optional[Path]]:
    csv_path = input_dir / DECISION_CSV
    if csv_path.exists():
        rows, columns = _read_csv(csv_path)
        return rows, columns, csv_path

    json_path = input_dir / DECISION_JSON
    payload = _read_json(json_path)
    decisions = payload.get("decisions", [])
    if isinstance(decisions, list):
        rows = [dict(row) for row in decisions if isinstance(row, Mapping)]
        columns = sorted({str(key) for row in rows for key in row.keys()})
        return rows, columns, json_path if json_path.exists() else None
    return [], [], None


def _column_is_post_trade(column: str) -> bool:
    normalized = column.strip().lower()
    if normalized in ALLOWED_EDGE_COLUMNS:
        return False
    return any(token in normalized for token in POST_TRADE_COLUMN_TOKENS)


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


def _counter_rows(counter: Counter[str], key_name: str) -> List[Dict[str, Any]]:
    total = sum(counter.values())
    rows: List[Dict[str, Any]] = []
    for key, count in sorted(counter.items(), key=lambda item: (-item[1], item[0])):
        share = round((count / total) * 100.0, 6) if total else 0.0
        rows.append({key_name: key, "count": count, "share_percent": share})
    return rows


def run_decision_stack_integrity_no_leakage_review(
    input_dir: Path | str = DEFAULT_INPUT_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    input_dir = Path(input_dir)
    output_dir = Path(output_dir)
    if output_dir.exists() and any(output_dir.iterdir()) and not overwrite:
        raise FileExistsError(f"output directory already exists: {output_dir}; pass overwrite=True")
    output_dir.mkdir(parents=True, exist_ok=True)

    source_report_path = input_dir / SOURCE_REPORT
    source_report = _read_json(source_report_path)
    decisions, decision_columns, decision_source_path = _load_decisions(input_dir)

    blockers: List[str] = []
    if not source_report:
        blockers.append("SOURCE_SMART_GROWTH_REPORT_NOT_FOUND")
    if not decisions:
        blockers.append("SOURCE_DECISION_RECORDS_NOT_FOUND")
    if decision_source_path is None:
        blockers.append("SOURCE_DECISION_FILE_NOT_FOUND")

    column_set = {str(column) for column in decision_columns}
    missing_columns = sorted(REQUIRED_DECISION_COLUMNS.difference(column_set))
    post_trade_columns = sorted(column for column in column_set if _column_is_post_trade(column))

    if missing_columns:
        blockers.append("DECISION_INPUT_SCHEMA_MISSING_REQUIRED_COLUMNS")
    if post_trade_columns:
        blockers.append("POST_TRADE_OR_FUTURE_COLUMN_PRESENT_IN_DECISION_STACK")

    final_decisions = [str(row.get("final_decision", "UNKNOWN")) for row in decisions]
    invalid_final_decisions = sorted({value for value in final_decisions if value not in ALLOWED_FINAL_DECISIONS})
    if invalid_final_decisions:
        blockers.append("INVALID_FINAL_DECISION_VALUE_DETECTED")

    decision_report_count = int(source_report.get("evaluated_decision_count", 0) or 0)
    decision_count_reconciliation_passed = bool(not decisions or decision_report_count == len(decisions))
    if decisions and decision_report_count != len(decisions):
        blockers.append("DECISION_COUNT_RECONCILIATION_FAILED")

    no_order_row_failures = 0
    for row in decisions:
        no_request = _boolish(row.get("no_real_order_request_created"))
        no_submit = _boolish(row.get("no_real_order_submitted"))
        if no_request is not True or no_submit is not True:
            no_order_row_failures += 1
    if no_order_row_failures:
        blockers.append("DECISION_ROW_ORDER_GOVERNANCE_FLAG_FAILED")

    governance_failures: List[str] = []
    for flag in sorted(GOVERNANCE_FALSE_FLAGS):
        if _boolish(source_report.get(flag)) is not False:
            governance_failures.append(f"{flag}_NOT_FALSE")
    for flag in sorted(GOVERNANCE_TRUE_FLAGS):
        if _boolish(source_report.get(flag)) is not True:
            governance_failures.append(f"{flag}_NOT_TRUE")
    if governance_failures:
        blockers.append("SOURCE_REPORT_GOVERNANCE_FLAGS_FAILED")

    stack_scores = [_safe_float(row.get("stack_score"), 0.0) for row in decisions]
    invalid_stack_score_count = sum(1 for score in stack_scores if score < 0.0 or score > 1.0)
    if invalid_stack_score_count:
        blockers.append("STACK_SCORE_OUT_OF_RANGE")

    decision_distribution = _counter_rows(Counter(final_decisions), "final_decision")
    symbol_distribution = _counter_rows(Counter(str(row.get("symbol", "UNKNOWN")) for row in decisions), "symbol")
    timeframe_distribution = _counter_rows(Counter(str(row.get("timeframe", "UNKNOWN")) for row in decisions), "timeframe")
    blocked_reason_distribution = _counter_rows(Counter(str(row.get("decision_reason", "UNKNOWN")) for row in decisions), "decision_reason")

    source_decision = str(source_report.get("smart_growth_orchestrator_decision", ""))
    source_ready = source_decision == "SMART_GROWTH_ORCHESTRATOR_VIRTUAL_TRADER_REVIEW_READY_FOR_REVIEW"
    if source_report and not source_ready:
        blockers.append("SOURCE_SMART_GROWTH_NOT_READY_FOR_INTEGRITY_REVIEW")

    report: Dict[str, Any] = {
        "decision_stack_integrity_status": "DECISION_STACK_INTEGRITY_NO_LEAKAGE_REVIEW_COMPLETED",
        "decision_stack_integrity_decision": (
            "DECISION_STACK_INTEGRITY_NO_LEAKAGE_REVIEW_READY_FOR_WALK_FORWARD"
            if not blockers
            else "DECISION_STACK_INTEGRITY_NO_LEAKAGE_REVIEW_HELD_FOR_REPAIR"
        ),
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _utc_now(),
        "input_dir": str(input_dir),
        "output_dir": str(output_dir),
        "source_report_path": str(source_report_path) if source_report_path.exists() else None,
        "source_decision_file_path": str(decision_source_path) if decision_source_path else None,
        "source_smart_growth_decision": source_decision,
        "source_smart_growth_ready": source_ready,
        "source_evaluated_decision_count": decision_report_count,
        "evaluated_decision_count": len(decisions),
        "decision_count_reconciliation_passed": decision_count_reconciliation_passed,
        "decision_input_schema_passed": not missing_columns,
        "missing_required_decision_column_count": len(missing_columns),
        "missing_required_decision_columns": missing_columns,
        "leakage_column_audit_passed": not post_trade_columns,
        "post_trade_column_used_for_decision": bool(post_trade_columns),
        "future_outcome_column_used_for_decision": bool(post_trade_columns),
        "realized_pnl_used_for_decision": any("realized" in c.lower() or "net_pnl" in c.lower() for c in post_trade_columns),
        "post_trade_or_future_column_count": len(post_trade_columns),
        "post_trade_or_future_columns": post_trade_columns,
        "invalid_final_decision_count": len(invalid_final_decisions),
        "invalid_final_decisions": invalid_final_decisions,
        "invalid_stack_score_count": invalid_stack_score_count,
        "no_order_row_failure_count": no_order_row_failures,
        "source_governance_failure_count": len(governance_failures),
        "source_governance_failures": governance_failures,
        "decision_distribution_created": True,
        "symbol_timeframe_distribution_created": True,
        "blocked_reason_distribution_created": True,
        "decision_distribution": decision_distribution,
        "symbol_distribution_top_count": len(symbol_distribution),
        "timeframe_distribution_top_count": len(timeframe_distribution),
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
        "next_decision_stack_walk_forward_review_required": not blockers,
        "next_paperbroker_activation_allowed": False,
        "next_live_readiness_allowed": False,
        "blocker_summary": blockers,
        "output_files": {
            "report": str(output_dir / "decision_stack_integrity_no_leakage_review_report.json"),
            "leakage_columns": str(output_dir / "decision_stack_leakage_column_audit.csv"),
            "decision_distribution": str(output_dir / "decision_stack_decision_distribution.csv"),
            "symbol_distribution": str(output_dir / "decision_stack_symbol_distribution.csv"),
            "timeframe_distribution": str(output_dir / "decision_stack_timeframe_distribution.csv"),
            "blocked_reason_distribution": str(output_dir / "decision_stack_blocked_reason_distribution.csv"),
        },
    }

    leakage_rows = [
        {"column_name": column, "audit_result": "POST_TRADE_OR_FUTURE_COLUMN_BLOCKED"}
        for column in post_trade_columns
    ]
    if not leakage_rows:
        leakage_rows = [{"column_name": "NONE", "audit_result": "NO_POST_TRADE_OR_FUTURE_COLUMNS_DETECTED"}]

    _write_json(output_dir / "decision_stack_integrity_no_leakage_review_report.json", report)
    _write_csv(output_dir / "decision_stack_leakage_column_audit.csv", leakage_rows, ["column_name", "audit_result"])
    _write_csv(output_dir / "decision_stack_decision_distribution.csv", decision_distribution, ["final_decision", "count", "share_percent"])
    _write_csv(output_dir / "decision_stack_symbol_distribution.csv", symbol_distribution, ["symbol", "count", "share_percent"])
    _write_csv(output_dir / "decision_stack_timeframe_distribution.csv", timeframe_distribution, ["timeframe", "count", "share_percent"])
    _write_csv(output_dir / "decision_stack_blocked_reason_distribution.csv", blocked_reason_distribution, ["decision_reason", "count", "share_percent"])
    _write_json(output_dir / "decision_stack_integrity_no_leakage_artifact_manifest.json", {
        "version": VERSION,
        "created_utc": report["created_utc"],
        "artifacts": list(report["output_files"].values()) + [str(output_dir / "decision_stack_integrity_no_leakage_artifact_manifest.json")],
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
            "decision_stack_integrity_status",
            "decision_stack_integrity_decision",
            "version",
            "source_smart_growth_ready",
            "evaluated_decision_count",
            "decision_count_reconciliation_passed",
            "decision_input_schema_passed",
            "leakage_column_audit_passed",
            "post_trade_column_used_for_decision",
            "future_outcome_column_used_for_decision",
            "realized_pnl_used_for_decision",
            "invalid_final_decision_count",
            "invalid_stack_score_count",
            "no_order_row_failure_count",
            "source_governance_failure_count",
            "next_decision_stack_walk_forward_review_required",
            "next_paperbroker_activation_allowed",
            "next_live_readiness_allowed",
            "blocker_summary",
            "output_dir",
        ]:
            print(f"{key}={report[key]}")
    return report


# Stable alias for tests and command-line users.
def run_default_decision_stack_integrity_no_leakage_review(**kwargs: Any) -> Dict[str, Any]:
    return run_decision_stack_integrity_no_leakage_review(**kwargs)


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--input-dir", default=str(DEFAULT_INPUT_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args(argv)
    report = run_decision_stack_integrity_no_leakage_review(
        input_dir=Path(args.input_dir),
        output_dir=Path(args.output_dir),
        overwrite=args.overwrite,
        progress=args.progress,
    )
    return 0 if not report.get("blocker_summary") else 1


if __name__ == "__main__":
    raise SystemExit(main())
