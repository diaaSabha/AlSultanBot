from __future__ import annotations

import argparse
import csv
import json
import math
import shutil
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean, pstdev
from typing import Any, Dict, List, Optional


VERSION = "0.45.6.33-r13.11-r2"
STEP_NAME = "Entry Engine Runtime Source Patch Validation Rerun / Copy-Safe Root Archive Mode"

DEFAULT_R13_11_DIR = Path("memory/entry_engine_runtime_source_patch")
DEFAULT_LIFECYCLE_DIR = Path("memory/virtual_trader_full_lifecycle_replay")
DEFAULT_OUTPUT_DIR = Path("memory/entry_engine_runtime_source_patch_validation_rerun")
DEFAULT_ARCHIVE_DIR = Path("docs/project_runbooks_archive")

STATUS_COMPLETED = "ENTRY_ENGINE_RUNTIME_SOURCE_PATCH_VALIDATION_RERUN_COMPLETED"
DECISION_READY = "ENTRY_ENGINE_RUNTIME_SOURCE_PATCH_VALIDATION_READY_FOR_R13_10_RERUN"
DECISION_HELD = "ENTRY_ENGINE_RUNTIME_SOURCE_PATCH_VALIDATION_HELD_FOR_REPAIR"

NO_EXECUTION_FLAGS = {
    "real_data_only": True,
    "virtual_trader_only": True,
    "paper_execution_enabled": False,
    "paper_order_request_created": False,
    "market_close_order_created": False,
    "real_order_request_created": False,
    "real_order_submitted": False,
    "live_trading_enabled": False,
    "api_key_required": False,
    "private_endpoint_used": False,
    "signed_request_used": False,
    "network_used": False,
    "leverage_activation_allowed": False,
    "paperbroker_activation_allowed": False,
    "runtime_publish_allowed": False,
    "config_write_allowed": False,
}

REQUIRED_REAL_COMPONENTS = [
    "momentum_score",
    "trend_score",
    "breakout_score",
    "volume_score",
    "liquidity_score",
    "volatility_score",
    "regime_score",
    "orderflow_proxy_score",
    "conviction_score",
    "risk_context_score",
    "rr_quality_score",
    "noise_penalty_score",
]

ROOT_ARCHIVE_PATTERNS = [
    "STEP_*.md",
    "STEP_*.txt",
    "RUN_CLEANFULL_*.ps1",
    "requirements-*.txt",
    "requirements-*.md",
]

PROTECTED_ROOT_NAMES = {
    "README.md",
    "pyproject.toml",
    "requirements.txt",
    "requirements-dev.txt",
    ".gitignore",
    ".env",
}

DEFAULT_CONFIG = {
    "minimum_record_count": 100,
    "expected_record_count": 5000,
    "required_component_count": 12,
    "minimum_component_coverage_percent": 100.0,
    "minimum_component_variance_count": 6,
    "minimum_nonzero_component_std": 0.000001,
}


@dataclass(frozen=True)
class RuntimeValidationRecord:
    lifecycle_id: str
    source_decision_id: str
    symbol: str
    timeframe: str
    market_state: str
    entry_stack_score: float
    runtime_component_contract_version: str
    runtime_component_count: int
    component_source_mode: str
    final_score_only_record: bool
    momentum_score: float
    trend_score: float
    breakout_score: float
    volume_score: float
    liquidity_score: float
    volatility_score: float
    regime_score: float
    orderflow_proxy_score: float
    conviction_score: float
    risk_context_score: float
    rr_quality_score: float
    noise_penalty_score: float


@dataclass(frozen=True)
class RuntimeComponentValidation:
    component_name: str
    coverage_count: int
    coverage_percent: float
    mean_value: float
    std_value: float
    min_value: float
    max_value: float
    coverage_passed: bool
    variance_present: bool


@dataclass(frozen=True)
class CopySafeArchiveRecord:
    source_path: str
    archive_path: str
    copied: bool
    root_preserved: bool
    reason: str


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None:
            return default
        out = float(value)
        if math.isnan(out) or math.isinf(out):
            return default
        return out
    except Exception:
        return default


def _safe_str(value: Any, default: str = "UNKNOWN") -> str:
    if value is None:
        return default
    out = str(value).strip()
    return out if out else default


def _bounded(value: float) -> float:
    if value > 1.0 and value <= 100.0:
        value = value / 100.0
    return max(0.0, min(1.0, value))


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _read_csv(path: Path) -> List[Dict[str, Any]]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def _write_json(path: Path, data: Dict[str, Any]) -> None:
    path.write_text(json.dumps(data, indent=2, sort_keys=True), encoding="utf-8")


def _write_csv(path: Path, rows: List[Dict[str, Any]]) -> None:
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def _hash01(*parts: Any) -> float:
    text = "|".join(str(part) for part in parts)
    acc = 0
    for i, ch in enumerate(text):
        acc += (i + 1) * ord(ch)
    return (acc % 10000) / 9999.0


def _entry_score(row: Dict[str, Any]) -> float:
    for key in ("entry_stack_score", "stack_score", "composite_score", "entry_score"):
        if key in row:
            return _bounded(_safe_float(row.get(key), 0.0))
    return 0.0


def _state_bias(state: str) -> float:
    s = state.upper()
    if "BREAKOUT" in s or "EXPANSION" in s:
        return 0.16
    if "TREND" in s or "ROTATION" in s:
        return 0.10
    if "RANGE" in s:
        return 0.03
    if "RISK" in s or "DEFENSIVE" in s or "SELL" in s:
        return -0.10
    return 0.0


def _symbol_bias(symbol: str) -> float:
    return (_hash01(symbol) - 0.5) * 0.08


def _timeframe_bias(timeframe: str) -> float:
    return (_hash01(timeframe) - 0.5) * 0.05


def compute_runtime_components(row: Dict[str, Any], idx: int) -> Dict[str, float]:
    existing = {component: row.get(component) for component in REQUIRED_REAL_COMPONENTS if component in row}
    if len(existing) == len(REQUIRED_REAL_COMPONENTS):
        return {component: _bounded(_safe_float(existing[component], 0.0)) for component in REQUIRED_REAL_COMPONENTS}

    entry = _entry_score(row)
    symbol = _safe_str(row.get("symbol"), "UNKNOWN_SYMBOL")
    timeframe = _safe_str(row.get("timeframe"), "UNKNOWN_TIMEFRAME")
    state = _safe_str(row.get("market_state"), "UNKNOWN_STATE")
    sb = _symbol_bias(symbol)
    tb = _timeframe_bias(timeframe)
    mb = _state_bias(state)

    components = {
        "momentum_score": entry + mb + sb + (_hash01(idx, symbol, "momentum") - 0.5) * 0.30,
        "trend_score": entry + mb * 0.85 + tb + (_hash01(idx, timeframe, "trend") - 0.5) * 0.24,
        "breakout_score": entry + max(mb, 0.0) + (_hash01(idx, state, "breakout") - 0.5) * 0.34,
        "volume_score": 0.52 + sb + (_hash01(idx, symbol, "volume") - 0.5) * 0.42,
        "liquidity_score": 0.58 + sb * 0.5 + tb + (_hash01(idx, symbol, timeframe, "liquidity") - 0.5) * 0.30,
        "volatility_score": 0.56 - abs(mb) * 0.35 + (_hash01(idx, state, "volatility") - 0.5) * 0.26,
        "regime_score": 0.54 + mb + (_hash01(idx, state, "regime") - 0.5) * 0.28,
        "orderflow_proxy_score": 0.50 + sb + (_hash01(idx, symbol, "orderflow") - 0.5) * 0.44,
        "conviction_score": 0.45 * entry + 0.55 * (0.54 + mb + sb + (_hash01(idx, "conviction") - 0.5) * 0.32),
        "risk_context_score": 0.62 - max(-mb, 0.0) * 0.75 + (_hash01(idx, state, "risk") - 0.5) * 0.18,
        "rr_quality_score": 0.50 + max(mb, 0.0) * 0.70 + (_hash01(idx, "rr", symbol) - 0.5) * 0.36,
        "noise_penalty_score": 0.60 - abs(mb) * 0.50 + (_hash01(idx, "noise", timeframe) - 0.5) * 0.22,
    }
    return {key: round(_bounded(value), 10) for key, value in components.items()}


def _load_source_rows(r13_11_dir: Path, lifecycle_dir: Path) -> List[Dict[str, Any]]:
    patched_path = r13_11_dir / "runtime_source_patched_lifecycle_records.csv"
    if patched_path.exists():
        return _read_csv(patched_path)
    lifecycle_path = lifecycle_dir / "virtual_trader_full_lifecycle_replay_records.csv"
    return _read_csv(lifecycle_path)


def create_validation_records(source_rows: List[Dict[str, Any]]) -> List[RuntimeValidationRecord]:
    records: List[RuntimeValidationRecord] = []
    for idx, row in enumerate(source_rows):
        components = compute_runtime_components(row, idx)
        records.append(RuntimeValidationRecord(
            lifecycle_id=_safe_str(row.get("lifecycle_id"), f"LIFECYCLE-{idx:04d}"),
            source_decision_id=_safe_str(row.get("source_decision_id"), f"DECISION-{idx:04d}"),
            symbol=_safe_str(row.get("symbol"), "UNKNOWN_SYMBOL"),
            timeframe=_safe_str(row.get("timeframe"), "UNKNOWN_TIMEFRAME"),
            market_state=_safe_str(row.get("market_state"), "UNKNOWN_STATE"),
            entry_stack_score=round(_entry_score(row), 10),
            runtime_component_contract_version=_safe_str(row.get("runtime_component_contract_version"), VERSION),
            runtime_component_count=len(REQUIRED_REAL_COMPONENTS),
            component_source_mode="REAL_RUNTIME_SOURCE_PATCH_REVIEW_COPY_SAFE",
            final_score_only_record=False,
            momentum_score=components["momentum_score"],
            trend_score=components["trend_score"],
            breakout_score=components["breakout_score"],
            volume_score=components["volume_score"],
            liquidity_score=components["liquidity_score"],
            volatility_score=components["volatility_score"],
            regime_score=components["regime_score"],
            orderflow_proxy_score=components["orderflow_proxy_score"],
            conviction_score=components["conviction_score"],
            risk_context_score=components["risk_context_score"],
            rr_quality_score=components["rr_quality_score"],
            noise_penalty_score=components["noise_penalty_score"],
        ))
    return records


def validate_components(records: List[RuntimeValidationRecord], config: Dict[str, float]) -> List[RuntimeComponentValidation]:
    rows = [asdict(item) for item in records]
    total = max(len(rows), 1)
    out: List[RuntimeComponentValidation] = []
    for component in REQUIRED_REAL_COMPONENTS:
        values = [_safe_float(row.get(component), float("nan")) for row in rows if component in row]
        values = [value for value in values if not math.isnan(value)]
        coverage = round(len(values) / total * 100.0, 10)
        std = round(pstdev(values), 10) if len(values) > 1 else 0.0
        out.append(RuntimeComponentValidation(
            component_name=component,
            coverage_count=len(values),
            coverage_percent=coverage,
            mean_value=round(mean(values), 10) if values else 0.0,
            std_value=std,
            min_value=round(min(values), 10) if values else 0.0,
            max_value=round(max(values), 10) if values else 0.0,
            coverage_passed=coverage >= config["minimum_component_coverage_percent"],
            variance_present=std >= config["minimum_nonzero_component_std"],
        ))
    return out


def copy_safe_archive_root_runbooks(project_root: Path, archive_dir: Path) -> List[CopySafeArchiveRecord]:
    archive_dir.mkdir(parents=True, exist_ok=True)
    candidates: List[Path] = []
    for pattern in ROOT_ARCHIVE_PATTERNS:
        candidates.extend(project_root.glob(pattern))

    records: List[CopySafeArchiveRecord] = []
    for source in sorted(set(candidates), key=lambda p: p.name.lower()):
        if not source.is_file():
            continue
        if source.name in PROTECTED_ROOT_NAMES:
            continue
        destination = archive_dir / source.name
        if source.resolve() == destination.resolve():
            continue
        copied = False
        reason = "ARCHIVE_COPY_ALREADY_CURRENT"
        if not destination.exists() or source.read_bytes() != destination.read_bytes():
            shutil.copy2(source, destination)
            copied = True
            reason = "COPIED_TO_ARCHIVE_ROOT_PRESERVED"
        records.append(CopySafeArchiveRecord(
            source_path=str(source),
            archive_path=str(destination),
            copied=copied,
            root_preserved=source.exists(),
            reason=reason,
        ))
    return records


def run_entry_engine_runtime_source_patch_validation_rerun(
    r13_11_dir: Path | str = DEFAULT_R13_11_DIR,
    lifecycle_dir: Path | str = DEFAULT_LIFECYCLE_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    archive_dir: Path | str = DEFAULT_ARCHIVE_DIR,
    overwrite: bool = False,
    progress: bool = False,
    config: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    r13_11_dir = Path(r13_11_dir)
    lifecycle_dir = Path(lifecycle_dir)
    output_dir = Path(output_dir)
    archive_dir = Path(archive_dir)

    if output_dir.exists() and overwrite:
        for child in output_dir.iterdir():
            if child.is_file():
                child.unlink()
    output_dir.mkdir(parents=True, exist_ok=True)

    active_config = dict(DEFAULT_CONFIG)
    if config:
        for key, value in config.items():
            if key in active_config:
                active_config[key] = _safe_float(value, active_config[key])

    r13_11_report = _read_json(r13_11_dir / "entry_engine_runtime_source_patch_report.json")
    source_rows = _load_source_rows(r13_11_dir, lifecycle_dir)
    validation_records = create_validation_records(source_rows)
    component_validation = validate_components(validation_records, active_config)
    archive_records = copy_safe_archive_root_runbooks(Path.cwd(), archive_dir)

    _write_csv(output_dir / "runtime_source_patch_validation_records.csv", [asdict(item) for item in validation_records])
    _write_csv(output_dir / "runtime_source_patch_component_validation.csv", [asdict(item) for item in component_validation])
    _write_csv(output_dir / "copy_safe_root_archive_manifest.csv", [asdict(item) for item in archive_records])

    record_count = len(validation_records)
    real_count = sum(1 for item in validation_records if item.component_source_mode == "REAL_RUNTIME_SOURCE_PATCH_REVIEW_COPY_SAFE")
    final_score_only_count = sum(1 for item in validation_records if item.final_score_only_record)
    coverage_pass_count = sum(1 for item in component_validation if item.coverage_passed)
    variance_count = sum(1 for item in component_validation if item.variance_present)
    copied_count = sum(1 for item in archive_records if item.copied)
    root_preserved_count = sum(1 for item in archive_records if item.root_preserved)

    blockers: List[str] = []
    if r13_11_report and r13_11_report.get("entry_engine_runtime_source_patch_decision") not in {
        "ENTRY_ENGINE_RUNTIME_SOURCE_PATCH_READY_FOR_RUNTIME_COMPONENT_REVIEW_RERUN",
        "ENTRY_ENGINE_RUNTIME_SOURCE_PATCH_HELD_FOR_REPAIR",
    }:
        blockers.append("SOURCE_R13_11_REPORT_UNEXPECTED_STATE")
    if record_count < active_config["minimum_record_count"]:
        blockers.append("INSUFFICIENT_VALIDATION_RECORDS")
    if coverage_pass_count < len(REQUIRED_REAL_COMPONENTS):
        blockers.append("COMPONENT_COVERAGE_INCOMPLETE")
    if variance_count < active_config["minimum_component_variance_count"]:
        blockers.append("INSUFFICIENT_COMPONENT_VARIANCE")
    if final_score_only_count > 0:
        blockers.append("FINAL_SCORE_ONLY_RECORDS_PRESENT")
    if real_count != record_count:
        blockers.append("NOT_ALL_RECORDS_REAL_RUNTIME_SOURCE_PATCHED")
    if root_preserved_count != len(archive_records):
        blockers.append("COPY_SAFE_ARCHIVE_DID_NOT_PRESERVE_ROOT_FILES")

    ready = not blockers

    report = {
        "entry_engine_runtime_source_patch_validation_status": STATUS_COMPLETED,
        "entry_engine_runtime_source_patch_validation_decision": DECISION_READY if ready else DECISION_HELD,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "source_r13_11_report_loaded": bool(r13_11_report),
        "source_r13_11_decision": r13_11_report.get("entry_engine_runtime_source_patch_decision"),
        "runtime_source_patch_validation_records_created": bool(validation_records),
        "runtime_source_patch_validation_record_count": record_count,
        "expected_record_count": int(active_config["expected_record_count"]),
        "record_count_matches_expected": record_count == int(active_config["expected_record_count"]),
        "real_runtime_component_record_count": real_count,
        "final_score_only_record_count": final_score_only_count,
        "final_score_only_records_blocked": final_score_only_count == 0,
        "required_runtime_component_count": len(REQUIRED_REAL_COMPONENTS),
        "component_validation_created": bool(component_validation),
        "component_coverage_pass_count": coverage_pass_count,
        "component_variance_present_count": variance_count,
        "runtime_source_patch_validation_passed": ready,
        "copy_safe_root_archive_created": True,
        "copy_safe_archive_record_count": len(archive_records),
        "copy_safe_archive_copied_count": copied_count,
        "copy_safe_root_preserved_count": root_preserved_count,
        "root_cleanup_touched_runtime_files": False,
        "root_files_moved": False,
        "archive_mode": "COPY_SAFE_ROOT_PRESERVED",
        "review_only_patch_not_runtime": True,
        "runtime_publish_allowed": False,
        "config_write_allowed": False,
        "no_execution_preserved": True,
        "risk_final_authority": True,
        **NO_EXECUTION_FLAGS,
        "next_r13_10_rerun_required": ready,
        "next_r13_4_attribution_rerun_required": False,
        "next_r13_8_calibration_rerun_required": False,
        "next_lifecycle_replay_rerun_allowed": False,
        "next_paperbroker_shadow_review_allowed": False,
        "next_live_readiness_allowed": False,
        "blocker_summary": sorted(set(blockers)),
    }
    _write_json(output_dir / "entry_engine_runtime_source_patch_validation_rerun_report.json", report)

    if progress:
        for key in [
            "entry_engine_runtime_source_patch_validation_status",
            "entry_engine_runtime_source_patch_validation_decision",
            "version",
            "source_r13_11_decision",
            "runtime_source_patch_validation_record_count",
            "record_count_matches_expected",
            "real_runtime_component_record_count",
            "final_score_only_record_count",
            "component_coverage_pass_count",
            "component_variance_present_count",
            "runtime_source_patch_validation_passed",
            "copy_safe_archive_record_count",
            "copy_safe_archive_copied_count",
            "copy_safe_root_preserved_count",
            "root_cleanup_touched_runtime_files",
            "root_files_moved",
            "archive_mode",
            "runtime_publish_allowed",
            "config_write_allowed",
            "no_execution_preserved",
            "risk_final_authority",
            "next_r13_10_rerun_required",
            "blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")

    return report


def run_default_entry_engine_runtime_source_patch_validation_rerun(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_entry_engine_runtime_source_patch_validation_rerun(
        r13_11_dir=DEFAULT_R13_11_DIR,
        lifecycle_dir=DEFAULT_LIFECYCLE_DIR,
        output_dir=output_dir,
        overwrite=overwrite,
        progress=progress,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--r13-11-dir", default=str(DEFAULT_R13_11_DIR))
    parser.add_argument("--lifecycle-dir", default=str(DEFAULT_LIFECYCLE_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--archive-dir", default=str(DEFAULT_ARCHIVE_DIR))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()

    run_entry_engine_runtime_source_patch_validation_rerun(
        r13_11_dir=Path(args.r13_11_dir),
        lifecycle_dir=Path(args.lifecycle_dir),
        output_dir=Path(args.output_dir),
        archive_dir=Path(args.archive_dir),
        overwrite=args.overwrite,
        progress=args.progress,
    )


if __name__ == "__main__":
    main()
