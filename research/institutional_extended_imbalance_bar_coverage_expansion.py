"""
AlSultanBot r48.9-r8-r3 — Extended Imbalance Bar Coverage Expansion
Version: 0.45.7.48-r48.9-r8-r3

Purpose:
- Expand the public trade-level event tape beyond r8-r2 when imbalance bars do not meet coverage.
- Preserve the exact r8-r1/r8-r2 information-bar logic and imbalance thresholds.
- Produce a clean readiness contract before r9-r1 ATR geometry on information bars is allowed.

Hard exclusions:
- No replay validation.
- No runtime parameter publishing.
- No paper start.
- No paper or real orders.
- No entry, exit, XGB, sizing, symbol-filter, imbalance-threshold, or cost_r tuning.
- No klines/timeframe sources inside the engine.
"""
from __future__ import annotations

from dataclasses import asdict
from pathlib import Path
from typing import Dict, List, Optional, Sequence
import csv
import json

from research.institutional_event_time_bars import Trade
from research.institutional_extended_event_tape_builder import (
    BINANCE_PUBLIC_AGG_TRADES_PATH,
    DEFAULT_SYMBOLS,
    ExtendedTapeConfig,
    PaginationResult,
    run_extended_event_tape_builder,
)

VERSION = "0.45.7.48-r48.9-r8-r3"
STEP_NAME = "Extended Imbalance Bar Coverage Expansion"
DEFAULT_OUTPUT_DIR = Path("memory/institutional_event_tape_extended_imbalance_public")
DEFAULT_SOURCE_TRADES_PATH = DEFAULT_OUTPUT_DIR / "r48_9_r8_r3_extended_public_agg_trades.csv"
PRIOR_R8_R2_REPORT_PATH = Path("memory/institutional_event_tape_extended_public/r48_9_r8_r2_extended_event_tape_report.json")

REQUIRED_IMBALANCE_BAR_TYPES = {"tick_imbalance", "volume_imbalance", "dollar_imbalance"}
REQUIRED_NON_IMBALANCE_BAR_TYPES = {"tick", "volume", "dollar"}


def _read_json(path: Path) -> Dict[str, object]:
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def _write_json(data: Dict[str, object], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, sort_keys=True)


def _copy_if_exists(src: Path, dst: Path) -> None:
    if src.exists():
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_text(src.read_text(encoding="utf-8"), encoding="utf-8")


def _read_csv_rows(path: Path) -> List[Dict[str, str]]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def _write_csv_rows(rows: Sequence[Dict[str, object]], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames: List[str] = []
    for row in rows:
        for key in row.keys():
            if key not in fieldnames:
                fieldnames.append(key)
    if not fieldnames:
        fieldnames = ["empty"]
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def build_r8_r3_config(
    target_agg_trades_per_symbol: int = 50_000,
    page_limit: int = 1_000,
    max_pages_per_symbol: int = 75,
    throttle_seconds: float = 0.05,
    min_trades_per_symbol: int = 40_000,
    min_information_bars_per_symbol_bar_type: int = 120,
    min_total_information_bars: int = 12_000,
    require_fractional_diff_warmup: bool = True,
) -> ExtendedTapeConfig:
    """Return the r8-r3 data-expansion config.

    This changes only dataset depth. It intentionally preserves the r8-r1/r8-r2
    information-bar parameters and imbalance thresholds. That makes this a
    coverage expansion, not parameter tuning.
    """
    return ExtendedTapeConfig(
        target_agg_trades_per_symbol=int(target_agg_trades_per_symbol),
        page_limit=int(page_limit),
        max_pages_per_symbol=int(max_pages_per_symbol),
        throttle_seconds=float(throttle_seconds),
        min_trades_per_symbol=int(min_trades_per_symbol),
        min_information_bars_per_symbol_bar_type=int(min_information_bars_per_symbol_bar_type),
        min_total_information_bars=int(min_total_information_bars),
        require_fractional_diff_warmup=bool(require_fractional_diff_warmup),
        # The following are deliberately copied from r8-r2 defaults. Do not tune here.
        target_tick_count=75,
        target_trade_count_for_calibration=75,
        adaptive_dollar_target_window=75,
        imbalance_initial_expected_ticks=75,
        imbalance_min_ticks=15,
        imbalance_max_ticks=500,
        fractional_diff_d=0.45,
        fractional_diff_threshold=1e-2,
    )


def analyze_coverage(coverage_rows: Sequence[Dict[str, str]]) -> Dict[str, object]:
    failed_rows = [r for r in coverage_rows if str(r.get("coverage_passed", "")).lower() != "true"]
    failed_imbalance = [r for r in failed_rows if r.get("bar_type") in REQUIRED_IMBALANCE_BAR_TYPES]
    failed_non_imbalance = [r for r in failed_rows if r.get("bar_type") in REQUIRED_NON_IMBALANCE_BAR_TYPES]

    imbalance_counts: List[int] = []
    non_imbalance_counts: List[int] = []
    for row in coverage_rows:
        try:
            count = int(float(row.get("information_bar_count", 0) or 0))
        except Exception:
            count = 0
        if row.get("bar_type") in REQUIRED_IMBALANCE_BAR_TYPES:
            imbalance_counts.append(count)
        elif row.get("bar_type") in REQUIRED_NON_IMBALANCE_BAR_TYPES:
            non_imbalance_counts.append(count)

    failed_by_type: Dict[str, int] = {}
    failed_by_symbol: Dict[str, int] = {}
    for row in failed_rows:
        failed_by_type[row.get("bar_type", "UNKNOWN")] = failed_by_type.get(row.get("bar_type", "UNKNOWN"), 0) + 1
        failed_by_symbol[row.get("symbol", "UNKNOWN")] = failed_by_symbol.get(row.get("symbol", "UNKNOWN"), 0) + 1

    return {
        "coverage_failure_count": len(failed_rows),
        "imbalance_coverage_failure_count": len(failed_imbalance),
        "non_imbalance_coverage_failure_count": len(failed_non_imbalance),
        "failed_coverage_by_bar_type": failed_by_type,
        "failed_coverage_by_symbol": failed_by_symbol,
        "min_imbalance_information_bar_count": min(imbalance_counts) if imbalance_counts else 0,
        "median_imbalance_information_bar_count_proxy": sorted(imbalance_counts)[len(imbalance_counts) // 2] if imbalance_counts else 0,
        "min_non_imbalance_information_bar_count": min(non_imbalance_counts) if non_imbalance_counts else 0,
        "all_failures_are_imbalance_bars": bool(failed_rows) and len(failed_rows) == len(failed_imbalance),
    }


def run_extended_imbalance_bar_coverage_expansion(
    trades: Sequence[Trade],
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    cfg: Optional[ExtendedTapeConfig] = None,
    overwrite_output: bool = False,
    network_used: bool = False,
    request_count: int = 0,
    successful_public_response_count: int = 0,
    fetch_failures: Optional[Sequence[str]] = None,
    pagination_rows: Optional[Sequence[PaginationResult]] = None,
    source_header: Optional[Sequence[str]] = None,
    source_trades_path: Path = DEFAULT_SOURCE_TRADES_PATH,
    prior_r8_r2_report_path: Path = PRIOR_R8_R2_REPORT_PATH,
) -> Dict[str, object]:
    cfg = cfg or build_r8_r3_config()
    output_dir = Path(output_dir)
    if output_dir == Path("memory/institutional_event_tape_extended_public"):
        raise ValueError("OUTPUT_DIR_REJECTED_TO_PREVENT_R8_R2_OVERWRITE")

    base_report = run_extended_event_tape_builder(
        trades,
        output_dir=output_dir,
        cfg=cfg,
        overwrite_output=overwrite_output,
        network_used=network_used,
        request_count=request_count,
        successful_public_response_count=successful_public_response_count,
        fetch_failures=fetch_failures,
        pagination_rows=pagination_rows,
        source_header=source_header,
        source_trades_path=source_trades_path,
    )

    # Alias r8-r2 internal output names into explicit r8-r3 names.
    alias_map = {
        "r48_9_r8_r2_extended_public_agg_trades.csv": "r48_9_r8_r3_extended_public_agg_trades.csv",
        "r48_9_r8_r2_extended_information_bars.csv": "r48_9_r8_r3_extended_information_bars.csv",
        "r48_9_r8_r2_extended_information_bar_summary.csv": "r48_9_r8_r3_extended_information_bar_summary.csv",
        "r48_9_r8_r2_extended_fractional_diff_features.csv": "r48_9_r8_r3_extended_fractional_diff_features.csv",
        "r48_9_r8_r2_extended_fractional_diff_diagnostics.csv": "r48_9_r8_r3_extended_fractional_diff_diagnostics.csv",
        "r48_9_r8_r2_extended_imbalance_bar_diagnostics.csv": "r48_9_r8_r3_extended_imbalance_bar_diagnostics.csv",
        "r48_9_r8_r2_pagination_manifest.csv": "r48_9_r8_r3_pagination_manifest.csv",
        "r48_9_r8_r2_information_bar_coverage.csv": "r48_9_r8_r3_information_bar_coverage.csv",
        "r48_9_r8_r2_r9_readiness_contract.csv": "r48_9_r8_r3_r9_readiness_contract.csv",
    }
    for src_name, dst_name in alias_map.items():
        _copy_if_exists(output_dir / src_name, output_dir / dst_name)

    coverage_path = output_dir / "r48_9_r8_r3_information_bar_coverage.csv"
    readiness_path = output_dir / "r48_9_r8_r3_r9_readiness_contract.csv"
    pagination_path = output_dir / "r48_9_r8_r3_pagination_manifest.csv"
    bars_path = output_dir / "r48_9_r8_r3_extended_information_bars.csv"
    summary_path = output_dir / "r48_9_r8_r3_extended_information_bar_summary.csv"
    fracdiff_path = output_dir / "r48_9_r8_r3_extended_fractional_diff_features.csv"
    fracdiff_diag_path = output_dir / "r48_9_r8_r3_extended_fractional_diff_diagnostics.csv"
    imbalance_diag_path = output_dir / "r48_9_r8_r3_extended_imbalance_bar_diagnostics.csv"
    report_path = output_dir / "r48_9_r8_r3_extended_imbalance_coverage_report.json"

    coverage_rows = _read_csv_rows(coverage_path)
    coverage_analysis = analyze_coverage(coverage_rows)
    prior = _read_json(Path(prior_r8_r2_report_path))
    readiness_rows = _read_csv_rows(readiness_path)
    readiness_failure_count = sum(1 for r in readiness_rows if str(r.get("passed", "")).lower() != "true")
    r9_ready = readiness_failure_count == 0

    blockers: List[str] = []
    if coverage_analysis["coverage_failure_count"]:
        blockers.append("IMBALANCE_BAR_COVERAGE_CONTRACT_FAILED" if coverage_analysis["all_failures_are_imbalance_bars"] else "INFORMATION_BAR_COVERAGE_CONTRACT_FAILED")
    if readiness_failure_count:
        blockers.append("R9_READINESS_CONTRACT_FAILED")
    if int(base_report.get("fetch_failure_count", 0) or 0):
        blockers.append("PUBLIC_AGGTRADES_FETCH_FAILURES")
    if not int(base_report.get("source_trade_count", 0) or 0):
        blockers.append("NO_EXTENDED_EVENT_TAPE_ROWS")

    report: Dict[str, object] = {
        **base_report,
        "step_name": STEP_NAME,
        "version": VERSION,
        "r48_9_r8_r3_status": "EXTENDED_IMBALANCE_BAR_COVERAGE_EXPANSION_COMPLETED",
        "r48_9_r8_r3_decision": "EXTENDED_IMBALANCE_BAR_COVERAGE_READY_FOR_R9_R1_ATR_GEOMETRY_NO_REPLAY" if r9_ready else "EXTENDED_IMBALANCE_BAR_COVERAGE_REMEDIATION_REQUIRED_NO_REPLAY",
        "r48_9_r8_r3_passed": r9_ready,
        "r9_r1_atr_geometry_allowed_for_review": r9_ready,
        "coverage_expansion_only": True,
        "imbalance_thresholds_changed": False,
        "information_bar_parameters_tuned": False,
        "target_agg_trades_per_symbol": cfg.target_agg_trades_per_symbol,
        "min_trades_per_symbol_required": cfg.min_trades_per_symbol,
        "min_information_bars_per_symbol_bar_type_required": cfg.min_information_bars_per_symbol_bar_type,
        "min_total_information_bars_required": cfg.min_total_information_bars,
        "prior_r48_9_r8_r2_report_loaded": bool(prior),
        "prior_r48_9_r8_r2_decision": prior.get("r48_9_r8_r2_decision"),
        "prior_r48_9_r8_r2_coverage_failure_count": prior.get("coverage_failure_count"),
        "prior_r48_9_r8_r2_source_trade_count": prior.get("source_trade_count"),
        "prior_r48_9_r8_r2_information_bar_count": prior.get("information_bar_count"),
        **coverage_analysis,
        "replay_allowed": False,
        "paper_start_allowed": False,
        "report_path": str(report_path),
        "pagination_manifest_path": str(pagination_path),
        "coverage_path": str(coverage_path),
        "readiness_contract_path": str(readiness_path),
        "bars_path": str(bars_path),
        "summary_path": str(summary_path),
        "fractional_diff_path": str(fracdiff_path),
        "fractional_diff_diagnostics_path": str(fracdiff_diag_path),
        "imbalance_bar_diagnostics_path": str(imbalance_diag_path),
        "output_dir": str(output_dir),
        "blocker_summary": blockers,
        # Explicitly carry hard safety flags in the final report.
        "replay_validation_executed": False,
        "runtime_parameters_published": False,
        "paper_order_created": False,
        "real_order_created": False,
        "hedge_order_created": False,
        "short_order_created": False,
        "paper_trading_started": False,
        "live_trading": False,
        "entry_logic_changed": False,
        "exit_logic_changed": False,
        "xgb_retrained": False,
        "sizing_modified": False,
        "symbol_filtering_changed": False,
        "no_parameter_tuning": True,
        "no_parameter_changes": True,
    }
    # Remove/override r8-r2 approval labels so humans do not confuse r8-r3 with r8-r2.
    report["r48_9_r8_r2_passed"] = base_report.get("r48_9_r8_r2_passed")
    report["r48_9_r8_r2_decision"] = base_report.get("r48_9_r8_r2_decision")
    _write_json(report, report_path)
    return report


def report_print_keys() -> List[str]:
    return [
        "r48_9_r8_r3_status",
        "r48_9_r8_r3_decision",
        "version",
        "prior_r48_9_r8_r2_report_loaded",
        "strict_kline_rejection_enforced",
        "fixed_timeframe_klines_used",
        "kline_timeframe_dependency_removed",
        "sample_overwrite_prevention_enforced",
        "network_used",
        "public_network_requests_executed",
        "request_count",
        "successful_public_response_count",
        "fetch_failure_count",
        "target_agg_trades_per_symbol",
        "source_trade_count",
        "duplicate_trades_removed",
        "symbol_count",
        "information_bar_count",
        "bar_type_count",
        "adaptive_dollar_target_per_symbol_created",
        "fractional_diff_warmup_ready_count",
        "coverage_failure_count",
        "imbalance_coverage_failure_count",
        "non_imbalance_coverage_failure_count",
        "min_imbalance_information_bar_count",
        "r9_readiness_failure_count",
        "r9_r1_atr_geometry_allowed_for_review",
        "imbalance_thresholds_changed",
        "information_bar_parameters_tuned",
        "replay_validation_executed",
        "runtime_parameters_published",
        "paper_order_created",
        "real_order_created",
        "hedge_order_created",
        "short_order_created",
        "paper_trading_started",
        "live_trading",
        "blocker_summary",
        "output_dir",
        "report_path",
        "pagination_manifest_path",
        "coverage_path",
        "readiness_contract_path",
    ]
