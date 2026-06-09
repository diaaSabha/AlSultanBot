from __future__ import annotations

import argparse
import json
import re
import shutil
from pathlib import Path
from typing import Dict, Iterable, List, Tuple

import pandas as pd

from research.expanded_replay_coverage_validation_constants import (
    DECISION_HELD_FOR_COVERAGE_EXPANSION,
    DECISION_HELD_FOR_PIPELINE_RECALIBRATION,
    DECISION_READY_FOR_DYNAMIC_THRESHOLD_REVALIDATION,
    DECISION_READY_FOR_EXIT_RR_OPTIMIZATION,
    DECISION_READY_FOR_STRATEGY_HYPOTHESIS_REDESIGN,
    DEFAULT_MAX_FILES,
    DEFAULT_MAX_ROWS_PER_FILE,
    DEFAULT_MAX_SYMBOLS,
    DEFAULT_TIMEFRAMES,
    IMPLEMENTATION_SCOPE,
    MIN_ENABLED_CELL_COUNT_FOR_READY,
    MIN_EXPANDED_CELL_COUNT,
    MIN_EXPANDED_FILE_COUNT,
    MIN_EXPANDED_RECORD_COUNT,
    NEAR_EDGE_PROFIT_FACTOR,
    OUTPUT_FILENAMES,
    STATUS_COMPLETED,
    VERSION,
)
from research.market_state_feature_engineering import discover_candle_csvs
from research.market_state_engine_core import run_professional_market_state_engine
from research.adaptive_strategy_selector_engine import run_adaptive_strategy_selector
from research.intraday_opportunity_scoring_engine import run_intraday_opportunity_scoring
from research.strategy_state_edge_attribution_engine import run_strategy_state_edge_attribution

KNOWN_TIMEFRAMES = {"1m", "3m", "5m", "15m", "30m", "1h", "2h", "4h", "6h", "8h", "12h", "1d"}


def _parse_symbol_timeframe(path: Path) -> Tuple[str, str]:
    stem = path.stem.replace("-", "_")
    parts = stem.split("_")
    timeframe = next((p for p in parts if p in KNOWN_TIMEFRAMES), "UNKNOWN")
    symbol = next((p for p in parts if p.upper().endswith("USDT") or p.upper().endswith("USD")), "UNKNOWN").upper()
    if symbol == "UNKNOWN":
        m = re.search(r"([A-Z0-9]{3,12}USDT)", stem.upper())
        symbol = m.group(1) if m else parts[0].upper()
    return symbol, timeframe


def _safe_read_candle_tail(path: Path, max_rows: int) -> pd.DataFrame:
    df = pd.read_csv(path)
    lower = {c.lower(): c for c in df.columns}
    required = {"open", "high", "low", "close"}
    if not required.issubset(set(lower)):
        raise ValueError(f"Not an OHLC candle file: {path}")
    if max_rows and max_rows > 0 and len(df) > max_rows:
        df = df.tail(max_rows).reset_index(drop=True)
    return df


def _select_diverse_source_files(input_dir: Path, timeframes: List[str], max_symbols: int, max_files: int) -> List[Tuple[Path, str, str]]:
    files = discover_candle_csvs(input_dir)
    by_key: Dict[Tuple[str, str], Path] = {}
    for path in files:
        symbol, timeframe = _parse_symbol_timeframe(path)
        if timeframe not in timeframes:
            continue
        if symbol == "UNKNOWN":
            continue
        key = (symbol, timeframe)
        if key not in by_key:
            by_key[key] = path

    symbols = sorted({symbol for symbol, _ in by_key.keys()})[:max_symbols]
    selected: List[Tuple[Path, str, str]] = []
    for symbol in symbols:
        for timeframe in timeframes:
            path = by_key.get((symbol, timeframe))
            if path is not None:
                selected.append((path, symbol, timeframe))
                if len(selected) >= max_files:
                    return selected
    return selected


def _prepare_coverage_input(
    input_dir: Path,
    output_dir: Path,
    timeframes: List[str],
    max_symbols: int,
    max_files: int,
    max_rows_per_file: int,
    overwrite: bool,
) -> pd.DataFrame:
    source_files = _select_diverse_source_files(input_dir, timeframes, max_symbols, max_files)
    if not source_files:
        raise FileNotFoundError("No real candle CSV files found for expanded replay coverage validation.")

    prepared_dir = output_dir / "prepared_real_data_sample"
    if overwrite and prepared_dir.exists():
        shutil.rmtree(prepared_dir)
    prepared_dir.mkdir(parents=True, exist_ok=True)

    rows = []
    for source_path, symbol, timeframe in source_files:
        df = _safe_read_candle_tail(source_path, max_rows_per_file)
        safe_name = f"expanded_real_binance_public_klines_{symbol}_{timeframe}.csv"
        target_path = prepared_dir / safe_name
        if target_path.exists() and not overwrite:
            raise FileExistsError(f"Refusing to overwrite existing prepared sample file: {target_path}")
        df.to_csv(target_path, index=False)
        rows.append({
            "symbol": symbol,
            "timeframe": timeframe,
            "source_file": str(source_path),
            "prepared_file": str(target_path),
            "prepared_row_count": int(len(df)),
            "real_data_only": True,
            "synthetic_data_created": False,
        })
    return pd.DataFrame(rows)


def _load_json(path: Path) -> Dict[str, object]:
    return json.loads(path.read_text(encoding="utf-8"))


def _read_optional_csv(path: Path) -> pd.DataFrame:
    return pd.read_csv(path) if path.exists() else pd.DataFrame()


def _build_coverage_summary(
    manifest: pd.DataFrame,
    mse_report: Dict[str, object],
    selector_report: Dict[str, object],
    opportunity_report: Dict[str, object],
    edge_report: Dict[str, object],
) -> pd.DataFrame:
    return pd.DataFrame([
        {
            "stage": "SOURCE_SAMPLE",
            "record_count": int(manifest["prepared_row_count"].sum()) if not manifest.empty else 0,
            "file_count": int(len(manifest)),
            "symbol_count": int(manifest["symbol"].nunique()) if not manifest.empty else 0,
            "timeframe_count": int(manifest["timeframe"].nunique()) if not manifest.empty else 0,
            "decision": "SOURCE_SAMPLE_PREPARED",
            "net_pnl_points": 0.0,
        },
        {
            "stage": "MSE",
            "record_count": int(mse_report.get("feature_record_count", 0)),
            "file_count": int(mse_report.get("processed_real_data_file_count", 0)),
            "symbol_count": int(manifest["symbol"].nunique()) if not manifest.empty else 0,
            "timeframe_count": int(manifest["timeframe"].nunique()) if not manifest.empty else 0,
            "decision": str(mse_report.get("mse_decision", "")),
            "net_pnl_points": 0.0,
        },
        {
            "stage": "SELECTOR",
            "record_count": int(selector_report.get("selector_record_count", 0)),
            "file_count": int(mse_report.get("processed_real_data_file_count", 0)),
            "symbol_count": int(manifest["symbol"].nunique()) if not manifest.empty else 0,
            "timeframe_count": int(manifest["timeframe"].nunique()) if not manifest.empty else 0,
            "decision": str(selector_report.get("selector_decision", "")),
            "net_pnl_points": float(selector_report.get("virtual_net_pnl_points", 0.0)),
        },
        {
            "stage": "OPPORTUNITY",
            "record_count": int(opportunity_report.get("opportunity_record_count", 0)),
            "file_count": int(mse_report.get("processed_real_data_file_count", 0)),
            "symbol_count": int(manifest["symbol"].nunique()) if not manifest.empty else 0,
            "timeframe_count": int(manifest["timeframe"].nunique()) if not manifest.empty else 0,
            "decision": str(opportunity_report.get("opportunity_decision", "")),
            "net_pnl_points": float(opportunity_report.get("virtual_net_pnl_points", 0.0)),
        },
        {
            "stage": "EDGE_ATTRIBUTION",
            "record_count": int(edge_report.get("strategy_state_record_count", 0)),
            "file_count": int(mse_report.get("processed_real_data_file_count", 0)),
            "symbol_count": int(manifest["symbol"].nunique()) if not manifest.empty else 0,
            "timeframe_count": int(manifest["timeframe"].nunique()) if not manifest.empty else 0,
            "decision": str(edge_report.get("strategy_state_edge_decision", "")),
            "net_pnl_points": float(edge_report.get("virtual_net_pnl_points", 0.0)),
        },
    ])


def _state_distribution(mse_dir: Path) -> pd.DataFrame:
    timeline = _read_optional_csv(mse_dir / "market_state_timeline.csv")
    if timeline.empty or "engine_market_state" not in timeline.columns:
        return pd.DataFrame()
    group_cols = [c for c in ["symbol", "timeframe", "engine_market_state"] if c in timeline.columns]
    return timeline.groupby(group_cols, dropna=False).size().reset_index(name="record_count")


def _extract_near_edge_cells(edge_df: pd.DataFrame) -> int:
    if edge_df.empty or "profit_factor_points" not in edge_df.columns:
        return 0
    pf = pd.to_numeric(edge_df["profit_factor_points"], errors="coerce").fillna(0.0)
    net = pd.to_numeric(edge_df.get("net_pnl_points", 0.0), errors="coerce").fillna(0.0)
    return int(((pf >= NEAR_EDGE_PROFIT_FACTOR) & (net <= 0.0)).sum())


def _decide(report_base: Dict[str, object]) -> Tuple[str, List[str]]:
    blockers: List[str] = []
    if int(report_base["expanded_processed_file_count"]) < MIN_EXPANDED_FILE_COUNT:
        blockers.append("EXPANDED_FILE_COVERAGE_TOO_LOW")
    if int(report_base["expanded_feature_record_count"]) < MIN_EXPANDED_RECORD_COUNT:
        blockers.append("EXPANDED_RECORD_COVERAGE_TOO_LOW")
    if int(report_base["strategy_state_cell_count"]) < MIN_EXPANDED_CELL_COUNT:
        blockers.append("EXPANDED_STRATEGY_STATE_CELL_COVERAGE_TOO_LOW")
    if str(report_base["mse_decision"]) != "MARKET_STATE_ENGINE_READY_FOR_STRATEGY_SELECTOR_REVIEW":
        blockers.append("EXPANDED_MSE_NOT_READY")
    if str(report_base["selector_decision"]) != "ADAPTIVE_STRATEGY_SELECTOR_READY_FOR_OPPORTUNITY_SCORING_REVIEW":
        blockers.append("EXPANDED_SELECTOR_NOT_READY")
    if str(report_base["opportunity_decision"]) != "INTRADAY_OPPORTUNITY_SCORING_READY_FOR_FILTER_VALIDATION_REVIEW":
        blockers.append("EXPANDED_OPPORTUNITY_NOT_READY")

    if any(b.endswith("TOO_LOW") for b in blockers):
        return DECISION_HELD_FOR_COVERAGE_EXPANSION, blockers
    if any(b.endswith("NOT_READY") for b in blockers):
        return DECISION_HELD_FOR_PIPELINE_RECALIBRATION, blockers
    if int(report_base["enabled_cell_count"]) >= MIN_ENABLED_CELL_COUNT_FOR_READY:
        return DECISION_READY_FOR_DYNAMIC_THRESHOLD_REVALIDATION, blockers
    if int(report_base["near_edge_negative_cell_count"]) > 0:
        return DECISION_READY_FOR_EXIT_RR_OPTIMIZATION, blockers
    return DECISION_READY_FOR_STRATEGY_HYPOTHESIS_REDESIGN, blockers


def run_expanded_replay_coverage_validation(
    input_dir: Path,
    output_dir: Path,
    overwrite: bool,
    progress: bool,
    timeframes: Iterable[str],
    max_symbols: int,
    max_files: int,
    max_rows_per_file: int,
    feature_window: int,
    garch_refit_every: int,
    min_run_length: int,
    confidence_threshold: float,
    selector_min_strategy_score: float,
    selector_min_prediction_confidence: float,
    selector_max_holding_bars: int,
    opportunity_max_holding_bars: int,
) -> Dict[str, object]:
    output_dir.mkdir(parents=True, exist_ok=True)
    if overwrite:
        for name in OUTPUT_FILENAMES.values():
            path = output_dir / name
            if path.exists():
                path.unlink()

    selected_timeframes = [tf.strip() for tf in timeframes if tf.strip()]
    manifest = _prepare_coverage_input(input_dir, output_dir, selected_timeframes, max_symbols, max_files, max_rows_per_file, overwrite)
    manifest_path = output_dir / OUTPUT_FILENAMES["source_manifest"]
    manifest.to_csv(manifest_path, index=False)
    prepared_input_dir = output_dir / "prepared_real_data_sample"

    mse_dir = output_dir / "mse"
    selector_dir = output_dir / "adaptive_strategy_selector"
    opportunity_dir = output_dir / "intraday_opportunity_scoring"
    edge_dir = output_dir / "strategy_state_edge_attribution"

    if progress:
        print(f"expanded_source_file_count={len(manifest)}", flush=True)
        print(f"expanded_symbol_count={manifest['symbol'].nunique() if not manifest.empty else 0}", flush=True)
        print(f"expanded_timeframe_count={manifest['timeframe'].nunique() if not manifest.empty else 0}", flush=True)

    mse_report = run_professional_market_state_engine(
        input_dir=prepared_input_dir,
        output_dir=mse_dir,
        overwrite=overwrite,
        progress=progress,
        smoke=False,
        max_files=max_files,
        max_rows_per_file=max_rows_per_file,
        feature_window=feature_window,
        garch_refit_every=garch_refit_every,
        min_run_length=min_run_length,
        confidence_threshold=confidence_threshold,
    )
    selector_report = run_adaptive_strategy_selector(
        mse_input_dir=mse_dir,
        output_dir=selector_dir,
        overwrite=overwrite,
        progress=progress,
        min_strategy_score=selector_min_strategy_score,
        min_prediction_confidence=selector_min_prediction_confidence,
        max_holding_bars=selector_max_holding_bars,
    )
    opportunity_report = run_intraday_opportunity_scoring(
        selector_input_dir=selector_dir,
        mse_input_dir=mse_dir,
        output_dir=opportunity_dir,
        overwrite=overwrite,
        progress=progress,
        max_holding_bars=opportunity_max_holding_bars,
    )
    edge_report = run_strategy_state_edge_attribution(
        opportunity_input_dir=opportunity_dir,
        output_dir=edge_dir,
        overwrite=overwrite,
        progress=progress,
    )

    edge_attribution = _read_optional_csv(edge_dir / "strategy_state_edge_attribution.csv")
    disable_matrix = _read_optional_csv(edge_dir / "strategy_state_disable_matrix.csv")
    state_dist = _state_distribution(mse_dir)
    coverage_summary = _build_coverage_summary(manifest, mse_report, selector_report, opportunity_report, edge_report)

    edge_out = output_dir / OUTPUT_FILENAMES["strategy_state_edge"]
    disable_out = output_dir / OUTPUT_FILENAMES["disable_matrix"]
    summary_out = output_dir / OUTPUT_FILENAMES["coverage_summary"]
    state_out = output_dir / OUTPUT_FILENAMES["state_distribution"]
    report_out = output_dir / OUTPUT_FILENAMES["report"]

    edge_attribution.to_csv(edge_out, index=False)
    disable_matrix.to_csv(disable_out, index=False)
    coverage_summary.to_csv(summary_out, index=False)
    state_dist.to_csv(state_out, index=False)

    base = {
        "expanded_replay_coverage_status": STATUS_COMPLETED,
        "expanded_replay_coverage_decision": "PENDING",
        "version": VERSION,
        "implementation_scope": IMPLEMENTATION_SCOPE,
        "real_data_only": True,
        "virtual_trader_enabled": True,
        "real_money_execution_enabled": False,
        "real_order_request_created": False,
        "live_trading_enabled": False,
        "coverage_validation_enabled": True,
        "synthetic_data_created": False,
        "prepared_real_data_sample_created": True,
        "expanded_processed_file_count": int(len(manifest)),
        "expanded_symbol_count": int(manifest["symbol"].nunique()) if not manifest.empty else 0,
        "expanded_timeframe_count": int(manifest["timeframe"].nunique()) if not manifest.empty else 0,
        "expanded_prepared_row_count": int(manifest["prepared_row_count"].sum()) if not manifest.empty else 0,
        "expanded_feature_record_count": int(mse_report.get("feature_record_count", 0)),
        "mse_decision": mse_report.get("mse_decision"),
        "selector_decision": selector_report.get("selector_decision"),
        "opportunity_decision": opportunity_report.get("opportunity_decision"),
        "strategy_state_edge_decision": edge_report.get("strategy_state_edge_decision"),
        "target_state_distribution": mse_report.get("target_state_distribution", {}),
        "engine_state_distribution": mse_report.get("engine_state_distribution", {}),
        "selector_virtual_net_pnl_points": selector_report.get("virtual_net_pnl_points", 0.0),
        "opportunity_virtual_net_pnl_points": opportunity_report.get("virtual_net_pnl_points", 0.0),
        "edge_disable_virtual_net_pnl_points": edge_report.get("virtual_net_pnl_points", 0.0),
        "strategy_state_cell_count": int(edge_report.get("strategy_state_cell_count", 0)),
        "enabled_cell_count": int(edge_report.get("enabled_cell_count", 0)),
        "disabled_cell_count": int(edge_report.get("disabled_cell_count", 0)),
        "negative_edge_cell_count": int(edge_report.get("negative_edge_cell_count", 0)),
        "insufficient_data_cell_count": int(edge_report.get("insufficient_data_cell_count", 0)),
        "near_edge_negative_cell_count": _extract_near_edge_cells(edge_attribution),
        "selector_virtual_enter_count": int(selector_report.get("virtual_enter_count", 0)),
        "opportunity_virtual_enter_count": int(opportunity_report.get("virtual_enter_count", 0)),
        "edge_virtual_enter_count": int(edge_report.get("virtual_enter_count", 0)),
        "output_files": {
            "source_manifest": str(manifest_path),
            "coverage_summary": str(summary_out),
            "state_distribution": str(state_out),
            "strategy_state_edge": str(edge_out),
            "disable_matrix": str(disable_out),
            "mse_report": str(mse_dir / "market_state_engine_report.json"),
            "selector_report": str(selector_dir / "adaptive_strategy_selector_report.json"),
            "opportunity_report": str(opportunity_dir / "intraday_opportunity_scoring_report.json"),
            "edge_report": str(edge_dir / "strategy_state_edge_validation_report.json"),
            "report": str(report_out),
        },
    }
    decision, blockers = _decide(base)
    base["expanded_replay_coverage_decision"] = decision
    base["blocker_summary"] = blockers
    report_out.write_text(json.dumps(base, indent=2, ensure_ascii=False), encoding="utf-8")

    if progress:
        for key in [
            "expanded_replay_coverage_status",
            "expanded_replay_coverage_decision",
            "expanded_processed_file_count",
            "expanded_symbol_count",
            "expanded_timeframe_count",
            "expanded_feature_record_count",
            "strategy_state_cell_count",
            "enabled_cell_count",
            "disabled_cell_count",
            "negative_edge_cell_count",
            "near_edge_negative_cell_count",
            "selector_virtual_net_pnl_points",
            "opportunity_virtual_net_pnl_points",
            "edge_disable_virtual_net_pnl_points",
            "blocker_summary",
        ]:
            print(f"{key}={base[key]}", flush=True)
    return base


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input-dir", default=".")
    parser.add_argument("--output-dir", default="memory/expanded_replay_coverage_validation")
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    parser.add_argument("--timeframes", default=",".join(DEFAULT_TIMEFRAMES))
    parser.add_argument("--max-symbols", type=int, default=DEFAULT_MAX_SYMBOLS)
    parser.add_argument("--max-files", type=int, default=DEFAULT_MAX_FILES)
    parser.add_argument("--max-rows-per-file", type=int, default=DEFAULT_MAX_ROWS_PER_FILE)
    parser.add_argument("--feature-window", type=int, default=96)
    parser.add_argument("--garch-refit-every", type=int, default=100)
    parser.add_argument("--min-run-length", type=int, default=3)
    parser.add_argument("--confidence-threshold", type=float, default=0.50)
    parser.add_argument("--selector-min-strategy-score", type=float, default=55.0)
    parser.add_argument("--selector-min-prediction-confidence", type=float, default=0.50)
    parser.add_argument("--selector-max-holding-bars", type=int, default=8)
    parser.add_argument("--opportunity-max-holding-bars", type=int, default=8)
    args = parser.parse_args()
    run_expanded_replay_coverage_validation(
        input_dir=Path(args.input_dir),
        output_dir=Path(args.output_dir),
        overwrite=args.overwrite,
        progress=args.progress,
        timeframes=args.timeframes.split(","),
        max_symbols=args.max_symbols,
        max_files=args.max_files,
        max_rows_per_file=args.max_rows_per_file,
        feature_window=args.feature_window,
        garch_refit_every=args.garch_refit_every,
        min_run_length=args.min_run_length,
        confidence_threshold=args.confidence_threshold,
        selector_min_strategy_score=args.selector_min_strategy_score,
        selector_min_prediction_confidence=args.selector_min_prediction_confidence,
        selector_max_holding_bars=args.selector_max_holding_bars,
        opportunity_max_holding_bars=args.opportunity_max_holding_bars,
    )


if __name__ == "__main__":
    main()
