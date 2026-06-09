"""r56.7 Paper Trading Portfolio Activation Review Only / Operator Approval Required.

This module reviews the r56.6 two-edge portfolio for paper-runtime readiness.
It does not start paper trading, does not load credentials, does not call network,
and does not create real or paper orders. It only creates review artifacts that an
operator can inspect before a separate explicit approval step.
"""
from __future__ import annotations

import argparse
import csv
import json
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

VERSION = "0.45.7.56-r56.7"
STEP_NAME = "Paper Trading Portfolio Activation Review Only / Operator Approval Required / No Auto-Start"

MEMORY_R56 = Path("memory/auto_edge_discovery_engine_r56")
SOURCE_R56_6_MANIFEST = MEMORY_R56 / "r56_6_portfolio_manifest.json"
SOURCE_R56_6_REPORT = MEMORY_R56 / "r56_6_report.json"
SOURCE_R56_6_EDGE_CATALOG = MEMORY_R56 / "r56_6_edge_catalog.csv"
SOURCE_R56_6_POLICY_DIR = MEMORY_R56 / "r56_6_edge_signal_policies"

OUTPUT_REPORT = MEMORY_R56 / "r56_7_paper_trading_portfolio_activation_review_report.json"
OUTPUT_EDGE_REVIEW = MEMORY_R56 / "r56_7_edge_activation_review.csv"
OUTPUT_OPERATOR_CHECKLIST = MEMORY_R56 / "r56_7_operator_approval_checklist.json"
OUTPUT_RUNTIME_CONTRACT_HELD = MEMORY_R56 / "r56_7_paper_runtime_contract_held.json"
OUTPUT_READINESS_MANIFEST = MEMORY_R56 / "r56_7_activation_readiness_manifest.json"
OUTPUT_ARTIFACT_MANIFEST = MEMORY_R56 / "r56_7_artifact_manifest.json"

REQUIRED_MONITORING_TIERS = {"STANDARD", "STRICT"}
MAX_REVIEW_PORTFOLIO_KELLY_FRACTION = 0.05
MAX_CONCURRENT_POSITIONS_REVIEW_LIMIT = 2
MIN_EDGE_COUNT = 1
EXPECTED_TWO_EDGE_PORTFOLIO_COUNT = 2

# These flags are intentionally hard-coded false for this review-only step.
SAFETY_FLAGS: Dict[str, bool] = {
    "network_used": False,
    "api_key_required": False,
    "api_key_loaded": False,
    "real_credentials_loaded": False,
    "private_endpoint_used": False,
    "signed_request_used": False,
    "order_endpoint_used": False,
    "paper_order_request_created": False,
    "real_order_request_created": False,
    "real_order_submitted": False,
    "paper_runtime_started": False,
    "paper_start_allowed": False,
    "paper_runtime_autostart_enabled": False,
    "live_trading": False,
    "live_trading_enabled": False,
    "runtime_publish_allowed": False,
    "config_write_allowed": False,
    "operator_approval_granted": False,
}


@dataclass(frozen=True)
class EdgeReview:
    edge_id: str
    source: str
    direction: str
    mechanism: str
    edge_origin: str
    monitoring_tier: str
    oos_win_rate: float
    oos_avg_net_r: float
    oos_profit_factor: Optional[float]
    oos_sample_count: int
    quarter_kelly_fraction: float
    signal_policy_found: bool
    activation_review_decision: str
    review_reason: str


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _read_json(path: Path) -> Dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise ValueError(f"JSON root must be object: {path}")
    return data


def _write_json(path: Path, payload: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, sort_keys=True)
        f.write("\n")


def _parse_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None or value == "":
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def _parse_int(value: Any, default: int = 0) -> int:
    try:
        if value is None or value == "":
            return default
        return int(float(value))
    except (TypeError, ValueError):
        return default


def _normalise_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"1", "true", "yes", "y"}


def _normalise_edge(raw: Dict[str, Any], index: int) -> Dict[str, Any]:
    edge_id = str(raw.get("edge_id") or raw.get("candidate_id") or f"EDGE_{index}").strip()
    source = str(raw.get("source") or raw.get("source_step") or raw.get("catalog_source") or "UNKNOWN")
    direction = str(raw.get("direction") or raw.get("signal_direction") or "UNKNOWN").upper()
    mechanism = str(raw.get("mechanism") or raw.get("mechanism_hint") or raw.get("family") or "UNKNOWN")
    origin = str(raw.get("edge_origin") or raw.get("origin") or raw.get("confidence_class") or "").upper()
    tier = str(raw.get("monitoring_tier") or raw.get("monitoring_level") or "").upper()

    if not origin:
        if source.startswith("r55") or "R55" in edge_id or "DOMAIN" in edge_id:
            origin = "DOMAIN_HYPOTHESIS"
        else:
            origin = "AUTOMATED_SEARCH_CONFIRMED"
    if not tier:
        tier = "STANDARD" if origin == "DOMAIN_HYPOTHESIS" else "STRICT"

    quarter_kelly = _parse_float(
        raw.get("quarter_kelly_fraction", raw.get("fractional_kelly_fraction", raw.get("portfolio_weight", 0.0)))
    )
    return {
        "edge_id": edge_id,
        "source": source,
        "direction": direction,
        "mechanism": mechanism,
        "edge_origin": origin,
        "monitoring_tier": tier,
        "oos_win_rate": _parse_float(raw.get("oos_win_rate"), 0.0),
        "oos_avg_net_r": _parse_float(raw.get("oos_avg_net_r", raw.get("oos_avg_r")), 0.0),
        "oos_profit_factor": None if raw.get("oos_profit_factor") in (None, "", "None") else _parse_float(raw.get("oos_profit_factor"), 0.0),
        "oos_sample_count": _parse_int(raw.get("oos_sample_count"), 0),
        "quarter_kelly_fraction": quarter_kelly,
        "raw": raw,
    }


def _load_edges_from_manifest(manifest: Dict[str, Any]) -> List[Dict[str, Any]]:
    raw_edges = manifest.get("edges") or manifest.get("portfolio_edges") or []
    if not isinstance(raw_edges, list):
        return []
    return [_normalise_edge(edge, idx + 1) for idx, edge in enumerate(raw_edges) if isinstance(edge, dict)]


def _load_edges_from_catalog(root: Path) -> List[Dict[str, Any]]:
    catalog_path = root / SOURCE_R56_6_EDGE_CATALOG
    if not catalog_path.exists():
        return []
    with catalog_path.open("r", encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    return [_normalise_edge(row, idx + 1) for idx, row in enumerate(rows)]


def _policy_files_by_edge_id(policy_dir: Path) -> Dict[str, Path]:
    if not policy_dir.exists():
        return {}
    files: Dict[str, Path] = {}
    for path in sorted(policy_dir.glob("*.json")):
        edge_id = path.stem.replace("edge_policy_", "").replace("signal_policy_", "")
        try:
            payload = _read_json(path)
            edge_id = str(payload.get("edge_id") or payload.get("candidate_id") or edge_id)
        except Exception:
            pass
        files[edge_id] = path
    return files


def _edge_policy_found(edge_id: str, policy_files: Dict[str, Path]) -> bool:
    if edge_id in policy_files:
        return True
    return any(edge_id in key or key in edge_id for key in policy_files)


def _review_edge(edge: Dict[str, Any], policy_files: Dict[str, Path]) -> EdgeReview:
    blockers: List[str] = []
    if edge["direction"] not in {"LONG", "SHORT"}:
        blockers.append("DIRECTION_INVALID")
    if edge["monitoring_tier"] not in REQUIRED_MONITORING_TIERS:
        blockers.append("MONITORING_TIER_INVALID")
    if edge["oos_win_rate"] <= 0.50:
        blockers.append("OOS_WIN_RATE_NOT_ABOVE_50")
    if edge["oos_sample_count"] <= 0:
        blockers.append("OOS_SAMPLE_COUNT_MISSING")
    signal_policy_found = _edge_policy_found(edge["edge_id"], policy_files)
    if not signal_policy_found:
        blockers.append("SIGNAL_POLICY_JSON_MISSING")

    decision = "READY_FOR_OPERATOR_REVIEW" if not blockers else "HELD_FOR_REPAIR"
    return EdgeReview(
        edge_id=edge["edge_id"],
        source=edge["source"],
        direction=edge["direction"],
        mechanism=edge["mechanism"],
        edge_origin=edge["edge_origin"],
        monitoring_tier=edge["monitoring_tier"],
        oos_win_rate=round(edge["oos_win_rate"], 8),
        oos_avg_net_r=round(edge["oos_avg_net_r"], 8),
        oos_profit_factor=edge["oos_profit_factor"],
        oos_sample_count=edge["oos_sample_count"],
        quarter_kelly_fraction=round(edge["quarter_kelly_fraction"], 8),
        signal_policy_found=signal_policy_found,
        activation_review_decision=decision,
        review_reason="OK" if not blockers else "|".join(blockers),
    )


def _write_edge_review_csv(root: Path, reviews: List[EdgeReview]) -> None:
    path = root / OUTPUT_EDGE_REVIEW
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = list(asdict(reviews[0]).keys()) if reviews else [
        "edge_id", "source", "direction", "mechanism", "edge_origin", "monitoring_tier",
        "oos_win_rate", "oos_avg_net_r", "oos_profit_factor", "oos_sample_count",
        "quarter_kelly_fraction", "signal_policy_found", "activation_review_decision", "review_reason",
    ]
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for review in reviews:
            writer.writerow(asdict(review))


def _build_operator_checklist(reviews: List[EdgeReview]) -> Dict[str, Any]:
    items = [
        {"item": "Confirm paper-only mode", "required": True, "operator_checked": False},
        {"item": "Confirm no real credentials are configured", "required": True, "operator_checked": False},
        {"item": "Confirm no private endpoints or signed requests", "required": True, "operator_checked": False},
        {"item": "Confirm max concurrent positions does not exceed review limit", "required": True, "operator_checked": False},
        {"item": "Confirm Edge #1 STANDARD monitoring and Edge #2 STRICT monitoring", "required": True, "operator_checked": False},
        {"item": "Confirm quarter-Kelly only and no runtime capital change", "required": True, "operator_checked": False},
        {"item": "Confirm emergency stop / manual halt procedure exists", "required": True, "operator_checked": False},
    ]
    return {
        "version": VERSION,
        "created_at_utc": _utc_now(),
        "operator_approval_required": True,
        "operator_approval_granted": False,
        "operator_approval_checklist_created": True,
        "operator_checklist_item_count": len(items),
        "ready_edge_count": sum(1 for r in reviews if r.activation_review_decision == "READY_FOR_OPERATOR_REVIEW"),
        "items": items,
    }


def _build_runtime_contract_held(manifest: Dict[str, Any], reviews: List[EdgeReview]) -> Dict[str, Any]:
    return {
        "version": VERSION,
        "created_at_utc": _utc_now(),
        "contract_status": "HELD_PENDING_EXPLICIT_OPERATOR_APPROVAL",
        "paper_runtime_contract_created": True,
        "paper_runtime_started": False,
        "paper_runtime_autostart_enabled": False,
        "paper_start_allowed": False,
        "operator_approval_required": True,
        "operator_approval_granted": False,
        "edge_count": len(reviews),
        "max_concurrent_positions": min(_parse_int(manifest.get("max_concurrent_positions"), MAX_CONCURRENT_POSITIONS_REVIEW_LIMIT), MAX_CONCURRENT_POSITIONS_REVIEW_LIMIT),
        "portfolio_kelly_fraction": _parse_float(manifest.get("portfolio_kelly_fraction"), 0.0),
        "max_review_portfolio_kelly_fraction": MAX_REVIEW_PORTFOLIO_KELLY_FRACTION,
        "allowed_runtime_mode": "PAPER_ONLY_AFTER_SEPARATE_OPERATOR_APPROVAL",
        "disallowed": [
            "REAL_CREDENTIALS",
            "PRIVATE_ENDPOINTS",
            "SIGNED_REQUESTS",
            "REAL_ORDERS",
            "LIVE_TRADING",
            "AUTO_START",
            "RUNTIME_PUBLISH",
        ],
    }


def _write_artifact_manifest(root: Path) -> None:
    artifacts = [
        OUTPUT_REPORT,
        OUTPUT_EDGE_REVIEW,
        OUTPUT_OPERATOR_CHECKLIST,
        OUTPUT_RUNTIME_CONTRACT_HELD,
        OUTPUT_READINESS_MANIFEST,
        OUTPUT_ARTIFACT_MANIFEST,
    ]
    payload = {
        "version": VERSION,
        "created_at_utc": _utc_now(),
        "artifact_count": len(artifacts),
        "artifacts": [str(path) for path in artifacts],
    }
    _write_json(root / OUTPUT_ARTIFACT_MANIFEST, payload)


def run_paper_trading_portfolio_activation_review(
    root: Path | str = Path("."),
    *,
    overwrite_output: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    root = Path(root)
    output_paths = [
        root / OUTPUT_REPORT,
        root / OUTPUT_EDGE_REVIEW,
        root / OUTPUT_OPERATOR_CHECKLIST,
        root / OUTPUT_RUNTIME_CONTRACT_HELD,
        root / OUTPUT_READINESS_MANIFEST,
        root / OUTPUT_ARTIFACT_MANIFEST,
    ]
    if not overwrite_output:
        existing = [str(path) for path in output_paths if path.exists()]
        if existing:
            raise FileExistsError("Output artifacts already exist; use --overwrite-output. Existing: " + ", ".join(existing))

    report: Dict[str, Any] = {
        "r56_7_status": "PAPER_TRADING_PORTFOLIO_ACTIVATION_REVIEW_HELD_FOR_REPAIR",
        "r56_7_decision": "PAPER_TRADING_PORTFOLIO_ACTIVATION_REVIEW_BLOCKED_NO_AUTO_START",
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_at_utc": _utc_now(),
        **SAFETY_FLAGS,
        "operator_approval_required": True,
        "operator_approval_checklist_created": False,
        "paper_runtime_contract_created": False,
        "source_r56_6_portfolio_manifest_loaded": False,
        "source_r56_6_report_loaded": False,
        "source_r56_6_passed": False,
        "source_edge_count": 0,
        "edge_activation_review_count": 0,
        "ready_for_operator_review_edge_count": 0,
        "standard_monitoring_edge_count": 0,
        "strict_monitoring_edge_count": 0,
        "signal_policy_json_count": 0,
        "portfolio_kelly_fraction": 0.0,
        "portfolio_kelly_within_review_limit": False,
        "max_concurrent_positions": 0,
        "activation_review_passed": False,
        "r56_7_passed": False,
        "next_step_allowed": "BLOCKED",
        "blocker_summary": [],
    }
    blockers: List[str] = []

    manifest_path = root / SOURCE_R56_6_MANIFEST
    if not manifest_path.exists():
        blockers.append("SOURCE_R56_6_PORTFOLIO_MANIFEST_MISSING")
        report["blocker_summary"] = blockers
        _write_json(root / OUTPUT_REPORT, report)
        _write_artifact_manifest(root)
        if progress:
            _print_report(report)
        return report

    manifest = _read_json(manifest_path)
    report["source_r56_6_portfolio_manifest_loaded"] = True

    report_path = root / SOURCE_R56_6_REPORT
    source_report: Dict[str, Any] = {}
    if report_path.exists():
        source_report = _read_json(report_path)
        report["source_r56_6_report_loaded"] = True
        report["source_r56_6_passed"] = _normalise_bool(source_report.get("r56_6_passed"))
    else:
        report["source_r56_6_passed"] = _normalise_bool(manifest.get("r56_6_passed", True))

    edges = _load_edges_from_manifest(manifest)
    if not edges:
        edges = _load_edges_from_catalog(root)
    report["source_edge_count"] = len(edges)

    if len(edges) < MIN_EDGE_COUNT:
        blockers.append("SOURCE_R56_6_EDGE_COUNT_BELOW_1")
    if len(edges) < EXPECTED_TWO_EDGE_PORTFOLIO_COUNT:
        blockers.append("TWO_EDGE_PORTFOLIO_NOT_CONFIRMED")

    policy_files = _policy_files_by_edge_id(root / SOURCE_R56_6_POLICY_DIR)
    report["signal_policy_json_count"] = len(policy_files)

    reviews = [_review_edge(edge, policy_files) for edge in edges]
    _write_edge_review_csv(root, reviews)

    standard_count = sum(1 for review in reviews if review.monitoring_tier == "STANDARD")
    strict_count = sum(1 for review in reviews if review.monitoring_tier == "STRICT")
    ready_count = sum(1 for review in reviews if review.activation_review_decision == "READY_FOR_OPERATOR_REVIEW")
    report["edge_activation_review_count"] = len(reviews)
    report["ready_for_operator_review_edge_count"] = ready_count
    report["standard_monitoring_edge_count"] = standard_count
    report["strict_monitoring_edge_count"] = strict_count

    for review in reviews:
        if review.activation_review_decision != "READY_FOR_OPERATOR_REVIEW":
            blockers.append(f"EDGE_REVIEW_BLOCKED:{review.edge_id}:{review.review_reason}")
    if standard_count < 1:
        blockers.append("STANDARD_MONITORING_EDGE_MISSING")
    if strict_count < 1:
        blockers.append("STRICT_MONITORING_EDGE_MISSING")

    portfolio_kelly = _parse_float(manifest.get("portfolio_kelly_fraction"), 0.0)
    report["portfolio_kelly_fraction"] = round(portfolio_kelly, 8)
    report["portfolio_kelly_within_review_limit"] = 0.0 <= portfolio_kelly <= MAX_REVIEW_PORTFOLIO_KELLY_FRACTION
    if not report["portfolio_kelly_within_review_limit"]:
        blockers.append("PORTFOLIO_KELLY_FRACTION_ABOVE_REVIEW_LIMIT")

    max_concurrent = _parse_int(manifest.get("max_concurrent_positions"), MAX_CONCURRENT_POSITIONS_REVIEW_LIMIT)
    report["max_concurrent_positions"] = max_concurrent
    if max_concurrent > MAX_CONCURRENT_POSITIONS_REVIEW_LIMIT:
        blockers.append("MAX_CONCURRENT_POSITIONS_ABOVE_REVIEW_LIMIT")

    report["quarter_kelly_applied"] = _normalise_bool(manifest.get("quarter_kelly_applied", True))
    if not report["quarter_kelly_applied"]:
        blockers.append("QUARTER_KELLY_NOT_CONFIRMED")

    checklist = _build_operator_checklist(reviews)
    runtime_contract = _build_runtime_contract_held(manifest, reviews)
    _write_json(root / OUTPUT_OPERATOR_CHECKLIST, checklist)
    _write_json(root / OUTPUT_RUNTIME_CONTRACT_HELD, runtime_contract)

    report["operator_approval_checklist_created"] = True
    report["paper_runtime_contract_created"] = True

    review_passed = len(blockers) == 0 and ready_count >= MIN_EDGE_COUNT
    if review_passed:
        report["r56_7_status"] = "PAPER_TRADING_PORTFOLIO_ACTIVATION_REVIEW_COMPLETED"
        report["r56_7_decision"] = "PAPER_TRADING_PORTFOLIO_READY_FOR_OPERATOR_APPROVAL_NO_AUTO_START"
        report["activation_review_passed"] = True
        report["r56_7_passed"] = True
        report["next_step_allowed"] = "OPERATOR_APPROVAL_REQUIRED_BEFORE_PAPER_RUNTIME_START"
    report["blocker_summary"] = blockers

    readiness_manifest = {
        "version": VERSION,
        "created_at_utc": _utc_now(),
        "activation_review_passed": report["activation_review_passed"],
        "operator_approval_required": True,
        "operator_approval_granted": False,
        "paper_start_allowed": False,
        "paper_runtime_started": False,
        "edge_count": report["source_edge_count"],
        "ready_for_operator_review_edge_count": ready_count,
        "portfolio_kelly_fraction": report["portfolio_kelly_fraction"],
        "next_step_allowed": report["next_step_allowed"],
        "safety_flags": SAFETY_FLAGS,
    }
    _write_json(root / OUTPUT_READINESS_MANIFEST, readiness_manifest)
    _write_json(root / OUTPUT_REPORT, report)
    _write_artifact_manifest(root)

    if progress:
        _print_report(report)
    return report


def _print_report(report: Dict[str, Any]) -> None:
    ordered_keys = [
        "r56_7_status", "r56_7_decision", "version", "source_r56_6_portfolio_manifest_loaded",
        "source_r56_6_report_loaded", "source_r56_6_passed", "source_edge_count",
        "edge_activation_review_count", "ready_for_operator_review_edge_count",
        "standard_monitoring_edge_count", "strict_monitoring_edge_count", "signal_policy_json_count",
        "portfolio_kelly_fraction", "portfolio_kelly_within_review_limit", "max_concurrent_positions",
        "quarter_kelly_applied", "operator_approval_required", "operator_approval_granted",
        "operator_approval_checklist_created", "paper_runtime_contract_created", "paper_start_allowed",
        "paper_runtime_started", "paper_runtime_autostart_enabled", "real_credentials_loaded",
        "api_key_required", "private_endpoint_used", "signed_request_used", "order_endpoint_used",
        "paper_order_request_created", "real_order_request_created", "real_order_submitted", "live_trading",
        "r56_7_passed", "next_step_allowed", "blocker_summary",
    ]
    for key in ordered_keys:
        if key in report:
            print(f"{key}={report[key]}")


def main(argv: Optional[List[str]] = None) -> Dict[str, Any]:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--root", default=".")
    parser.add_argument("--overwrite-output", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args(argv)
    return run_paper_trading_portfolio_activation_review(
        Path(args.root), overwrite_output=args.overwrite_output, progress=args.progress
    )


if __name__ == "__main__":
    main()
