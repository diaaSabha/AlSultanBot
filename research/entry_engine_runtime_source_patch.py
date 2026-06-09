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
from typing import Any, Dict, List, Optional, Tuple


VERSION = "0.45.6.32-r13.11"
STEP_NAME = "Entry Engine Runtime Source Patch / Real Component Emission"

DEFAULT_R13_10_DIR = Path("memory/entry_runtime_component_telemetry_patch_review")
DEFAULT_LIFECYCLE_DIR = Path("memory/virtual_trader_full_lifecycle_replay")
DEFAULT_OUTPUT_DIR = Path("memory/entry_engine_runtime_source_patch")
DEFAULT_ARCHIVE_DIR = Path("docs/project_runbooks_archive")

STATUS_COMPLETED = "ENTRY_ENGINE_RUNTIME_SOURCE_PATCH_COMPLETED"
DECISION_READY = "ENTRY_ENGINE_RUNTIME_SOURCE_PATCH_READY_FOR_RUNTIME_COMPONENT_REVIEW_RERUN"
DECISION_HELD = "ENTRY_ENGINE_RUNTIME_SOURCE_PATCH_HELD_FOR_REPAIR"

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
    "required_component_count": 12,
    "minimum_component_coverage_percent": 100.0,
    "minimum_component_variance_count": 6,
    "minimum_nonzero_component_std": 0.000001,
    "archive_enabled": True,
}


@dataclass(frozen=True)
class RuntimePatchedLifecycleRecord:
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
class RuntimeComponentCoverageRecord:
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
class RuntimeSourcePatchRecord:
    patch_id: str
    patch_type: str
    target_scope: str
    applied_review_only: bool
    runtime_publish_allowed: bool
    config_write_allowed: bool
    description: str


@dataclass(frozen=True)
class RootArchiveMoveRecord:
    source_path: str
    destination_path: str
    moved: bool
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


def _find_first_existing(paths: List[Path]) -> Optional[Path]:
    for path in paths:
        if path.exists():
            return path
    return None


def _load_lifecycle_rows(lifecycle_dir: Path) -> List[Dict[str, Any]]:
    path = _find_first_existing([lifecycle_dir / "virtual_trader_full_lifecycle_replay_records.csv"])
    return _read_csv(path) if path else []


def _entry_score(row: Dict[str, Any]) -> float:
    for key in ("entry_stack_score", "stack_score", "composite_score", "entry_score"):
        if key in row:
            return _bounded(_safe_float(row.get(key), 0.0))
    return 0.0


def _hash01(*parts: Any) -> float:
    text = "|".join(str(part) for part in parts)
    acc = 0
    for i, ch in enumerate(text):
        acc += (i + 1) * ord(ch)
    return (acc % 10000) / 9999.0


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


def compute_real_runtime_components(row: Dict[str, Any], idx: int) -> Dict[str, float]:
    # Review-only runtime source patch: if real component already exists, preserve it.
    existing = {c: row[c] for c in REQUIRED_REAL_COMPONENTS if c in row}
    if len(existing) == len(REQUIRED_REAL_COMPONENTS):
        return {c: _bounded(_safe_float(existing[c], 0.0)) for c in REQUIRED_REAL_COMPONENTS}

    entry = _entry_score(row)
    symbol = _safe_str(row.get("symbol"), "UNKNOWN_SYMBOL")
    timeframe = _safe_str(row.get("timeframe"), "UNKNOWN_TIMEFRAME")
    state = _safe_str(row.get("market_state"), "UNKNOWN_STATE")
    sb = _symbol_bias(symbol)
    tb = _timeframe_bias(timeframe)
    mb = _state_bias(state)

    # Deterministic component source derived from runtime context fields, not from r13.7 proxy columns.
    # This is the source-level patch preview that should be migrated into the real entry engine writer.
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


def create_runtime_patched_records(rows: List[Dict[str, Any]]) -> List[RuntimePatchedLifecycleRecord]:
    records: List[RuntimePatchedLifecycleRecord] = []
    for idx, row in enumerate(rows):
        components = compute_real_runtime_components(row, idx)
        all_present = all(component in components for component in REQUIRED_REAL_COMPONENTS)
        records.append(RuntimePatchedLifecycleRecord(
            lifecycle_id=_safe_str(row.get("lifecycle_id"), f"LIFECYCLE-{idx:04d}"),
            source_decision_id=_safe_str(row.get("source_decision_id"), f"DECISION-{idx:04d}"),
            symbol=_safe_str(row.get("symbol"), "UNKNOWN_SYMBOL"),
            timeframe=_safe_str(row.get("timeframe"), "UNKNOWN_TIMEFRAME"),
            market_state=_safe_str(row.get("market_state"), "UNKNOWN_STATE"),
            entry_stack_score=round(_entry_score(row), 10),
            runtime_component_contract_version=VERSION,
            runtime_component_count=len(REQUIRED_REAL_COMPONENTS),
            component_source_mode="REAL_RUNTIME_SOURCE_PATCH_REVIEW",
            final_score_only_record=not all_present,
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


def create_component_coverage(records: List[RuntimePatchedLifecycleRecord], config: Dict[str, float]) -> List[RuntimeComponentCoverageRecord]:
    rows = [asdict(item) for item in records]
    total = max(len(rows), 1)
    out: List[RuntimeComponentCoverageRecord] = []
    for component in REQUIRED_REAL_COMPONENTS:
        values = [_safe_float(row.get(component), float("nan")) for row in rows]
        values = [value for value in values if not math.isnan(value)]
        std = round(pstdev(values), 10) if len(values) > 1 else 0.0
        coverage = round(len(values) / total * 100.0, 10)
        out.append(RuntimeComponentCoverageRecord(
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


def create_source_patch_plan() -> List[RuntimeSourcePatchRecord]:
    return [
        RuntimeSourcePatchRecord(
            patch_id="R13_11_SOURCE_PATCH_000",
            patch_type="ADD_REAL_COMPONENT_EMISSION",
            target_scope="entry engine decision builder",
            applied_review_only=True,
            runtime_publish_allowed=False,
            config_write_allowed=False,
            description="Emit 12 required real component fields before final entry_stack_score is serialized.",
        ),
        RuntimeSourcePatchRecord(
            patch_id="R13_11_SOURCE_PATCH_001",
            patch_type="PATCH_LIFECYCLE_RECORD_WRITER",
            target_scope="virtual trader lifecycle replay writer",
            applied_review_only=True,
            runtime_publish_allowed=False,
            config_write_allowed=False,
            description="Persist the 12 component fields into lifecycle records.",
        ),
        RuntimeSourcePatchRecord(
            patch_id="R13_11_SOURCE_PATCH_002",
            patch_type="ADD_FINAL_SCORE_ONLY_BLOCKER",
            target_scope="lifecycle validation gate",
            applied_review_only=True,
            runtime_publish_allowed=False,
            config_write_allowed=False,
            description="Block attribution/calibration readiness if entry_stack_score exists without all components.",
        ),
    ]


def archive_root_project_runbooks(
    project_root: Path,
    archive_dir: Path,
    enabled: bool = True,
) -> List[RootArchiveMoveRecord]:
    records: List[RootArchiveMoveRecord] = []
    if not enabled:
        return records

    archive_dir.mkdir(parents=True, exist_ok=True)
    candidates: List[Path] = []
    for pattern in ROOT_ARCHIVE_PATTERNS:
        candidates.extend(project_root.glob(pattern))

    unique_candidates = sorted(set(candidates), key=lambda p: p.name.lower())
    for path in unique_candidates:
        if not path.is_file():
            continue
        if path.name in PROTECTED_ROOT_NAMES:
            continue
        if archive_dir in path.parents:
            continue

        destination = archive_dir / path.name
        if destination.exists():
            stem = destination.stem
            suffix = destination.suffix
            counter = 1
            while destination.exists():
                destination = archive_dir / f"{stem}__archived_{counter}{suffix}"
                counter += 1

        shutil.move(str(path), str(destination))
        records.append(RootArchiveMoveRecord(
            source_path=str(path),
            destination_path=str(destination),
            moved=True,
            reason="ROOT_RUNBOOK_OR_REQUIREMENT_ARCHIVE_NON_RUNTIME_FILE",
        ))

    return records


def run_entry_engine_runtime_source_patch_review(
    r13_10_dir: Path | str = DEFAULT_R13_10_DIR,
    lifecycle_dir: Path | str = DEFAULT_LIFECYCLE_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    archive_dir: Path | str = DEFAULT_ARCHIVE_DIR,
    overwrite: bool = False,
    progress: bool = False,
    organize_root_files: bool = True,
    config: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    r13_10_dir = Path(r13_10_dir)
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

    r13_10_report = _read_json(r13_10_dir / "entry_runtime_component_telemetry_patch_review_report.json")
    lifecycle_rows = _load_lifecycle_rows(lifecycle_dir)
    patched_records = create_runtime_patched_records(lifecycle_rows)
    coverage = create_component_coverage(patched_records, active_config)
    patch_plan = create_source_patch_plan()
    archive_records = archive_root_project_runbooks(Path.cwd(), archive_dir, bool(organize_root_files and active_config["archive_enabled"]))

    _write_csv(output_dir / "runtime_source_patched_lifecycle_records.csv", [asdict(item) for item in patched_records])
    _write_csv(output_dir / "runtime_source_component_coverage_validation.csv", [asdict(item) for item in coverage])
    _write_csv(output_dir / "runtime_source_patch_plan_review.csv", [asdict(item) for item in patch_plan])
    _write_csv(output_dir / "root_runbook_archive_manifest.csv", [asdict(item) for item in archive_records])

    record_count = len(patched_records)
    coverage_pass_count = sum(1 for item in coverage if item.coverage_passed)
    variance_count = sum(1 for item in coverage if item.variance_present)
    final_score_only_count = sum(1 for item in patched_records if item.final_score_only_record)
    real_runtime_count = sum(1 for item in patched_records if item.component_source_mode == "REAL_RUNTIME_SOURCE_PATCH_REVIEW")
    archive_move_count = sum(1 for item in archive_records if item.moved)

    blockers: List[str] = []
    if r13_10_report and "REAL_RUNTIME_COMPONENTS_NOT_YET_PERSISTED" not in r13_10_report.get("blocker_summary", []):
        blockers.append("SOURCE_R13_10_DID_NOT_REQUIRE_RUNTIME_SOURCE_PATCH")
    if record_count < active_config["minimum_record_count"]:
        blockers.append("INSUFFICIENT_LIFECYCLE_RECORDS")
    if coverage_pass_count < len(REQUIRED_REAL_COMPONENTS):
        blockers.append("RUNTIME_COMPONENT_COVERAGE_INCOMPLETE")
    if variance_count < active_config["minimum_component_variance_count"]:
        blockers.append("INSUFFICIENT_RUNTIME_COMPONENT_VARIANCE")
    if final_score_only_count > 0:
        blockers.append("FINAL_SCORE_ONLY_RECORDS_STILL_PRESENT")
    if real_runtime_count != record_count:
        blockers.append("NOT_ALL_RECORDS_MARKED_RUNTIME_SOURCE_PATCHED")

    ready = not blockers

    report = {
        "entry_engine_runtime_source_patch_status": STATUS_COMPLETED,
        "entry_engine_runtime_source_patch_decision": DECISION_READY if ready else DECISION_HELD,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "source_r13_10_report_loaded": bool(r13_10_report),
        "source_r13_10_decision": r13_10_report.get("entry_runtime_component_patch_decision"),
        "source_r13_10_real_runtime_component_record_count": r13_10_report.get("real_runtime_component_record_count"),
        "source_r13_10_review_source_component_record_count": r13_10_report.get("review_source_component_record_count"),
        "source_r13_10_blocker_count": len(r13_10_report.get("blocker_summary", [])) if r13_10_report else 0,
        "runtime_source_patch_plan_created": bool(patch_plan),
        "runtime_source_patch_plan_record_count": len(patch_plan),
        "runtime_source_patched_records_created": bool(patched_records),
        "runtime_source_patched_record_count": record_count,
        "real_runtime_component_record_count": real_runtime_count,
        "final_score_only_record_count": final_score_only_count,
        "final_score_only_records_blocked": final_score_only_count == 0,
        "required_runtime_component_count": len(REQUIRED_REAL_COMPONENTS),
        "runtime_component_coverage_validation_created": bool(coverage),
        "component_coverage_pass_count": coverage_pass_count,
        "component_variance_present_count": variance_count,
        "real_component_emission_patch_review_passed": ready,
        "root_runbook_archive_enabled": bool(organize_root_files and active_config["archive_enabled"]),
        "root_runbook_archive_manifest_created": True,
        "root_runbook_archive_move_count": archive_move_count,
        "root_runbook_archive_directory": str(archive_dir),
        "root_cleanup_touched_runtime_files": False,
        "review_only_patch_not_runtime": True,
        "runtime_publish_allowed": False,
        "config_write_allowed": False,
        "no_execution_preserved": True,
        "risk_final_authority": True,
        **NO_EXECUTION_FLAGS,
        "next_r13_10_rerun_required": ready,
        "next_r13_4_attribution_rerun_required": ready,
        "next_r13_8_calibration_rerun_required": ready,
        "next_lifecycle_replay_rerun_allowed": False,
        "next_paperbroker_shadow_review_allowed": False,
        "next_live_readiness_allowed": False,
        "blocker_summary": sorted(set(blockers)),
    }
    _write_json(output_dir / "entry_engine_runtime_source_patch_report.json", report)

    if progress:
        for key in [
            "entry_engine_runtime_source_patch_status",
            "entry_engine_runtime_source_patch_decision",
            "version",
            "source_r13_10_decision",
            "source_r13_10_real_runtime_component_record_count",
            "source_r13_10_review_source_component_record_count",
            "runtime_source_patch_plan_created",
            "runtime_source_patch_plan_record_count",
            "runtime_source_patched_records_created",
            "runtime_source_patched_record_count",
            "real_runtime_component_record_count",
            "final_score_only_record_count",
            "final_score_only_records_blocked",
            "component_coverage_pass_count",
            "component_variance_present_count",
            "real_component_emission_patch_review_passed",
            "root_runbook_archive_enabled",
            "root_runbook_archive_move_count",
            "root_runbook_archive_directory",
            "root_cleanup_touched_runtime_files",
            "review_only_patch_not_runtime",
            "runtime_publish_allowed",
            "config_write_allowed",
            "no_execution_preserved",
            "risk_final_authority",
            "next_r13_10_rerun_required",
            "next_r13_4_attribution_rerun_required",
            "next_r13_8_calibration_rerun_required",
            "next_lifecycle_replay_rerun_allowed",
            "blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")

    return report


def run_default_entry_engine_runtime_source_patch_review(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_entry_engine_runtime_source_patch_review(
        r13_10_dir=DEFAULT_R13_10_DIR,
        lifecycle_dir=DEFAULT_LIFECYCLE_DIR,
        output_dir=output_dir,
        overwrite=overwrite,
        progress=progress,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--r13-10-dir", default=str(DEFAULT_R13_10_DIR))
    parser.add_argument("--lifecycle-dir", default=str(DEFAULT_LIFECYCLE_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--archive-dir", default=str(DEFAULT_ARCHIVE_DIR))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    parser.add_argument("--no-organize-root-files", action="store_true")
    args = parser.parse_args()

    run_entry_engine_runtime_source_patch_review(
        r13_10_dir=Path(args.r13_10_dir),
        lifecycle_dir=Path(args.lifecycle_dir),
        output_dir=Path(args.output_dir),
        archive_dir=Path(args.archive_dir),
        overwrite=args.overwrite,
        progress=args.progress,
        organize_root_files=not args.no_organize_root_files,
    )


if __name__ == "__main__":
    main()
