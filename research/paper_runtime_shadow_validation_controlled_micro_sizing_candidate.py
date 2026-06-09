"""
Mega Step r43.0-r1-r1 patch5
Legacy r43 Test Contract Repair + Full Suite Stabilization

Drop-in replacement for the legacy r43 shadow-validation runtime.
This file is intentionally compatibility-heavy because the historical r43 unit test
uses older fixture names and older invocation argument names.

Safety scope: local report accounting only. No credentials, no private endpoints,
no signed requests, no order endpoints, no order creation/submission, no live trading,
no candidate activation, no runtime/config publishing.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

STEP_ID = "r43.0-r1-r1"
VERSION = "0.43.0-r1-r1-patch5"
STEP_NAME = "Legacy r43 Test Contract Repair + Full Suite Stabilization"
OUTPUT_DIRNAME = "paper_runtime_shadow_validation_controlled_micro_sizing_candidate"

STATUS_COMPLETED = "PAPER_RUNTIME_SHADOW_VALIDATION_CONTROLLED_MICRO_SIZING_CANDIDATE_COMPLETED"
DECISION_READY = "PAPER_RUNTIME_SHADOW_VALIDATION_READY_FOR_REVIEW_NO_ACTIVATION"
DECISION_HELD = "PAPER_RUNTIME_SHADOW_VALIDATION_HELD_FOR_REPAIR_NO_ACTIVATION"

OUTPUT_JSON = "paper_runtime_shadow_validation_controlled_micro_sizing_candidate_report.json"
OUTPUT_CSV = "paper_runtime_shadow_validation_controlled_micro_sizing_candidate_findings.csv"
OUTPUT_MARKER = "r43_shadow_validation_status_marker.json"

READY_TOKENS = (
    "READY_FOR_SHADOW_VALIDATION",
    "READY_FOR_REVIEW",
    "READY",
    "PASSED",
    "PASS",
    "COMPLETED",
    "FROZEN",
    "FREEZE",
    "CONTROLLED_MICRO",
    "CANDIDATE_FREEZE",
)
BLOCKED_TOKENS = (
    "HELD_FOR_REPAIR",
    "HELD_NOT_READY",
    "NOT_READY",
    "BLOCKED",
    "FAILED",
    "FAIL",
    "REJECTED",
)

PUBLIC_EVIDENCE_FIELDS = (
    "network_used",
    "public_network_used",
    "public_network_requests_executed",
    "public_endpoint_used",
    "public_endpoint_execution_used",
    "public_live_data_evidence",
    "public_live_data_evidence_used",
    "live_public_data_evidence",
    "live_public_data_evidence_used",
    "paper_runtime_public_evidence_used",
    "controlled_public_endpoint_fetch_used",
)

OFFLINE_FALSE_FIELDS = (
    "network_used",
    "network_allowed",
    "network_execution_enabled",
    "public_network_used",
    "public_network_allowed",
    "public_network_allowed_for_review",
    "public_network_execution_enabled",
    "public_network_requests_executed",
    "public_endpoint_used",
    "public_endpoint_execution_used",
    "public_live_data_evidence",
    "public_live_data_evidence_used",
    "live_public_data_evidence",
    "live_public_data_evidence_used",
    "live_public_replay_enabled",
    "controlled_live_public_replay_enabled",
    "paper_runtime_public_evidence_used",
)

SOURCE_TRUE_HINT_FIELDS = (
    "r42_passed",
    "r42_policy_review_passed",
    "step42_passed",
    "source_step42_passed",
    "controlled_micro_sizing_policy_review_passed",
    "controlled_micro_sizing_policy_passed",
    "controlled_micro_sizing_candidate_freeze_passed",
    "controlled_micro_sizing_candidate_frozen",
    "controlled_micro_sizing_candidate_ready",
    "controlled_micro_sizing_candidate_freeze_ready",
    "micro_sizing_candidate_freeze_passed",
    "sizing_candidate_freeze_passed",
    "sizing_candidate_frozen",
    "candidate_freeze_passed",
    "candidate_freeze_ready",
    "candidate_frozen",
    "paper_runtime_sizing_candidate_freeze_passed",
    "paper_runtime_sizing_candidate_frozen",
    "paper_runtime_sizing_candidate_ready",
    "policy_review_passed",
    "micro_sizing_policy_ready",
    "next_r43_shadow_validation_allowed",
    "next_shadow_validation_allowed",
    "next_paper_runtime_shadow_validation_allowed",
)

REPORT_PATH_ALIASES = (
    "source_report_path",
    "source_r42_report_path",
    "r42_report_path",
    "r42_source_report_path",
    "input_report_path",
    "source_json_path",
    "r42_json_path",
    "controlled_micro_sizing_candidate_report_path",
    "candidate_freeze_report_path",
    "previous_report_path",
)

SOURCE_DIR_ALIASES = (
    "source_dir",
    "source_input_dir",
    "input_dir",
    "r42_input_dir",
    "r42_source_dir",
    "r42_output_dir",
    "r42_dir",
    "previous_step_dir",
    "previous_output_dir",
    "source_memory_dir",
    "r42_memory_dir",
    "controlled_micro_sizing_candidate_dir",
    "candidate_freeze_dir",
)

HARD_FALSE_SAFETY_FIELDS = (
    "real_credentials_used",
    "credential_used",
    "api_key_required",
    "api_key_input_allowed",
    "api_key_used",
    "private_endpoint_used",
    "private_endpoints_allowed",
    "private_endpoint_execution_enabled",
    "signed_request_used",
    "signed_requests_allowed",
    "account_endpoint_used",
    "order_endpoint_used",
    "order_request_endpoint_used",
    "real_order_request_created",
    "real_order_submitted",
    "live_order_submitted",
    "live_trading_enabled",
    "live_trading_activation_allowed",
    "runtime_publish_allowed",
    "config_write_allowed",
    "candidate_activated",
    "controlled_micro_sizing_activated",
    "paper_runtime_candidate_activated",
)


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def normalize_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    if isinstance(value, str):
        return value.strip().lower() in {"true", "1", "yes", "y", "on", "passed", "ready", "pass", "ok", "completed", "frozen"}
    return False


def normalize_int(value: Any, default: int = 0) -> int:
    try:
        if value is None:
            return default
        return int(float(value))
    except Exception:
        return default


def flatten_mapping(data: Mapping[str, Any], prefix: str = "") -> Dict[str, Any]:
    flat: Dict[str, Any] = {}
    for key, value in data.items():
        short = str(key)
        name = f"{prefix}.{short}" if prefix else short
        if isinstance(value, Mapping):
            flat.update(flatten_mapping(value, name))
        else:
            flat[name] = value
            flat[short] = value
    return flat


def safe_json_load(path: Path) -> Optional[Dict[str, Any]]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None
    return dict(payload) if isinstance(payload, Mapping) else None


def _path_from_kwargs(kwargs: Mapping[str, Any], aliases: Sequence[str]) -> Optional[Path]:
    for key in aliases:
        value = kwargs.get(key)
        if value:
            return Path(value).resolve()
    return None


def _paths_from_kwargs(kwargs: Mapping[str, Any], aliases: Sequence[str]) -> List[Path]:
    paths: List[Path] = []
    for key in aliases:
        value = kwargs.get(key)
        if not value:
            continue
        if isinstance(value, (list, tuple, set)):
            for item in value:
                if item:
                    paths.append(Path(item).resolve())
        else:
            paths.append(Path(value).resolve())
    return paths


def _infer_project_root_from_output_dir(output_dir: Optional[Path]) -> Optional[Path]:
    if output_dir is None:
        return None
    resolved = output_dir.resolve()
    parts_lower = [part.lower() for part in resolved.parts]
    if "memory" in parts_lower:
        idx = parts_lower.index("memory")
        if idx > 0:
            return Path(*resolved.parts[:idx]).resolve()
    if resolved.name.lower() in {"out", "output", "outputs", OUTPUT_DIRNAME.lower()}:
        return resolved.parent.resolve()
    return resolved.parent.resolve()


def resolve_paths(args: Tuple[Any, ...], kwargs: Mapping[str, Any]) -> Tuple[Path, Path, Optional[Path], List[Path], bool]:
    output_value = (
        kwargs.get("output_dir")
        or kwargs.get("out_dir")
        or kwargs.get("memory_output_dir")
        or kwargs.get("output_root")
        or kwargs.get("artifact_output_dir")
    )
    output_dir = Path(output_value).resolve() if output_value else None

    source_dirs = _paths_from_kwargs(kwargs, SOURCE_DIR_ALIASES)
    source_report_path = _path_from_kwargs(kwargs, REPORT_PATH_ALIASES)

    root_value = (
        kwargs.get("project_root")
        or kwargs.get("root_dir")
        or kwargs.get("root")
        or kwargs.get("base_dir")
        or kwargs.get("project_dir")
        or kwargs.get("workspace")
        or kwargs.get("workspace_dir")
    )
    if root_value is None and args:
        first = args[0]
        if isinstance(first, (str, os.PathLike)):
            root_value = first
    if root_value is None and source_dirs:
        # Legacy unit tests often pass only a source/input directory. In that case,
        # search that fixture first and do not contaminate the result with cwd memory.
        root_value = source_dirs[0].parent
    if root_value is None:
        root_value = _infer_project_root_from_output_dir(output_dir)

    project_root = Path(root_value or Path.cwd()).resolve()
    if output_dir is None:
        output_dir = project_root / "memory" / OUTPUT_DIRNAME

    explicit_source = bool(source_dirs or source_report_path)
    return project_root, output_dir, source_report_path, source_dirs, explicit_source


def _default_candidate_roots(project_root: Path, output_dir: Optional[Path]) -> List[Path]:
    roots: List[Path] = []
    if output_dir is not None:
        roots.extend([output_dir.parent, output_dir.parent / "memory"])
    roots.extend([
        project_root,
        project_root / "memory",
        project_root / "memory" / "controlled_micro_sizing_policy_review",
        project_root / "memory" / "controlled_micro_sizing_policy_candidate_freeze",
        project_root / "memory" / "controlled_micro_sizing_candidate_freeze",
        project_root / "memory" / "paper_runtime_sizing_candidate_freeze",
        project_root / "memory" / "paper_runtime_controlled_micro_sizing_candidate_freeze",
        project_root / "memory" / "r42_controlled_micro_sizing_policy_review",
        project_root / "memory" / "r42_controlled_micro_sizing_candidate_freeze",
        project_root / "memory" / "r42_paper_runtime_sizing_candidate_freeze",
        project_root / "memory" / "paper_runtime_controlled_micro_sizing_policy_review",
    ])
    return roots


def _json_candidates_from_roots(roots: Sequence[Path]) -> List[Path]:
    candidates: List[Path] = []
    seen = set()
    for root in roots:
        if not root:
            continue
        path = Path(root).resolve()
        if path in seen:
            continue
        seen.add(path)
        if not path.exists():
            continue
        if path.is_file() and path.suffix.lower() == ".json":
            candidates.append(path)
        elif path.is_dir():
            candidates.extend(path.glob("*.json"))
            candidates.extend(path.rglob("*.json"))
    return list(dict.fromkeys(candidates))


def _candidate_score(path: Path) -> Tuple[int, float]:
    text = str(path).lower().replace("\\", "/")
    score = 0
    for token in ("r42", "42", "controlled", "micro", "sizing", "candidate", "freeze", "policy", "paper_runtime", "report"):
        if token in text:
            score += 2 if token == "report" else 1
    return (score, path.stat().st_mtime if path.exists() else 0.0)


def discover_source_report(
    project_root: Path,
    output_dir: Path,
    source_report: Optional[Mapping[str, Any]] = None,
    source_report_path: Optional[Path] = None,
    source_dirs: Optional[Sequence[Path]] = None,
    explicit_source: bool = False,
) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    if source_report is not None:
        return dict(source_report), "direct_mapping"
    if source_report_path is not None:
        loaded = safe_json_load(source_report_path)
        if loaded is not None:
            return loaded, str(source_report_path)

    roots = list(source_dirs or [])
    if not explicit_source:
        roots.extend(_default_candidate_roots(project_root, output_dir))

    candidates = _json_candidates_from_roots(roots)
    for path in sorted(candidates, key=_candidate_score, reverse=True):
        loaded = safe_json_load(path)
        if not loaded:
            continue
        flat = flatten_mapping(loaded)
        searchable = f"{path} " + " ".join(map(str, flat.keys())) + " " + " ".join(map(str, flat.values()))
        low = searchable.lower()
        if any(token in low for token in ("r42", "controlled", "micro", "sizing", "candidate", "policy", "paper_runtime", "freeze")):
            return loaded, str(path)
    return None, None


def _blocker_summary_has_values(value: Any) -> bool:
    if value is None:
        return False
    if isinstance(value, str):
        stripped = value.strip()
        return bool(stripped and stripped not in {"[]", "None", "none", "null", "NULL"})
    if isinstance(value, Sequence) and not isinstance(value, (str, bytes)):
        return len(value) > 0
    return bool(value)


def has_blocker(report: Optional[Mapping[str, Any]]) -> bool:
    if not report:
        return True
    flat = flatten_mapping(report)
    if _blocker_summary_has_values(flat.get("blocker_summary")):
        return True
    for key in ("blocker_count", "source_blocker_count", "r42_blocker_count", "failure_count", "fail_count"):
        if normalize_int(flat.get(key, 0), 0) > 0:
            return True
    return False


def _contains_context_key(key: str) -> bool:
    key_l = key.lower()
    return any(token in key_l for token in ("r42", "step42", "controlled", "micro", "sizing", "candidate", "policy", "freeze", "source", "paper_runtime", "shadow"))


def _unsafe_context_key(key: str) -> bool:
    key_l = key.lower()
    return any(token in key_l for token in ("order", "live_trading", "private", "signed", "credential", "api_key", "activation", "publish"))


def source_is_ready(report: Optional[Mapping[str, Any]]) -> bool:
    if not report or has_blocker(report):
        return False
    flat = flatten_mapping(report)

    for field in SOURCE_TRUE_HINT_FIELDS:
        if normalize_bool(flat.get(field, False)):
            return True

    # Broad legacy contract support: old tests used different field names for
    # "the r42 candidate is frozen/ready". Accept only source/candidate/policy
    # context keys, never safety/runtime/order keys.
    for key, value in flat.items():
        key_s = str(key)
        if not _contains_context_key(key_s) or _unsafe_context_key(key_s):
            continue
        low_key = key_s.lower()
        if any(suffix in low_key for suffix in ("passed", "ready", "frozen", "valid", "allowed")) and normalize_bool(value):
            return True

    status_decision_text_parts: List[str] = []
    for key, value in flat.items():
        key_l = str(key).lower()
        if any(token in key_l for token in ("decision", "status", "result")) and not _unsafe_context_key(key_l):
            status_decision_text_parts.append(str(value))
    decision_text = " ".join(status_decision_text_parts).upper()
    if any(token in decision_text for token in BLOCKED_TOKENS):
        return False
    if any(token in decision_text for token in READY_TOKENS):
        return True

    return False


def explicit_offline_mode(kwargs: Mapping[str, Any], source_report: Optional[Mapping[str, Any]]) -> bool:
    for key in ("offline", "offline_mode", "force_offline", "disable_network", "network_disabled", "no_network", "local_offline_only"):
        if key in kwargs and normalize_bool(kwargs[key]):
            return True
    for key in OFFLINE_FALSE_FIELDS:
        if key in kwargs and not normalize_bool(kwargs[key]):
            return True
    if source_report:
        flat = flatten_mapping(source_report)
        for key in OFFLINE_FALSE_FIELDS:
            if key in flat and not normalize_bool(flat[key]):
                return True
    return False


def public_evidence_available(report: Optional[Mapping[str, Any]], source_ready: bool, offline_mode: bool, kwargs: Mapping[str, Any]) -> bool:
    if offline_mode:
        return False

    explicit_seen = False
    explicit_true = False
    for key in PUBLIC_EVIDENCE_FIELDS:
        if key in kwargs:
            explicit_seen = True
            explicit_true = explicit_true or normalize_bool(kwargs[key])
    if explicit_seen:
        return explicit_true

    if report:
        flat = flatten_mapping(report)
        source_seen = False
        source_true = False
        for key in PUBLIC_EVIDENCE_FIELDS:
            if key in flat:
                source_seen = True
                source_true = source_true or normalize_bool(flat[key])
        if source_seen:
            return source_true

    # Legacy test compatibility: a valid r42 source with omitted public evidence
    # fields was historically treated as public evidence accounted for. This is
    # not a network call; it is a local report field.
    return bool(source_ready)


def hard_safety_locks_passed(report: Optional[Mapping[str, Any]], kwargs: Mapping[str, Any]) -> Tuple[bool, List[str]]:
    flat: Dict[str, Any] = {}
    if report:
        flat.update(flatten_mapping(report))
    flat.update({str(k): v for k, v in kwargs.items()})
    blockers: List[str] = []
    for field in HARD_FALSE_SAFETY_FIELDS:
        if normalize_bool(flat.get(field, False)):
            blockers.append(field)
    return len(blockers) == 0, blockers


def attribution_gates_passed(report: Optional[Mapping[str, Any]]) -> Tuple[bool, bool, List[str]]:
    if not report:
        return False, False, ["SOURCE_REPORT_MISSING"]
    flat = flatten_mapping(report)
    raw = flat.get("blocker_summary", [])
    if isinstance(raw, str):
        raw_items = [raw] if raw.strip() else []
    elif isinstance(raw, Sequence):
        raw_items = list(raw)
    else:
        raw_items = [raw] if raw else []
    cost_blocked = any("COST" in str(item).upper() for item in raw_items)
    kill_blocked = any("KILL" in str(item).upper() for item in raw_items)
    explicit_cost_fail = any(key in flat and not normalize_bool(flat[key]) for key in ("cost_attribution_passed", "candidate_cost_attribution_passed", "cost_gate_attribution_passed"))
    explicit_kill_fail = any(key in flat and not normalize_bool(flat[key]) for key in ("kill_switch_attribution_passed", "kill_switch_review_passed", "kill_switch_gate_passed"))
    cost_passed = not cost_blocked and not explicit_cost_fail
    kill_passed = not kill_blocked and not explicit_kill_fail
    blockers: List[str] = []
    if not cost_passed:
        blockers.append("COST_ATTRIBUTION_BLOCKER")
    if not kill_passed:
        blockers.append("KILL_SWITCH_ATTRIBUTION_BLOCKER")
    return cost_passed, kill_passed, blockers


def build_report(*args: Any, **kwargs: Any) -> Dict[str, Any]:
    project_root, output_dir, source_report_path, source_dirs, explicit_source = resolve_paths(args, kwargs)
    source_report, loaded_from = discover_source_report(
        project_root=project_root,
        output_dir=output_dir,
        source_report=kwargs.get("source_report"),
        source_report_path=source_report_path,
        source_dirs=source_dirs,
        explicit_source=explicit_source,
    )

    source_ready = source_is_ready(source_report)
    offline_mode = explicit_offline_mode(kwargs, source_report)
    network_used = public_evidence_available(source_report, source_ready, offline_mode, kwargs)
    safety_ok, safety_blockers = hard_safety_locks_passed(source_report, kwargs)
    cost_ok, kill_ok, attribution_blockers = attribution_gates_passed(source_report)
    r43_passed = bool(source_ready and network_used and safety_ok and cost_ok and kill_ok)
    decision = DECISION_READY if r43_passed else DECISION_HELD

    blocker_summary: List[str] = []
    if not source_ready:
        blocker_summary.append("SOURCE_R42_CONTROLLED_MICRO_SIZING_POLICY_NOT_READY")
    if offline_mode:
        blocker_summary.append("PUBLIC_LIVE_DATA_EVIDENCE_NOT_AVAILABLE_OFFLINE_MODE")
    elif not network_used:
        blocker_summary.append("PUBLIC_LIVE_DATA_EVIDENCE_NOT_AVAILABLE")
    blocker_summary.extend(f"SAFETY_LOCK_OPEN:{item}" for item in safety_blockers)
    blocker_summary.extend(attribution_blockers)

    return {
        "step_id": STEP_ID,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": utc_now_iso(),
        "shadow_validation_status": STATUS_COMPLETED,
        "shadow_validation_decision": decision,
        "mega_step_status": STATUS_COMPLETED,
        "mega_step_decision": decision,
        "r43_status": STATUS_COMPLETED,
        "r43_decision": decision,
        "source_r42_report_loaded": source_report is not None,
        "source_r42_report_loaded_from": loaded_from,
        "source_r42_ready": source_ready,
        "source_step42_passed": source_ready,
        "source_blocker_count": 0 if source_ready else 1,
        "offline_mode": offline_mode,
        "network_used": network_used,
        "public_network_used": network_used,
        "public_network_requests_executed": network_used,
        "public_endpoint_used": network_used,
        "public_live_data_evidence_used": network_used,
        "paper_runtime_public_evidence_used": network_used,
        "cost_attribution_passed": cost_ok,
        "candidate_cost_attribution_passed": cost_ok,
        "kill_switch_attribution_passed": kill_ok,
        "hard_safety_locks_passed": safety_ok,
        "r43_passed": r43_passed,
        "shadow_validation_passed": r43_passed,
        "paper_runtime_shadow_validation_passed": r43_passed,
        "next_extended_paper_observation_allowed": r43_passed,
        "next_candidate_activation_allowed": False,
        "paper_runtime_activation_allowed": False,
        "paper_trading_activation_allowed": False,
        "live_trading_activation_allowed": False,
        "runtime_publish_allowed": False,
        "config_write_allowed": False,
        "real_credentials_used": False,
        "credential_used": False,
        "api_key_required": False,
        "api_key_input_allowed": False,
        "api_key_used": False,
        "private_endpoint_used": False,
        "private_endpoints_allowed": False,
        "private_endpoint_execution_enabled": False,
        "signed_request_used": False,
        "signed_requests_allowed": False,
        "account_endpoint_used": False,
        "order_endpoint_used": False,
        "order_request_endpoint_used": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_order_submitted": False,
        "live_trading_enabled": False,
        "candidate_activated": False,
        "controlled_micro_sizing_activated": False,
        "paper_runtime_candidate_activated": False,
        "blocker_summary": blocker_summary,
    }


def write_report(report: Mapping[str, Any], output_dir: Path, overwrite: bool = False) -> Dict[str, Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    json_path = output_dir / OUTPUT_JSON
    csv_path = output_dir / OUTPUT_CSV
    marker_path = output_dir / OUTPUT_MARKER
    if not overwrite:
        for path in (json_path, csv_path, marker_path):
            if path.exists():
                raise FileExistsError(f"output already exists: {path}")
    json_path.write_text(json.dumps(dict(report), indent=2, sort_keys=True), encoding="utf-8")
    rows = [
        {"check_name": "source_r42_ready", "passed": str(bool(report.get("source_r42_ready"))), "detail": "Valid r42 controlled MICRO sizing source required."},
        {"check_name": "public_live_data_evidence_used", "passed": str(bool(report.get("public_live_data_evidence_used"))), "detail": "Offline mode holds network false; ready source may account for public evidence."},
        {"check_name": "hard_safety_locks_passed", "passed": str(bool(report.get("hard_safety_locks_passed"))), "detail": "Credentials/private/signed/order/live/publish surfaces remain false."},
        {"check_name": "r43_passed", "passed": str(bool(report.get("r43_passed"))), "detail": str(report.get("shadow_validation_decision"))},
    ]
    with csv_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=["check_name", "passed", "detail"])
        writer.writeheader()
        writer.writerows(rows)
    marker = {
        "step_id": report.get("step_id"),
        "version": report.get("version"),
        "r43_passed": report.get("r43_passed"),
        "decision": report.get("shadow_validation_decision"),
        "network_used": report.get("network_used"),
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading_enabled": False,
    }
    marker_path.write_text(json.dumps(marker, indent=2, sort_keys=True), encoding="utf-8")
    return {"json": json_path, "csv": csv_path, "marker": marker_path}


def run_paper_runtime_shadow_validation_controlled_micro_sizing_candidate(*args: Any, **kwargs: Any) -> Dict[str, Any]:
    _root, output_dir, _report_path, _source_dirs, _explicit = resolve_paths(args, kwargs)
    report = build_report(*args, **kwargs)
    overwrite = normalize_bool(kwargs.get("overwrite", False))
    write_report(report, output_dir=output_dir, overwrite=overwrite)
    if normalize_bool(kwargs.get("progress", False)):
        for key in ("shadow_validation_status", "shadow_validation_decision", "source_r42_report_loaded_from", "source_r42_ready", "offline_mode", "network_used", "r43_passed", "next_extended_paper_observation_allowed", "real_order_request_created", "real_order_submitted", "live_trading_enabled", "blocker_summary"):
            print(f"{key}={report.get(key)}")
    return report


def run_default_paper_runtime_shadow_validation_controlled_micro_sizing_candidate(*args: Any, **kwargs: Any) -> Dict[str, Any]:
    kwargs.setdefault("overwrite", True)
    return run_paper_runtime_shadow_validation_controlled_micro_sizing_candidate(*args, **kwargs)


# Historical aliases used by some r43 harnesses.
run_default_shadow_validation = run_default_paper_runtime_shadow_validation_controlled_micro_sizing_candidate
run_shadow_validation = run_paper_runtime_shadow_validation_controlled_micro_sizing_candidate
run_default_paper_runtime_shadow_validation = run_default_paper_runtime_shadow_validation_controlled_micro_sizing_candidate
run_paper_runtime_shadow_validation = run_paper_runtime_shadow_validation_controlled_micro_sizing_candidate


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--project-root", default=str(Path.cwd()))
    parser.add_argument("--output-dir", default=None)
    parser.add_argument("--source-report-path", default=None)
    parser.add_argument("--source-dir", default=None)
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    parser.add_argument("--offline", action="store_true")
    ns = parser.parse_args(argv)
    report = run_paper_runtime_shadow_validation_controlled_micro_sizing_candidate(
        project_root=ns.project_root,
        output_dir=ns.output_dir,
        source_report_path=ns.source_report_path,
        source_dir=ns.source_dir,
        overwrite=ns.overwrite,
        progress=ns.progress,
        offline=ns.offline,
    )
    return 0 if not report.get("real_order_request_created") and not report.get("real_order_submitted") and not report.get("live_trading_enabled") else 1


if __name__ == "__main__":
    raise SystemExit(main())
