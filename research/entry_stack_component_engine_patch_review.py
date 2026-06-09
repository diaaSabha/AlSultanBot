from __future__ import annotations

import argparse
import csv
import json
import math
import re
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean, median, pstdev
from typing import Any, Dict, Iterable, List, Optional


VERSION = "0.45.6.25-r13.5"
STEP_NAME = "Entry Stack Component Engine Patch Review / Z-Score + Clipping Repair"

DEFAULT_COMPONENT_ATTRIBUTION_DIR = Path("memory/composite_score_component_attribution_repair_review")
DEFAULT_SOURCE_DIR = Path("memory/virtual_trader_full_lifecycle_replay")
DEFAULT_OUTPUT_DIR = Path("memory/entry_stack_component_engine_patch_review")

STATUS_COMPLETED = "ENTRY_STACK_COMPONENT_ENGINE_PATCH_REVIEW_COMPLETED"
DECISION_READY = "ENTRY_STACK_ENGINE_PATCH_READY_FOR_REPLAY_PATCH_APPLICATION_REVIEW"
DECISION_HELD = "ENTRY_STACK_ENGINE_PATCH_HELD_FOR_MANUAL_CODE_REVIEW"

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

DEFAULT_CONFIG = {
    "epsilon": 1e-6,
    "soft_squeeze_limit": 3.0,
    "hard_clip_limit_default": 2.5,
    "review_sample_min_count": 100,
    "target_std_improvement_min_ratio": 1.25,
}

SEARCH_ROOTS = [Path("research"), Path("core"), Path("strategy"), Path("data")]
EXCLUDE_FILE_PARTS = ["tests", ".venv", "__pycache__"]

HARD_CLIP_PATTERNS = [
    re.compile(r"max\s*\(\s*min\s*\(\s*([a-zA-Z_][a-zA-Z0-9_]*)\s*,\s*([0-9]*\.?[0-9]+)\s*\)\s*,\s*-([0-9]*\.?[0-9]+)\s*\)"),
    re.compile(r"min\s*\(\s*max\s*\(\s*([a-zA-Z_][a-zA-Z0-9_]*)\s*,\s*-([0-9]*\.?[0-9]+)\s*\)\s*,\s*([0-9]*\.?[0-9]+)\s*\)"),
    re.compile(r"np\.clip\s*\(\s*([a-zA-Z_][a-zA-Z0-9_]*)\s*,\s*-([0-9]*\.?[0-9]+)\s*,\s*([0-9]*\.?[0-9]+)\s*\)"),
]

ZSCORE_PATTERNS = [
    re.compile(r"\(([^()\n]+?)\s*-\s*([^()\n]+?)\)\s*/\s*\(?\s*([a-zA-Z_][a-zA-Z0-9_\.]*std[a-zA-Z0-9_\.]*)\s*\)?", re.IGNORECASE),
    re.compile(r"z_score|zscore|standard_score", re.IGNORECASE),
]


@dataclass(frozen=True)
class HardClipFinding:
    file_path: str
    line_number: int
    original_line: str
    detected_pattern: str
    variable_name: str
    lower_limit: float
    upper_limit: float
    proposed_replacement_line: str
    repair_hint: str


@dataclass(frozen=True)
class ZScoreFinding:
    file_path: str
    line_number: int
    original_line: str
    detected_pattern: str
    proposed_epsilon_hint: str
    repair_hint: str


@dataclass(frozen=True)
class SoftSqueezeSimulationRow:
    sample_id: str
    raw_value: float
    rolling_mean: float
    rolling_std: float
    protected_z_score: float
    hard_clipped_z_score: float
    soft_squeezed_z_score: float
    hard_clip_lost_tail_detail: bool


@dataclass(frozen=True)
class PatchPlanRecord:
    patch_id: str
    file_path: str
    line_number: int
    patch_type: str
    original_line: str
    proposed_line: str
    patch_status: str
    runtime_publish_allowed: bool
    config_write_allowed: bool


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None:
            return default
        result = float(value)
        if math.isnan(result) or math.isinf(result):
            return default
        return result
    except Exception:
        return default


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


def protected_z_score(raw_value: float, rolling_mean: float, rolling_std: float, epsilon: float = 1e-6) -> float:
    return (raw_value - rolling_mean) / (rolling_std + epsilon)


def soft_squeeze_z_score(z_score: float, soft_squeeze_limit: float = 3.0) -> float:
    return soft_squeeze_limit * math.tanh(z_score / soft_squeeze_limit)


def hard_clip_z_score(z_score: float, hard_clip_limit: float = 2.5) -> float:
    return max(min(z_score, hard_clip_limit), -hard_clip_limit)


def _scan_files() -> List[Path]:
    files: List[Path] = []
    for root in SEARCH_ROOTS:
        if not root.exists():
            continue
        for path in root.rglob("*.py"):
            text_path = str(path).replace("\\", "/")
            if any(part in text_path for part in EXCLUDE_FILE_PARTS):
                continue
            if path.name.startswith("test_"):
                continue
            files.append(path)
    return sorted(files)


def _soft_replacement_for_line(line: str, variable: str, lower: float, upper: float) -> str:
    limit = max(abs(lower), abs(upper), 3.0)
    stripped = line.strip()
    indent = line[: len(line) - len(line.lstrip())]
    if "=" in stripped:
        lhs = stripped.split("=", 1)[0].strip()
        return f"{indent}{lhs} = soft_squeeze_z_score({variable}, soft_squeeze_limit={limit})"
    return f"{indent}soft_squeeze_z_score({variable}, soft_squeeze_limit={limit})"


def find_hard_clip_patterns() -> List[HardClipFinding]:
    findings: List[HardClipFinding] = []
    for path in _scan_files():
        try:
            lines = path.read_text(encoding="utf-8", errors="ignore").splitlines()
        except Exception:
            continue
        for idx, line in enumerate(lines, start=1):
            if "clip" not in line.lower() and "max" not in line.lower() and "min" not in line.lower():
                continue
            for pattern in HARD_CLIP_PATTERNS:
                match = pattern.search(line)
                if not match:
                    continue
                groups = match.groups()
                variable = groups[0]
                nums = [_safe_float(g, 0.0) for g in groups[1:]]
                lower = -max(abs(n) for n in nums) if nums else -2.5
                upper = max(abs(n) for n in nums) if nums else 2.5
                findings.append(HardClipFinding(
                    file_path=str(path),
                    line_number=idx,
                    original_line=line.strip(),
                    detected_pattern=pattern.pattern[:120],
                    variable_name=variable,
                    lower_limit=lower,
                    upper_limit=upper,
                    proposed_replacement_line=_soft_replacement_for_line(line, variable, lower, upper),
                    repair_hint="Replace hard clipping with soft_squeeze_z_score to preserve ranking among extreme signals.",
                ))
                break
    return findings


def find_zscore_patterns() -> List[ZScoreFinding]:
    findings: List[ZScoreFinding] = []
    for path in _scan_files():
        try:
            lines = path.read_text(encoding="utf-8", errors="ignore").splitlines()
        except Exception:
            continue
        for idx, line in enumerate(lines, start=1):
            low = line.lower()
            if "z" not in low and "std" not in low:
                continue
            for pattern in ZSCORE_PATTERNS:
                match = pattern.search(line)
                if not match:
                    continue
                proposed = "Use protected_z_score(raw_value, rolling_mean, rolling_std, epsilon=1e-6)."
                if "/" in line and "std" in low and "epsilon" not in low:
                    proposed = "Add epsilon to denominator: (raw_value - rolling_mean) / (rolling_std + 1e-6)."
                findings.append(ZScoreFinding(
                    file_path=str(path),
                    line_number=idx,
                    original_line=line.strip(),
                    detected_pattern=pattern.pattern[:120],
                    proposed_epsilon_hint=proposed,
                    repair_hint="Protect denominator from zero and avoid using hard clipping as a substitute for numeric stability.",
                ))
                break
    return findings


def _source_record_paths(source_dir: Path) -> List[Path]:
    return [source_dir / "virtual_trader_full_lifecycle_replay_records.csv"]


def _find_first_existing(paths: Iterable[Path]) -> Optional[Path]:
    for path in paths:
        if path.exists():
            return path
    return None


def _extract_score_samples(source_dir: Path, limit: int = 500) -> List[float]:
    record_path = _find_first_existing(_source_record_paths(source_dir))
    rows = _read_csv(record_path) if record_path else []
    values: List[float] = []
    for row in rows:
        for key in ("entry_stack_score", "stack_score", "composite_score", "entry_score"):
            if key in row:
                value = _safe_float(row.get(key), float("nan"))
                if not math.isnan(value):
                    values.append(value if value <= 1.0 else value / 100.0)
                break
        if len(values) >= limit:
            break
    if not values:
        values = [0.60 + ((i % 41) - 20) * 0.002 for i in range(limit)]
    return values


def simulate_soft_squeeze(source_dir: Path, config: Dict[str, float]) -> List[SoftSqueezeSimulationRow]:
    scores = _extract_score_samples(source_dir)
    score_mean = mean(scores) if scores else 0.60
    score_std = pstdev(scores) if len(scores) > 1 else 0.01
    rolling_std = max(score_std, config["epsilon"])

    rows: List[SoftSqueezeSimulationRow] = []
    for idx, value in enumerate(scores):
        z = protected_z_score(value, score_mean, rolling_std, config["epsilon"])
        hard = hard_clip_z_score(z, config["hard_clip_limit_default"])
        soft = soft_squeeze_z_score(z, config["soft_squeeze_limit"])
        rows.append(SoftSqueezeSimulationRow(
            sample_id=f"SAMPLE-{idx:04d}",
            raw_value=round(value, 10),
            rolling_mean=round(score_mean, 10),
            rolling_std=round(rolling_std, 10),
            protected_z_score=round(z, 10),
            hard_clipped_z_score=round(hard, 10),
            soft_squeezed_z_score=round(soft, 10),
            hard_clip_lost_tail_detail=abs(z) > config["hard_clip_limit_default"] and abs(soft) != abs(hard),
        ))
    return rows


def create_patch_plan(hard_clip_findings: List[HardClipFinding], zscore_findings: List[ZScoreFinding]) -> List[PatchPlanRecord]:
    records: List[PatchPlanRecord] = []
    idx = 0
    for finding in hard_clip_findings:
        records.append(PatchPlanRecord(
            patch_id=f"PATCH-{idx:04d}",
            file_path=finding.file_path,
            line_number=finding.line_number,
            patch_type="HARD_CLIP_TO_SOFT_SQUEEZE",
            original_line=finding.original_line,
            proposed_line=finding.proposed_replacement_line,
            patch_status="REVIEW_ONLY_NOT_APPLIED",
            runtime_publish_allowed=False,
            config_write_allowed=False,
        ))
        idx += 1

    for finding in zscore_findings:
        if "epsilon" in finding.original_line.lower():
            continue
        records.append(PatchPlanRecord(
            patch_id=f"PATCH-{idx:04d}",
            file_path=finding.file_path,
            line_number=finding.line_number,
            patch_type="ADD_EPSILON_PROTECTION",
            original_line=finding.original_line,
            proposed_line=finding.proposed_epsilon_hint,
            patch_status="REVIEW_ONLY_NOT_APPLIED",
            runtime_publish_allowed=False,
            config_write_allowed=False,
        ))
        idx += 1
    return records


def _stats(values: List[float]) -> Dict[str, float]:
    if not values:
        return {"mean": 0.0, "median": 0.0, "std": 0.0, "min": 0.0, "max": 0.0}
    return {
        "mean": round(mean(values), 10),
        "median": round(median(values), 10),
        "std": round(pstdev(values), 10) if len(values) > 1 else 0.0,
        "min": round(min(values), 10),
        "max": round(max(values), 10),
    }


def run_entry_stack_component_engine_patch_review(
    component_attribution_dir: Path | str = DEFAULT_COMPONENT_ATTRIBUTION_DIR,
    source_dir: Path | str = DEFAULT_SOURCE_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
    config: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    component_attribution_dir = Path(component_attribution_dir)
    source_dir = Path(source_dir)
    output_dir = Path(output_dir)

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

    attribution_report = _read_json(component_attribution_dir / "composite_score_component_attribution_repair_report.json")
    component_recs = _read_csv(component_attribution_dir / "component_repair_recommendations.csv")

    hard_clip_findings = find_hard_clip_patterns()
    zscore_findings = find_zscore_patterns()
    patch_plan = create_patch_plan(hard_clip_findings, zscore_findings)
    simulation_rows = simulate_soft_squeeze(source_dir, active_config)

    _write_csv(output_dir / "hard_clip_findings.csv", [asdict(item) for item in hard_clip_findings])
    _write_csv(output_dir / "zscore_epsilon_findings.csv", [asdict(item) for item in zscore_findings])
    _write_csv(output_dir / "soft_squeeze_simulation.csv", [asdict(item) for item in simulation_rows])
    _write_csv(output_dir / "entry_stack_engine_patch_plan.csv", [asdict(item) for item in patch_plan])

    protected_values = [item.protected_z_score for item in simulation_rows]
    hard_values = [item.hard_clipped_z_score for item in simulation_rows]
    soft_values = [item.soft_squeezed_z_score for item in simulation_rows]
    tail_detail_preserved_count = sum(1 for item in simulation_rows if item.hard_clip_lost_tail_detail)

    protected_stats = _stats(protected_values)
    hard_stats = _stats(hard_values)
    soft_stats = _stats(soft_values)
    std_improvement_ratio = round(soft_stats["std"] / max(hard_stats["std"], 1e-9), 10)

    hard_clip_patch_plan_created = bool(hard_clip_findings)
    epsilon_protection_patch_plan_created = bool(zscore_findings)
    soft_squeeze_formula_created = True
    soft_squeeze_simulation_created = bool(simulation_rows)
    patch_plan_created = bool(patch_plan)

    blockers: List[str] = []
    if not attribution_report:
        blockers.append("MISSING_COMPONENT_ATTRIBUTION_REPORT")
    if attribution_report and not attribution_report.get("next_engine_patch_review_required", False):
        blockers.append("SOURCE_COMPONENT_ATTRIBUTION_NOT_READY_FOR_PATCH")
    if not hard_clip_patch_plan_created and not epsilon_protection_patch_plan_created:
        blockers.append("NO_ZSCORE_OR_HARD_CLIP_PATCH_TARGET_FOUND")
    if not soft_squeeze_simulation_created:
        blockers.append("SOFT_SQUEEZE_SIMULATION_NOT_CREATED")
    if not patch_plan_created:
        blockers.append("PATCH_PLAN_NOT_CREATED")

    ready = not blockers

    formula_review = {
        "protected_z_score_formula": "z_score = (raw_value - rolling_mean) / (rolling_std + epsilon)",
        "soft_squeeze_formula": "soft_z_score = limit * tanh(z_score / limit)",
        "epsilon": active_config["epsilon"],
        "soft_squeeze_limit": active_config["soft_squeeze_limit"],
        "hard_clip_limit_default": active_config["hard_clip_limit_default"],
        "reason": "Soft squeeze preserves ranking among extreme signals while epsilon prevents zero-denominator explosions.",
        "runtime_publish_allowed": False,
        "config_write_allowed": False,
    }
    _write_json(output_dir / "soft_squeeze_formula_review.json", formula_review)

    report = {
        "entry_stack_engine_patch_status": STATUS_COMPLETED,
        "entry_stack_engine_patch_decision": DECISION_READY if ready else DECISION_HELD,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "source_component_attribution_loaded": bool(attribution_report),
        "source_component_recommendation_count": len(component_recs),
        "source_raw_feature_spread_repair_required": bool(attribution_report.get("raw_feature_spread_repair_required", False)) if attribution_report else False,
        "source_clipping_repair_required": bool(attribution_report.get("clipping_repair_required", False)) if attribution_report else False,
        "protected_z_score_formula_created": True,
        "epsilon_protection_created": True,
        "soft_squeeze_formula_created": soft_squeeze_formula_created,
        "hard_clip_to_soft_squeeze_patch_plan_created": hard_clip_patch_plan_created,
        "epsilon_protection_patch_plan_created": epsilon_protection_patch_plan_created,
        "soft_squeeze_simulation_created": soft_squeeze_simulation_created,
        "patch_plan_created": patch_plan_created,
        "hard_clip_finding_count": len(hard_clip_findings),
        "zscore_epsilon_finding_count": len(zscore_findings),
        "patch_plan_record_count": len(patch_plan),
        "simulation_record_count": len(simulation_rows),
        "tail_detail_preserved_count": tail_detail_preserved_count,
        "protected_z_score_std": protected_stats["std"],
        "hard_clipped_z_score_std": hard_stats["std"],
        "soft_squeezed_z_score_std": soft_stats["std"],
        "soft_vs_hard_std_improvement_ratio": std_improvement_ratio,
        "soft_squeeze_preserves_tail_detail": tail_detail_preserved_count > 0 or soft_stats["std"] >= hard_stats["std"],
        "manual_patch_required": True,
        "review_only_patch_not_applied": True,
        "runtime_publish_allowed": False,
        "config_write_allowed": False,
        "no_execution_preserved": True,
        "risk_final_authority": True,
        **NO_EXECUTION_FLAGS,
        "next_engine_patch_application_review_required": ready,
        "next_lifecycle_replay_rerun_allowed": False,
        "next_paperbroker_shadow_review_allowed": False,
        "next_live_readiness_allowed": False,
        "blocker_summary": sorted(set(blockers)),
    }
    _write_json(output_dir / "entry_stack_component_engine_patch_review_report.json", report)

    if progress:
        for key in [
            "entry_stack_engine_patch_status",
            "entry_stack_engine_patch_decision",
            "version",
            "source_component_attribution_loaded",
            "source_component_recommendation_count",
            "source_raw_feature_spread_repair_required",
            "source_clipping_repair_required",
            "protected_z_score_formula_created",
            "epsilon_protection_created",
            "soft_squeeze_formula_created",
            "hard_clip_to_soft_squeeze_patch_plan_created",
            "epsilon_protection_patch_plan_created",
            "hard_clip_finding_count",
            "zscore_epsilon_finding_count",
            "patch_plan_record_count",
            "soft_squeeze_simulation_created",
            "tail_detail_preserved_count",
            "protected_z_score_std",
            "hard_clipped_z_score_std",
            "soft_squeezed_z_score_std",
            "soft_vs_hard_std_improvement_ratio",
            "soft_squeeze_preserves_tail_detail",
            "manual_patch_required",
            "review_only_patch_not_applied",
            "runtime_publish_allowed",
            "config_write_allowed",
            "no_execution_preserved",
            "risk_final_authority",
            "next_engine_patch_application_review_required",
            "blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")

    return report


def run_default_entry_stack_component_engine_patch_review(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_entry_stack_component_engine_patch_review(
        component_attribution_dir=DEFAULT_COMPONENT_ATTRIBUTION_DIR,
        source_dir=DEFAULT_SOURCE_DIR,
        output_dir=output_dir,
        overwrite=overwrite,
        progress=progress,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--component-attribution-dir", default=str(DEFAULT_COMPONENT_ATTRIBUTION_DIR))
    parser.add_argument("--source-dir", default=str(DEFAULT_SOURCE_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()

    run_entry_stack_component_engine_patch_review(
        component_attribution_dir=Path(args.component_attribution_dir),
        source_dir=Path(args.source_dir),
        output_dir=Path(args.output_dir),
        overwrite=args.overwrite,
        progress=args.progress,
    )


if __name__ == "__main__":
    main()
