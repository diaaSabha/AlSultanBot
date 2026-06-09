from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Dict, List

import pandas as pd

from research.market_state_constants import MARKET_STATE_CLASSES
from research.market_state_dependencies import require_exact_dependencies
from research.market_state_feature_engineering import compute_market_state_features, discover_candle_csvs
from research.market_state_labeling import label_market_states
from research.market_state_hmm import fit_gaussian_hmm
from research.market_state_xgboost_classifier import train_xgboost_market_state_classifier
from research.market_state_permission_matrix import apply_permission_matrix
from research.market_state_exit_directives import build_exit_intelligence_directives
from research.market_state_position_sizing_directives import build_position_sizing_directives
from research.market_state_virtual_trader import run_market_state_virtual_trader


def _parse_symbol_timeframe(path: Path) -> tuple[str, str]:
    stem = path.stem.replace("-", "_")
    parts = stem.split("_")
    known_tf = {"1m", "3m", "5m", "15m", "30m", "1h", "2h", "4h", "6h", "8h", "12h", "1d"}
    timeframe = next((p for p in parts if p in known_tf), "UNKNOWN")
    symbol = next((p for p in parts if p.upper().endswith("USDT") or p.upper().endswith("USD")), parts[0]).upper()
    return symbol, timeframe


def build_state_timeline(predictions: pd.DataFrame, min_run_length: int, confidence_threshold: float) -> pd.DataFrame:
    raw_states = predictions["predicted_market_state"].tolist()
    confidences = predictions["prediction_confidence"].tolist()
    engine_states: List[str] = []
    current = raw_states[0]
    candidate = current
    candidate_count = 0
    for raw, conf in zip(raw_states, confidences):
        if conf < confidence_threshold and current != "CHOPPY_RANDOM_WALK":
            engine_states.append(current)
            candidate = current
            candidate_count = 0
            continue
        if raw == current:
            candidate = raw
            candidate_count = 0
            engine_states.append(current)
            continue
        if raw != candidate:
            candidate = raw
            candidate_count = 1
        else:
            candidate_count += 1
        if candidate_count >= min_run_length:
            current = candidate
            candidate_count = 0
        engine_states.append(current)
    timeline = predictions.copy()
    timeline["engine_market_state"] = engine_states
    timeline["engine_confidence_threshold"] = confidence_threshold
    timeline["engine_min_run_length"] = min_run_length
    return timeline


def _count_transitions(states: pd.Series) -> int:
    if states.empty:
        return 0
    return int((states != states.shift(1)).sum() - 1)


def run_professional_market_state_engine(
    input_dir: Path,
    output_dir: Path,
    overwrite: bool,
    progress: bool,
    smoke: bool,
    max_files: int,
    max_rows_per_file: int,
    feature_window: int,
    garch_refit_every: int,
    min_run_length: int,
    confidence_threshold: float,
) -> Dict[str, object]:
    require_exact_dependencies()
    output_dir.mkdir(parents=True, exist_ok=True)
    files = discover_candle_csvs(input_dir)
    if smoke:
        files = files[:max_files]
    if not files:
        raise FileNotFoundError("No real candle CSV files found. This engine does not create fake data.")

    feature_frames = []
    for path in files:
        symbol, timeframe = _parse_symbol_timeframe(path)
        if progress:
            print(f"loading_real_data_file={path} symbol={symbol} timeframe={timeframe}", flush=True)
        raw = pd.read_csv(path)
        if smoke and max_rows_per_file > 0:
            raw = raw.tail(max_rows_per_file).reset_index(drop=True)
        features = compute_market_state_features(
            raw,
            symbol=symbol,
            timeframe=timeframe,
            window=feature_window,
            garch_refit_every=garch_refit_every,
        )
        feature_frames.append(features)
    features_all = pd.concat(feature_frames, ignore_index=True)
    labeled = label_market_states(features_all)
    _, _, hmm_enriched, transition_matrix = fit_gaussian_hmm(labeled, n_components=4)
    hmm_enriched = label_market_states(hmm_enriched)
    _, _, predictions, xgb_report = train_xgboost_market_state_classifier(hmm_enriched)
    timeline = build_state_timeline(predictions, min_run_length=min_run_length, confidence_threshold=confidence_threshold)
    permissions = apply_permission_matrix(timeline)
    exits = build_exit_intelligence_directives(timeline)
    sizing = build_position_sizing_directives(timeline)
    virtual_trader = run_market_state_virtual_trader(timeline, permissions, exits, sizing)

    feature_path = output_dir / "market_state_features.csv"
    labels_path = output_dir / "market_state_labels.csv"
    transition_path = output_dir / "hmm_transition_matrix.csv"
    hmm_prob_path = output_dir / "hmm_state_probabilities.csv"
    xgb_pred_path = output_dir / "xgboost_market_state_predictions.csv"
    timeline_path = output_dir / "market_state_timeline.csv"
    permission_path = output_dir / "permission_matrix_decisions.csv"
    exit_path = output_dir / "exit_intelligence_directives.csv"
    sizing_path = output_dir / "position_sizing_directives.csv"
    virtual_path = output_dir / "virtual_trader_decisions.csv"
    report_path = output_dir / "market_state_engine_report.json"

    for path in [feature_path, labels_path, transition_path, hmm_prob_path, xgb_pred_path, timeline_path, permission_path, exit_path, sizing_path, virtual_path, report_path]:
        if path.exists() and not overwrite:
            raise FileExistsError(f"Refusing to overwrite existing file without --overwrite: {path}")

    features_all.to_csv(feature_path, index=False)
    labeled.to_csv(labels_path, index=False)
    transition_matrix.to_csv(transition_path)
    hmm_cols = [c for c in hmm_enriched.columns if c.startswith("hmm_prob_") or c in ["symbol", "timeframe", "timestamp", "hmm_hidden_state"]]
    hmm_enriched[hmm_cols].to_csv(hmm_prob_path, index=False)
    predictions.to_csv(xgb_pred_path, index=False)
    timeline.to_csv(timeline_path, index=False)
    permissions.to_csv(permission_path, index=False)
    exits.to_csv(exit_path, index=False)
    sizing.to_csv(sizing_path, index=False)
    virtual_trader.to_csv(virtual_path, index=False)

    raw_transition_count = _count_transitions(predictions["predicted_market_state"])
    engine_transition_count = _count_transitions(timeline["engine_market_state"])
    kill_switch_count = int(permissions["kill_switch"].sum())
    virtual_enter_count = int((virtual_trader["virtual_decision"] == "VIRTUAL_ENTER").sum())
    virtual_exit_count = int((virtual_trader["virtual_decision"] == "VIRTUAL_EXIT").sum())
    virtual_skip_count = int(virtual_trader["virtual_decision"].str.contains("SKIP", na=False).sum())
    target_distribution = labeled["target_market_state"].value_counts().to_dict()
    engine_distribution = timeline["engine_market_state"].value_counts().to_dict()
    blockers: List[str] = []
    if xgb_report["validation_accuracy_percent"] < 40.0:
        blockers.append("XGBOOST_VALIDATION_ACCURACY_BELOW_MINIMUM")
    if len(target_distribution) < 3:
        blockers.append("TARGET_STATE_DIVERSITY_TOO_LOW")
    if transition_matrix.shape != (4, 4):
        blockers.append("HMM_TRANSITION_MATRIX_INVALID")
    if engine_transition_count > raw_transition_count and raw_transition_count > 0:
        blockers.append("STATE_ENGINE_INCREASED_TRANSITIONS")
    decision = "MARKET_STATE_ENGINE_READY_FOR_STRATEGY_SELECTOR_REVIEW" if not blockers else "MARKET_STATE_ENGINE_HELD_FOR_MODEL_RECALIBRATION"
    report = {
        "mse_status": "MARKET_STATE_ENGINE_COMPLETED",
        "mse_decision": decision,
        "version": "CleanFull v0.45.4.3-r2",
        "implementation_scope": "PROFESSIONAL_MARKET_STATE_ENGINE_EXACT_IMPLEMENTATION_VIRTUAL_TRADER_ONLY",
        "real_data_only": True,
        "market_state_runtime_enabled": True,
        "virtual_trader_enabled": True,
        "real_money_execution_enabled": False,
        "real_order_request_created": False,
        "live_trading_enabled": False,
        "fallback_used": False,
        "proxy_models_used": False,
        "required_dependencies": {"xgboost": True, "hmmlearn": True, "arch": True},
        "target_classes": MARKET_STATE_CLASSES,
        "processed_real_data_file_count": len(files),
        "feature_record_count": int(len(features_all)),
        "target_state_distribution": target_distribution,
        "engine_state_distribution": engine_distribution,
        "hmm_backend": "hmmlearn.hmm.GaussianHMM",
        "hmm_transition_matrix_created": True,
        "hmm_state_probabilities_created": True,
        "classifier_backend": xgb_report["classifier_backend"],
        "xgboost_validation_accuracy_percent": xgb_report["validation_accuracy_percent"],
        "xgboost_training_record_count": xgb_report["training_record_count"],
        "xgboost_validation_record_count": xgb_report["validation_record_count"],
        "garch_backend": "arch.arch_model mean=Zero vol=GARCH p=1 q=1",
        "hurst_feature_created": True,
        "skewness_feature_created": True,
        "kurtosis_feature_created": True,
        "raw_transition_count": raw_transition_count,
        "engine_transition_count": engine_transition_count,
        "kill_switch_count": kill_switch_count,
        "permission_matrix_decision_count": int(len(permissions)),
        "exit_intelligence_directive_count": int(len(exits)),
        "position_sizing_directive_count": int(len(sizing)),
        "virtual_enter_count": virtual_enter_count,
        "virtual_exit_count": virtual_exit_count,
        "virtual_skip_count": virtual_skip_count,
        "output_files": {
            "features": str(feature_path),
            "labels": str(labels_path),
            "hmm_transition_matrix": str(transition_path),
            "hmm_state_probabilities": str(hmm_prob_path),
            "xgboost_predictions": str(xgb_pred_path),
            "timeline": str(timeline_path),
            "permissions": str(permission_path),
            "exit_directives": str(exit_path),
            "position_sizing": str(sizing_path),
            "virtual_trader": str(virtual_path),
            "report": str(report_path),
        },
        "blocker_summary": blockers,
    }
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    if progress:
        for key in ["mse_status", "mse_decision", "classifier_backend", "xgboost_validation_accuracy_percent", "raw_transition_count", "engine_transition_count", "kill_switch_count", "virtual_enter_count", "virtual_skip_count", "blocker_summary"]:
            print(f"{key}={report[key]}", flush=True)
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input-dir", default=".")
    parser.add_argument("--output-dir", default="memory/market_state_engine")
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    parser.add_argument("--smoke", action="store_true")
    parser.add_argument("--max-files", type=int, default=2)
    parser.add_argument("--max-rows-per-file", type=int, default=1200)
    parser.add_argument("--feature-window", type=int, default=96)
    parser.add_argument("--garch-refit-every", type=int, default=25)
    parser.add_argument("--min-run-length", type=int, default=3)
    parser.add_argument("--confidence-threshold", type=float, default=0.50)
    args = parser.parse_args()
    run_professional_market_state_engine(
        input_dir=Path(args.input_dir),
        output_dir=Path(args.output_dir),
        overwrite=args.overwrite,
        progress=args.progress,
        smoke=args.smoke,
        max_files=args.max_files,
        max_rows_per_file=args.max_rows_per_file,
        feature_window=args.feature_window,
        garch_refit_every=args.garch_refit_every,
        min_run_length=args.min_run_length,
        confidence_threshold=args.confidence_threshold,
    )


if __name__ == "__main__":
    main()
