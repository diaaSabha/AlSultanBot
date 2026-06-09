"""CleanFull v0.45.4.2 Adaptive Market Intelligence Report Reader.

Reads the v0.45.4.0 adaptive market intelligence outputs and produces a decision
explainability review. This is research-only and does not activate strategy runtime,
paper trading, live trading, network access, or order paths.
"""
from __future__ import annotations

import argparse
import csv
import json
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

CONFIG_PATH = Path("config/adaptive_market_intelligence_report_reader.json")
OUTPUT_ROOT = Path("memory/adaptive_market_intelligence_report_reader")
RUN_ID = "LOCAL-CLEANFULL-4541-ADAPTIVE-MARKET-INTELLIGENCE-REPORT-READER"


def _load_config() -> dict[str, Any]:
    return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))


def _ensure_output(overwrite: bool) -> Path:
    out = OUTPUT_ROOT / RUN_ID
    if overwrite and out.exists():
        for path in sorted(out.rglob("*"), reverse=True):
            if path.is_file():
                path.unlink()
            elif path.is_dir():
                path.rmdir()
    out.mkdir(parents=True, exist_ok=True)
    return out


def _read_csv(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def _write_csv(path: Path, rows: list[dict[str, Any]], fieldnames: list[str] | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if fieldnames is None:
        keys: list[str] = []
        for row in rows:
            for key in row:
                if key not in keys:
                    keys.append(key)
        fieldnames = keys
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None or value == "":
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def _safe_int(value: Any, default: int = 0) -> int:
    try:
        if value is None or value == "":
            return default
        return int(float(value))
    except (TypeError, ValueError):
        return default


def _source_paths(source_dir: Path, required: list[str]) -> dict[str, Path]:
    return {name: source_dir / name for name in required}


def _validate_source(source_dir: Path, required: list[str]) -> tuple[bool, list[str], dict[str, Path]]:
    paths = _source_paths(source_dir, required)
    blockers: list[str] = []
    if not source_dir.exists():
        blockers.append("SOURCE_ADAPTIVE_MARKET_INTELLIGENCE_DIRECTORY_MISSING")
    for name, path in paths.items():
        if not path.exists():
            blockers.append(f"MISSING_SOURCE_FILE::{name}")
    return len(blockers) == 0, blockers, paths


def _load_source_report(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {"json_error": "SOURCE_REPORT_JSON_INVALID"}


def _market_state_summary(source_report: dict[str, Any], market_states: list[dict[str, str]]) -> list[dict[str, Any]]:
    distribution = source_report.get("market_state_distribution", {})
    if not isinstance(distribution, dict) or not distribution:
        counts = Counter(row.get("market_state", "UNKNOWN") for row in market_states)
        distribution = dict(counts)
    total = sum(_safe_int(value) for value in distribution.values())
    rows: list[dict[str, Any]] = []
    for state, count_raw in sorted(distribution.items(), key=lambda item: str(item[0])):
        count = _safe_int(count_raw)
        share = count / total * 100.0 if total else 0.0
        rows.append({"market_state": state, "observation_count": count, "share_percent": round(share, 6)})
    return rows


def _decision_explanations(selector_rows: list[dict[str, str]], performance_rows: list[dict[str, str]], health_rows: list[dict[str, str]], risk_rows: list[dict[str, str]], recalibration_rows: list[dict[str, str]]) -> list[dict[str, Any]]:
    perf_map = {(row.get("strategy_family", ""), row.get("market_state", "")): row for row in performance_rows}
    risk_map = {(row.get("strategy_family", ""), row.get("market_state", "")): row for row in risk_rows}
    recal_map = {(row.get("strategy_family", ""), row.get("market_state", "")): row for row in recalibration_rows}
    health_map: dict[tuple[str, str], list[dict[str, str]]] = defaultdict(list)
    for row in health_rows:
        health_map[(row.get("strategy_family", ""), row.get("market_state", ""))].append(row)

    rows: list[dict[str, Any]] = []
    for selector in selector_rows:
        family = selector.get("strategy_family", "")
        state = selector.get("market_state", "")
        key = (family, state)
        perf = perf_map.get(key, {})
        risk = risk_map.get(key, {})
        recal = recal_map.get(key, {})
        cell_health = health_map.get(key, [])
        health_statuses = sorted({item.get("health_status", "") for item in cell_health if item.get("health_status", "")})
        selector_decision = selector.get("selector_decision", "")
        selector_reason = selector.get("selector_reason", selector.get("reason", ""))
        explainability_tag = "DISABLED_CELL"
        if selector_decision == "ALLOW" and health_statuses and all(status == "HEALTHY" for status in health_statuses):
            explainability_tag = "ALLOWED_AND_HEALTHY_RESEARCH_CELL"
        elif selector_decision == "ALLOW":
            explainability_tag = "ALLOWED_BUT_HEALTH_REVIEW_REQUIRED"
        elif selector_reason == "MARKET_STATE_DEFENSIVE":
            explainability_tag = "DISABLED_BY_DEFENSIVE_MARKET_STATE"
        elif "EXPECTANCY" in selector_reason:
            explainability_tag = "DISABLED_BY_EXPECTANCY"
        elif "PROFIT_FACTOR" in selector_reason:
            explainability_tag = "DISABLED_BY_PROFIT_FACTOR"
        elif "INSUFFICIENT" in selector_reason:
            explainability_tag = "DISABLED_BY_SAMPLE_SIZE"
        rows.append(
            {
                "strategy_family": family,
                "market_state": state,
                "selector_decision": selector_decision,
                "selector_reason": selector_reason,
                "event_count": _safe_int(perf.get("event_count", selector.get("event_count", 0))),
                "expectancy_bps": round(_safe_float(perf.get("expectancy_bps", selector.get("expectancy_bps", 0.0))), 6),
                "profit_factor": round(_safe_float(perf.get("profit_factor", selector.get("profit_factor", 0.0))), 6),
                "positive_share_percent": round(_safe_float(perf.get("positive_share_percent", 0.0)), 6),
                "sl_hit_share_percent": round(_safe_float(perf.get("sl_hit_share_percent", 0.0)), 6),
                "health_statuses": ";".join(health_statuses) if health_statuses else "NO_HEALTH_ROW",
                "risk_multiplier_review": round(_safe_float(risk.get("risk_multiplier_review", 0.0)), 6),
                "max_leverage_review_only": round(_safe_float(risk.get("max_leverage_review_only", 0.0)), 6),
                "risk_governor_reason": risk.get("risk_governor_reason", "MISSING_RISK_ROW"),
                "recalibration_action": recal.get("recalibration_action", "MISSING_RECALIBRATION_ROW"),
                "explainability_tag": explainability_tag,
                "runtime_enabled": False,
                "paper_trading_enabled": False,
            }
        )
    return rows


def _reason_summary(explanation_rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    counts = Counter(str(row.get("selector_reason", "")) for row in explanation_rows if row.get("selector_decision") == "DISABLE")
    return [{"selector_reason": reason or "UNKNOWN", "disabled_cell_count": count} for reason, count in sorted(counts.items())]


def _recalibration_summary(recalibration_rows: list[dict[str, str]]) -> list[dict[str, Any]]:
    counts = Counter(row.get("recalibration_action", "UNKNOWN") for row in recalibration_rows)
    return [{"recalibration_action": action, "cell_count": count} for action, count in sorted(counts.items())]


def _allowed_cells(explanation_rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows = [row for row in explanation_rows if row.get("selector_decision") == "ALLOW"]
    return sorted(rows, key=lambda row: (-_safe_float(row.get("expectancy_bps")), -_safe_float(row.get("profit_factor"))))


def _disabled_cells(explanation_rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows = [row for row in explanation_rows if row.get("selector_decision") == "DISABLE"]
    return sorted(rows, key=lambda row: (str(row.get("selector_reason")), str(row.get("strategy_family")), str(row.get("market_state"))))


def _review_checks(config: dict[str, Any], source_report: dict[str, Any], source_valid: bool, explanation_rows: list[dict[str, Any]], market_state_rows: list[dict[str, Any]], health_rows: list[dict[str, str]], risk_rows: list[dict[str, str]], recalibration_rows: list[dict[str, str]]) -> list[dict[str, Any]]:
    params = config["explainability_review"]
    allowed = _allowed_cells(explanation_rows)
    disabled = _disabled_cells(explanation_rows)
    allowed_share = len(allowed) / len(explanation_rows) * 100.0 if explanation_rows else 0.0
    source_runtime_locked = not bool(source_report.get("strategy_runtime_enabled", True)) and not bool(source_report.get("paper_trading_enabled", True)) and not bool(source_report.get("live_trading_enabled", True))
    allowed_keys = {(row["strategy_family"], row["market_state"]) for row in allowed}
    health_keys = {(row.get("strategy_family", ""), row.get("market_state", "")) for row in health_rows}
    risk_keys = {(row.get("strategy_family", ""), row.get("market_state", "")) for row in risk_rows}
    checks = [
        ("SOURCE_OUTPUTS_PRESENT", source_valid),
        ("SOURCE_FOUNDATION_READY", source_report.get("adaptive_market_intelligence_decision") == "ADAPTIVE_MARKET_INTELLIGENCE_RESEARCH_FOUNDATION_READY_FOR_REVIEW"),
        ("CANONICAL_DATASET_PASSED", bool(source_report.get("canonical_dataset_passed"))),
        ("MARKET_STATE_DISTRIBUTION_PRESENT", bool(market_state_rows) if params["require_market_state_distribution"] else True),
        ("MIN_ALLOWED_CELL_COUNT", len(allowed) >= int(params["minimum_allowed_cell_count"])),
        ("MAX_ALLOWED_SHARE_NOT_TOO_LOOSE", allowed_share <= float(params["maximum_allowed_share_percent"])),
        ("MIN_DISABLED_CELL_COUNT", len(disabled) >= int(params["minimum_disabled_cell_count"])),
        ("ALLOWED_CELLS_HAVE_HEALTH", allowed_keys.issubset(health_keys) if params["require_allowed_cells_have_health"] else True),
        ("ALLOWED_CELLS_HAVE_RISK_REVIEW", allowed_keys.issubset(risk_keys) if params["require_allowed_cells_have_risk_review"] else True),
        ("RECALIBRATION_ROWS_PRESENT", len(recalibration_rows) >= int(params["minimum_recalibration_cell_count"])),
        ("SOURCE_RUNTIME_REMAINS_LOCKED", source_runtime_locked if params["require_no_runtime_unlock"] else True),
        ("READER_RUNTIME_REMAINS_LOCKED", not config["governance"]["strategy_runtime_enabled"] and not config["governance"]["paper_trading_enabled"] and not config["governance"]["live_trading_enabled"]),
    ]
    return [{"check_name": name, "status": "PASS" if passed else "FAIL"} for name, passed in checks]


def run_default_adaptive_market_intelligence_report_reader(overwrite: bool = False, progress: bool = False, smoke: bool = False) -> dict[str, Any]:
    config = _load_config()
    out = _ensure_output(overwrite)
    source_dir = Path(config["source_adaptive_market_intelligence_directory"])
    required = list(config["required_source_files"])
    source_valid, source_blockers, paths = _validate_source(source_dir, required)
    source_report = _load_source_report(paths["adaptive_market_intelligence_report.json"])

    manifest_rows = _read_csv(paths.get("canonical_dataset_manifest.csv", source_dir / "missing_canonical_dataset_manifest.csv"))
    market_states = _read_csv(paths.get("market_state_timeseries.csv", source_dir / "missing_market_state_timeseries.csv"))
    library_rows = _read_csv(paths.get("strategy_family_library.csv", source_dir / "missing_strategy_family_library.csv"))
    event_rows = _read_csv(paths.get("adaptive_strategy_candidate_events.csv", source_dir / "missing_adaptive_strategy_candidate_events.csv"))
    performance_rows = _read_csv(paths.get("strategy_regime_performance_matrix.csv", source_dir / "missing_strategy_regime_performance_matrix.csv"))
    selector_rows = _read_csv(paths.get("adaptive_selector_decisions.csv", source_dir / "missing_adaptive_selector_decisions.csv"))
    health_rows = _read_csv(paths.get("online_strategy_health_monitor.csv", source_dir / "missing_online_strategy_health_monitor.csv"))
    risk_rows = _read_csv(paths.get("risk_leverage_governor_review.csv", source_dir / "missing_risk_leverage_governor_review.csv"))
    recalibration_rows = _read_csv(paths.get("recalibration_loop_plan.csv", source_dir / "missing_recalibration_loop_plan.csv"))

    market_state_rows = _market_state_summary(source_report, market_states)
    explanation_rows = _decision_explanations(selector_rows, performance_rows, health_rows, risk_rows, recalibration_rows)
    allowed = _allowed_cells(explanation_rows)
    disabled = _disabled_cells(explanation_rows)
    reason_rows = _reason_summary(explanation_rows)
    recalibration_summary_rows = _recalibration_summary(recalibration_rows)
    check_rows = _review_checks(config, source_report, source_valid, explanation_rows, market_state_rows, health_rows, risk_rows, recalibration_rows)

    _write_csv(out / "explainability_allowed_cells.csv", allowed)
    _write_csv(out / "explainability_disabled_cells.csv", disabled)
    _write_csv(out / "explainability_decision_matrix.csv", explanation_rows)
    _write_csv(out / "explainability_disabled_reason_summary.csv", reason_rows)
    _write_csv(out / "explainability_market_state_summary.csv", market_state_rows)
    _write_csv(out / "explainability_recalibration_summary.csv", recalibration_summary_rows)
    _write_csv(out / "explainability_integrity_checks.csv", check_rows)

    integrity_pass_count = sum(1 for row in check_rows if row["status"] == "PASS")
    integrity_failure_count = sum(1 for row in check_rows if row["status"] == "FAIL")
    healthy_allowed_count = sum(1 for row in allowed if "HEALTHY" in str(row.get("health_statuses", "")))
    max_risk_multiplier = max([_safe_float(row.get("risk_multiplier_review")) for row in allowed], default=0.0)
    max_leverage_review = max([_safe_float(row.get("max_leverage_review_only")) for row in allowed], default=0.0)
    allowed_share = len(allowed) / len(explanation_rows) * 100.0 if explanation_rows else 0.0
    top_allowed = allowed[0] if allowed else {}
    dominant_disable_reason = reason_rows[0]["selector_reason"] if reason_rows else "NONE"
    if reason_rows:
        dominant = max(reason_rows, key=lambda row: int(row["disabled_cell_count"]))
        dominant_disable_reason = str(dominant["selector_reason"])

    review_passed = integrity_failure_count == 0 and source_valid and bool(allowed) and bool(disabled)
    report = {
        "report_reader_status": "ADAPTIVE_MARKET_INTELLIGENCE_REPORT_READER_COMPLETED" if review_passed else "ADAPTIVE_MARKET_INTELLIGENCE_REPORT_READER_HELD",
        "report_reader_decision": "ADAPTIVE_MARKET_INTELLIGENCE_EXPLAINABILITY_READY_FOR_MARKET_STATE_LABELER_REVIEW" if review_passed else "ADAPTIVE_MARKET_INTELLIGENCE_EXPLAINABILITY_HELD_FOR_SOURCE_REVIEW",
        "smoke_mode": bool(smoke),
        "source_adaptive_market_intelligence_status": source_report.get("adaptive_market_intelligence_status", "MISSING"),
        "source_adaptive_market_intelligence_decision": source_report.get("adaptive_market_intelligence_decision", "MISSING"),
        "source_canonical_dataset_passed": bool(source_report.get("canonical_dataset_passed", False)),
        "source_dataset_file_count": _safe_int(source_report.get("dataset_file_count", 0)),
        "source_strategy_candidate_event_count": _safe_int(source_report.get("strategy_candidate_event_count", len(event_rows))),
        "source_strategy_regime_cell_count": _safe_int(source_report.get("strategy_regime_cell_count", len(performance_rows))),
        "source_adaptive_selector_allow_count": _safe_int(source_report.get("adaptive_selector_allow_count", len(allowed))),
        "source_adaptive_selector_disable_count": _safe_int(source_report.get("adaptive_selector_disable_count", len(disabled))),
        "source_recalibration_required_cell_count": _safe_int(source_report.get("recalibration_required_cell_count", 0)),
        "source_files_present": source_valid,
        "source_blocker_summary": source_blockers,
        "canonical_manifest_row_count": len(manifest_rows),
        "market_state_summary_count": len(market_state_rows),
        "strategy_family_count": len(library_rows),
        "strategy_regime_cell_count": len(explanation_rows),
        "allowed_cell_count": len(allowed),
        "disabled_cell_count": len(disabled),
        "allowed_cell_share_percent": round(allowed_share, 6),
        "healthy_allowed_cell_count": healthy_allowed_count,
        "disabled_reason_count": len(reason_rows),
        "dominant_disable_reason": dominant_disable_reason,
        "recalibration_action_count": len(recalibration_summary_rows),
        "max_risk_multiplier_review": round(max_risk_multiplier, 6),
        "max_leverage_review_only": round(max_leverage_review, 6),
        "top_allowed_strategy_family": top_allowed.get("strategy_family", "NONE"),
        "top_allowed_market_state": top_allowed.get("market_state", "NONE"),
        "top_allowed_expectancy_bps": top_allowed.get("expectancy_bps", 0.0),
        "top_allowed_profit_factor": top_allowed.get("profit_factor", 0.0),
        "integrity_check_count": len(check_rows),
        "integrity_pass_count": integrity_pass_count,
        "integrity_failure_count": integrity_failure_count,
        "explainability_review_passed": review_passed,
        "strategy_runtime_enabled": False,
        "paper_trading_enabled": False,
        "real_order_request_created": False,
        "live_trading_enabled": False,
        "network_used": False,
        "next_market_state_labeler_allowed_for_review": review_passed,
        "next_strategy_runtime_allowed": False,
        "next_paper_trading_allowed": False,
        "blocker_summary": [] if review_passed else source_blockers + [row["check_name"] for row in check_rows if row["status"] == "FAIL"],
        "report_path": str(out / "adaptive_market_intelligence_explainability_report.json"),
        "allowed_cells_path": str(out / "explainability_allowed_cells.csv"),
        "disabled_cells_path": str(out / "explainability_disabled_cells.csv"),
        "decision_matrix_path": str(out / "explainability_decision_matrix.csv"),
        "disabled_reason_summary_path": str(out / "explainability_disabled_reason_summary.csv"),
        "market_state_summary_path": str(out / "explainability_market_state_summary.csv"),
        "recalibration_summary_path": str(out / "explainability_recalibration_summary.csv"),
        "integrity_checks_path": str(out / "explainability_integrity_checks.csv"),
        "governance": config["governance"],
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
    }
    (out / "adaptive_market_intelligence_explainability_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    if progress:
        print(f"[CleanFull 45.4.1] allowed={len(allowed)} disabled={len(disabled)} dominant_disable={dominant_disable_reason}")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Run CleanFull 45.4.1 adaptive intelligence report reader")
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    parser.add_argument("--smoke", action="store_true")
    args = parser.parse_args()
    report = run_default_adaptive_market_intelligence_report_reader(overwrite=args.overwrite, progress=args.progress, smoke=args.smoke)
    print("CLEANFULL_4541_ADAPTIVE_MARKET_INTELLIGENCE_REPORT_READER")
    keys = [
        "report_reader_status",
        "report_reader_decision",
        "smoke_mode",
        "source_adaptive_market_intelligence_decision",
        "source_canonical_dataset_passed",
        "source_dataset_file_count",
        "source_strategy_candidate_event_count",
        "source_strategy_regime_cell_count",
        "source_adaptive_selector_allow_count",
        "source_adaptive_selector_disable_count",
        "source_recalibration_required_cell_count",
        "source_files_present",
        "strategy_regime_cell_count",
        "allowed_cell_count",
        "disabled_cell_count",
        "allowed_cell_share_percent",
        "healthy_allowed_cell_count",
        "dominant_disable_reason",
        "recalibration_action_count",
        "max_risk_multiplier_review",
        "max_leverage_review_only",
        "top_allowed_strategy_family",
        "top_allowed_market_state",
        "top_allowed_expectancy_bps",
        "top_allowed_profit_factor",
        "integrity_check_count",
        "integrity_pass_count",
        "integrity_failure_count",
        "explainability_review_passed",
        "strategy_runtime_enabled",
        "paper_trading_enabled",
        "real_order_request_created",
        "live_trading_enabled",
        "network_used",
        "next_market_state_labeler_allowed_for_review",
        "next_strategy_runtime_allowed",
        "next_paper_trading_allowed",
        "blocker_summary",
        "report_path",
    ]
    for key in keys:
        print(f"{key}={report.get(key)}")


if __name__ == "__main__":
    main()
