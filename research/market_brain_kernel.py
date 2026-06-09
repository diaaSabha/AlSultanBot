"""r48.0 Market Brain Kernel skeleton and source-of-truth scanner.

This module is not an entry strategy.  It creates a central contract layer that
later r48 steps will extend one layer at a time.  The scanner marks older
step-driven artifacts as archived context and publishes a concise source-of-
truth report without deleting any project files.
"""
from __future__ import annotations

import argparse
import csv
import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping

from research.market_brain_constants import (
    MARKET_BRAIN_MODULES,
    R48_FOUNDATION_BLOCKED_DECISION,
    R48_FOUNDATION_ONLY_DECISION,
    R48_STEP_NAME,
    R48_VERSION,
    REJECTED_LEGACY_ENTRY_FILTER_ID,
    SUPPORTED_TIMEFRAMES,
)
from research.market_brain_contracts import BrainInput, BrainOutput, foundation_output


@dataclass(frozen=True)
class SourceOfTruthManifest:
    version: str
    step_name: str
    active_kernel_file: str
    contract_file: str
    constants_file: str
    allowed_timeframes: tuple[str, ...]
    active_modules: tuple[str, ...]
    archived_legacy_paths: tuple[str, ...]
    rejected_legacy_entry_filter_id: str
    public_data_only: bool = True
    runtime_activation_allowed: bool = False
    private_connectivity_allowed: bool = False
    order_submission_allowed: bool = False
    sizing_activation_allowed: bool = False

    def validate(self) -> None:
        required = [self.active_kernel_file, self.contract_file, self.constants_file]
        for rel in required:
            if not rel.endswith(".py"):
                raise ValueError(f"source-of-truth file must be a Python module: {rel}")
        if tuple(self.allowed_timeframes) != tuple(SUPPORTED_TIMEFRAMES):
            raise ValueError("allowed_timeframes must match r48.0 supported timeframes")
        if tuple(self.active_modules) != tuple(MARKET_BRAIN_MODULES):
            raise ValueError("active_modules must match the r48.0 module order")
        if not self.public_data_only:
            raise ValueError("r48.0 source-of-truth must remain public-data-only")
        if self.runtime_activation_allowed:
            raise ValueError("r48.0 cannot allow runtime activation")
        if self.private_connectivity_allowed:
            raise ValueError("r48.0 cannot allow private connectivity")
        if self.order_submission_allowed:
            raise ValueError("r48.0 cannot allow order submission")
        if self.sizing_activation_allowed:
            raise ValueError("r48.0 cannot allow sizing activation")


def default_manifest() -> SourceOfTruthManifest:
    manifest = SourceOfTruthManifest(
        version=R48_VERSION,
        step_name=R48_STEP_NAME,
        active_kernel_file="research/market_brain_kernel.py",
        contract_file="research/market_brain_contracts.py",
        constants_file="research/market_brain_constants.py",
        allowed_timeframes=tuple(SUPPORTED_TIMEFRAMES),
        active_modules=tuple(MARKET_BRAIN_MODULES),
        archived_legacy_paths=(
            "data/walk_forward_hardening_oos_stability_gate.py",
            "data/candidate_shadow_replay_validation.py",
            "data/edge_exit_candidate_hardening_shadow_replay_eligibility.py",
            "data/edge_exit_kelly_half_kelly_candidate_review.py",
        ),
        rejected_legacy_entry_filter_id=REJECTED_LEGACY_ENTRY_FILTER_ID,
    )
    manifest.validate()
    return manifest


class MarketBrainKernel:
    """Foundation-only kernel.

    Later r48 steps will inject actual regime, drift, entry, probability, and
    shadow-learning components.  r48.0 deliberately returns a foundation-only
    output so the project has a single, testable contract before logic is added.
    """

    def __init__(self, manifest: SourceOfTruthManifest | None = None) -> None:
        self.manifest = manifest or default_manifest()
        self.manifest.validate()

    def evaluate(self, brain_input: BrainInput) -> BrainOutput:
        brain_input.validate()
        return foundation_output(
            reason=(
                "r48.0 source-of-truth established; dynamic regime, drift, MTF, "
                "probability, and shadow-learning modules are intentionally pending"
            )
        )

    def describe_pipeline(self) -> Dict[str, Any]:
        return {
            "version": self.manifest.version,
            "step_name": self.manifest.step_name,
            "active_kernel_file": self.manifest.active_kernel_file,
            "module_order": list(self.manifest.active_modules),
            "allowed_timeframes": list(self.manifest.allowed_timeframes),
            "foundation_only": True,
        }


@dataclass
class SourceScanResult:
    required_file_count: int = 0
    required_file_missing_count: int = 0
    missing_required_files: List[str] = field(default_factory=list)
    archived_path_count: int = 0
    archived_path_present_count: int = 0
    archived_path_present: List[str] = field(default_factory=list)
    legacy_step_file_count: int = 0
    research_file_count: int = 0
    data_file_count: int = 0
    memory_directory_count: int = 0
    source_of_truth_passed: bool = False


def _iter_python_files(root: Path) -> Iterable[Path]:
    excluded = {".venv", "venv", "__pycache__", ".pytest_cache", "site-packages"}
    for path in root.rglob("*.py"):
        lowered = {part.lower() for part in path.parts}
        if lowered.intersection(excluded):
            continue
        yield path


def scan_source_of_truth(root: Path, manifest: SourceOfTruthManifest | None = None) -> SourceScanResult:
    manifest = manifest or default_manifest()
    manifest.validate()
    required = [manifest.active_kernel_file, manifest.contract_file, manifest.constants_file]
    missing = [rel for rel in required if not (root / rel).exists()]
    py_files = list(_iter_python_files(root))
    data_files = [p for p in py_files if p.relative_to(root).parts and p.relative_to(root).parts[0] == "data"]
    research_files = [p for p in py_files if p.relative_to(root).parts and p.relative_to(root).parts[0] == "research"]
    legacy_step_files = [
        p for p in data_files + research_files
        if any(token in p.name for token in ("r47", "r46", "walk_forward", "shadow_replay", "kelly", "hardening"))
    ]
    archived_present = [rel for rel in manifest.archived_legacy_paths if (root / rel).exists()]
    memory_dirs = [p for p in (root / "memory").glob("*") if p.is_dir()] if (root / "memory").exists() else []
    return SourceScanResult(
        required_file_count=len(required),
        required_file_missing_count=len(missing),
        missing_required_files=missing,
        archived_path_count=len(manifest.archived_legacy_paths),
        archived_path_present_count=len(archived_present),
        archived_path_present=archived_present,
        legacy_step_file_count=len(legacy_step_files),
        research_file_count=len(research_files),
        data_file_count=len(data_files),
        memory_directory_count=len(memory_dirs),
        source_of_truth_passed=(len(missing) == 0),
    )


def _write_json(path: Path, payload: Mapping[str, Any]) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def _write_csv(path: Path, rows: List[Mapping[str, Any]], fieldnames: List[str]) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def run_market_brain_kernel_source_of_truth(
    output_dir: Path,
    overwrite_output: bool = False,
    progress: bool = False,
    project_root: Path | None = None,
) -> Dict[str, Any]:
    project_root = project_root or Path(".")
    output_dir.mkdir(parents=True, exist_ok=True)
    report_path = output_dir / "r48_0_market_brain_kernel_report.json"
    manifest_path = output_dir / "r48_0_source_of_truth_manifest.json"
    module_path = output_dir / "r48_0_market_brain_module_order.csv"
    cleanup_path = output_dir / "r48_0_legacy_cleanup_map.csv"
    for path in (report_path, manifest_path, module_path, cleanup_path):
        if path.exists() and not overwrite_output:
            raise FileExistsError(f"Refusing to overwrite existing output without --overwrite-output: {path}")

    manifest = default_manifest()
    kernel = MarketBrainKernel(manifest)
    scan = scan_source_of_truth(project_root, manifest)
    sample_output = kernel.evaluate(BrainInput(symbol="BTCUSDT", timeframe="1h"))
    sample_output.validate()
    blockers: List[str] = []
    if not scan.source_of_truth_passed:
        blockers.append("MARKET_BRAIN_SOURCE_OF_TRUTH_REQUIRED_FILE_MISSING")

    report = {
        "r48_0_status": "MARKET_BRAIN_KERNEL_SOURCE_OF_TRUTH_COMPLETED",
        "r48_0_decision": R48_FOUNDATION_ONLY_DECISION if not blockers else R48_FOUNDATION_BLOCKED_DECISION,
        "version": R48_VERSION,
        "step_name": R48_STEP_NAME,
        "foundation_only": True,
        "strategy_logic_created": False,
        "xgboost_created": False,
        "online_learning_created": False,
        "sizing_created": False,
        "runtime_activation_allowed": False,
        "real_money_allowed": False,
        "live_trading_allowed": False,
        "private_connectivity_allowed": False,
        "order_submission_allowed": False,
        "source_of_truth_manifest_created": True,
        "market_brain_kernel_created": True,
        "market_brain_contracts_created": True,
        "market_brain_constants_created": True,
        "source_of_truth_scan_created": True,
        "source_of_truth_passed": scan.source_of_truth_passed,
        "required_file_missing_count": scan.required_file_missing_count,
        "legacy_step_file_count": scan.legacy_step_file_count,
        "archived_legacy_path_present_count": scan.archived_path_present_count,
        "memory_directory_count": scan.memory_directory_count,
        "next_dynamic_regime_classifier_allowed": not blockers,
        "next_feature_drift_detector_allowed": False,
        "next_adaptive_entry_allowed": False,
        "next_xgboost_probability_gate_allowed": False,
        "next_online_shadow_learning_allowed": False,
        "blocker_summary": blockers,
        "sample_output": asdict(sample_output),
    }
    _write_json(report_path, report)
    _write_json(manifest_path, asdict(manifest))
    _write_csv(
        module_path,
        [{"module_order": idx + 1, "module_name": name, "status": "CONTRACT_ONLY_PENDING_IMPLEMENTATION"} for idx, name in enumerate(manifest.active_modules)],
        ["module_order", "module_name", "status"],
    )
    _write_csv(
        cleanup_path,
        [{"path": path, "status": "ARCHIVED_CONTEXT_DO_NOT_EXTEND" if path in scan.archived_path_present else "ARCHIVED_REFERENCE_NOT_PRESENT"} for path in manifest.archived_legacy_paths],
        ["path", "status"],
    )
    if progress:
        for key in (
            "r48_0_status",
            "r48_0_decision",
            "version",
            "foundation_only",
            "source_of_truth_passed",
            "legacy_step_file_count",
            "next_dynamic_regime_classifier_allowed",
        ):
            print(f"{key}={report[key]}", flush=True)
        print(f"blocker_summary={report['blocker_summary']}", flush=True)
        print(f"output_dir={output_dir}", flush=True)
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Run r48.0 Market Brain Kernel source-of-truth smoke.")
    parser.add_argument("--output-dir", default="memory/market_brain_kernel_source_of_truth")
    parser.add_argument("--overwrite-output", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    run_market_brain_kernel_source_of_truth(Path(args.output_dir), overwrite_output=args.overwrite_output, progress=args.progress)


if __name__ == "__main__":
    main()
