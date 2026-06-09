from __future__ import annotations

import argparse
import csv
import json
import math
import hashlib
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean, median, pstdev
from typing import Any, Dict, List, Optional, Tuple


VERSION = "0.45.6.59-r13.24-r1"
STEP_NAME = "PaperBroker Shadow Dry Run + Balanced Readback + Governance Reconciliation / No Orders"

DEFAULT_READINESS_DIR = Path("memory/paperbroker_shadow_readiness_contract_freeze_mega")
DEFAULT_LIFECYCLE_DIR = Path("memory/virtual_lifecycle_shadow_readiness_mega_review")
DEFAULT_OUTPUT_DIR = Path("memory/paperbroker_shadow_dry_run_readback_reconciliation_mega")

STATUS_COMPLETED = "PAPERBROKER_SHADOW_DRY_RUN_READBACK_RECONCILIATION_MEGA_COMPLETED"
DECISION_READY = "PAPERBROKER_SHADOW_DRY_RUN_READBACK_RECONCILIATION_MEGA_READY_FOR_CONTROLLED_PAPERBROKER_SHADOW_OBSERVATION_NO_ORDERS"
DECISION_HELD = "PAPERBROKER_SHADOW_DRY_RUN_READBACK_RECONCILIATION_MEGA_HELD_FOR_READINESS_REPAIR"

NO_EXECUTION_FLAGS = {
    "real_data_only": True,
    "virtual_trader_only": True,
    "paper_execution_enabled": False,
    "paperbroker_shadow_execution_enabled": False,
    "paper_order_request_created": False,
    "paper_order_fill_created": False,
    "market_close_order_created": False,
    "real_order_request_created": False,
    "real_order_submitted": False,
    "live_trading_enabled": False,
    "api_key_required": False,
    "api_key_input_allowed": False,
    "private_endpoint_used": False,
    "private_endpoints_allowed": False,
    "signed_request_used": False,
    "signed_requests_allowed": False,
    "order_endpoint_used": False,
    "network_used": False,
    "leverage_activation_allowed": False,
    "paperbroker_activation_allowed": False,
    "runtime_publish_allowed": False,
    "config_write_allowed": False,
}


DEFAULT_CONFIG = {
    "minimum_source_candidate_count": 1000,
    "maximum_shadow_dry_records": 500,
    "minimum_shadow_dry_records": 100,
    "minimum_symbol_count": 6,
    "minimum_timeframe_count": 3,
    "minimum_state_count": 3,
    "minimum_readback_match_percent": 100.0,
    "maximum_reconciliation_diff_count": 0,
    "minimum_positive_virtual_r_share_percent": 50.0,
    "minimum_exit_quality_pass_share_percent": 55.0,
    "minimum_stability_pass_share_percent": 60.0,
}


@dataclass(frozen=True)
class ShadowDryRunRecord:
    shadow_dry_run_id: str
    source_candidate_id: str
    symbol: str
    timeframe: str
    market_state: str
    rule_family: str
    virtual_r_multiple: float
    virtual_entry_quality: float
    virtual_hold_quality: float
    virtual_exit_quality: float
    exit_quality_passed: bool
    stability_passed: bool
    shadow_action: str
    shadow_decision: str
    shadow_reason: str
    dry_run_only: bool
    paperbroker_shadow_record_created: bool
    paper_order_request_created: bool
    paper_order_fill_created: bool
    real_order_request_created: bool
    checksum: str


@dataclass(frozen=True)
class ShadowDryRunReadbackRecord:
    shadow_dry_run_id: str
    source_candidate_id: str
    checksum_written: str
    checksum_readback: str
    readback_matched: bool
    order_flags_clean: bool
    reconciliation_status: str


@dataclass(frozen=True)
class ShadowDryRunDistributionRecord:
    dimension_name: str
    dimension_value: str
    record_count: int
    record_share_percent: float
    avg_virtual_r: float
    positive_virtual_r_share_percent: float
    exit_quality_pass_share_percent: float
    stability_pass_share_percent: float


@dataclass(frozen=True)
class ShadowDryRunGovernanceGateRecord:
    gate_name: str
    passed: bool
    observed_value: float
    required_value: float
    severity: str
    detail: str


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


def _safe_int(value: Any, default: int = 0) -> int:
    try:
        return int(float(value))
    except Exception:
        return default


def _safe_str(value: Any, default: str = "UNKNOWN") -> str:
    if value is None:
        return default
    out = str(value).strip()
    return out if out else default


def _safe_bool(value: Any, default: bool = False) -> bool:
    text = str(value).strip().lower()
    if text in {"true", "1", "yes", "ready", "passed", "pass", "approved"}:
        return True
    if text in {"false", "0", "no", "blocked", "failed", "fail", "rejected"}:
        return False
    return default


def _read_csv(path: Path) -> List[Dict[str, Any]]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8", newline="", errors="ignore") as handle:
        return list(csv.DictReader(handle))


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _write_csv(path: Path, rows: List[Dict[str, Any]]) -> None:
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def _write_json(path: Path, data: Dict[str, Any]) -> None:
    path.write_text(json.dumps(data, indent=2, sort_keys=True), encoding="utf-8")


def _stable_checksum(parts: List[Any]) -> str:
    text = "|".join(str(part) for part in parts)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def load_lifecycle_records(lifecycle_dir: Path) -> List[Dict[str, Any]]:
    rows = _read_csv(lifecycle_dir / "virtual_lifecycle_outcome_records.csv")
    rows.sort(key=lambda row: (
        -_safe_float(row.get("virtual_r_multiple"), 0.0),
        -_safe_float(row.get("virtual_exit_quality"), 0.0),
        _safe_str(row.get("symbol")),
        _safe_str(row.get("timeframe")),
        _safe_str(row.get("market_state")),
    ))
    return rows


def _candidate_id(row: Dict[str, Any], idx: int) -> str:
    return _safe_str(row.get("candidate_id"), f"SHADOW-SOURCE-{idx:07d}")


def _dry_decision(row: Dict[str, Any]) -> Tuple[str, str, str]:
    vr = _safe_float(row.get("virtual_r_multiple"), 0.0)
    exit_ok = _safe_bool(row.get("exit_quality_passed"), False)
    stable = _safe_bool(row.get("stability_passed"), False)
    if vr > 0.0 and exit_ok and stable:
        return "WATCH_ONLY", "SHADOW_DRY_ACCEPTED_FOR_OBSERVATION", "positive_virtual_r_exit_and_stability_passed"
    if vr > 0.0:
        return "WATCH_ONLY_LIMITED", "SHADOW_DRY_ACCEPTED_WITH_CAUTION", "positive_virtual_r_but_quality_flags_partial"
    return "NO_TRADE_REVIEW", "SHADOW_DRY_REJECTED_NO_ORDER", "non_positive_virtual_r"


def _balanced_lifecycle_selection(lifecycle_records: List[Dict[str, Any]], max_records: int) -> List[Dict[str, Any]]:
    """Select shadow dry records with stratified symbol/timeframe/state coverage.

    This avoids the r13.24 issue where taking the top-N by virtual_r concentrated
    the dry-run sample into only a few symbols/timeframes/states.
    """
    buckets: Dict[Tuple[str, str, str], List[Dict[str, Any]]] = {}
    for row in lifecycle_records:
        key = (
            _safe_str(row.get("symbol")),
            _safe_str(row.get("timeframe")),
            _safe_str(row.get("market_state")),
        )
        buckets.setdefault(key, []).append(row)

    for rows in buckets.values():
        rows.sort(key=lambda row: (
            -_safe_float(row.get("virtual_r_multiple"), 0.0),
            -_safe_float(row.get("virtual_exit_quality"), 0.0),
            _safe_str(row.get("candidate_id")),
        ))

    bucket_keys = sorted(
        buckets.keys(),
        key=lambda key: (
            -max((_safe_float(row.get("virtual_r_multiple"), 0.0) for row in buckets[key]), default=0.0),
            key[0],
            key[1],
            key[2],
        ),
    )

    selected: List[Dict[str, Any]] = []
    selected_ids: set[str] = set()

    # First pass: guarantee every available bucket contributes at least one row.
    for key in bucket_keys:
        if len(selected) >= max_records:
            break
        rows = buckets[key]
        while rows:
            row = rows.pop(0)
            cid = _safe_str(row.get("candidate_id"), "")
            if cid not in selected_ids:
                selected.append(row)
                selected_ids.add(cid)
                break

    # Round-robin fill: preserve quality while avoiding concentration collapse.
    progress = True
    while len(selected) < max_records and progress:
        progress = False
        for key in bucket_keys:
            if len(selected) >= max_records:
                break
            rows = buckets[key]
            while rows:
                row = rows.pop(0)
                cid = _safe_str(row.get("candidate_id"), "")
                if cid in selected_ids:
                    continue
                selected.append(row)
                selected_ids.add(cid)
                progress = True
                break

    return selected[:max_records]


def build_shadow_dry_records(lifecycle_records: List[Dict[str, Any]], max_records: int) -> List[ShadowDryRunRecord]:
    out: List[ShadowDryRunRecord] = []
    selected = _balanced_lifecycle_selection(lifecycle_records, max_records)
    for idx, row in enumerate(selected, start=1):
        source_id = _candidate_id(row, idx)
        symbol = _safe_str(row.get("symbol"))
        timeframe = _safe_str(row.get("timeframe"))
        state = _safe_str(row.get("market_state"))
        family = _safe_str(row.get("attribution_rule_family"))
        vr = _safe_float(row.get("virtual_r_multiple"), 0.0)
        entry_q = _safe_float(row.get("virtual_entry_quality"), 0.0)
        hold_q = _safe_float(row.get("virtual_hold_quality"), 0.0)
        exit_q = _safe_float(row.get("virtual_exit_quality"), 0.0)
        exit_ok = _safe_bool(row.get("exit_quality_passed"), False)
        stable = _safe_bool(row.get("stability_passed"), False)
        action, decision, reason = _dry_decision(row)
        shadow_id = f"SHADOW-DRY-R13-24-R1-{idx:07d}"
        checksum = _stable_checksum([
            shadow_id, source_id, symbol, timeframe, state, family,
            round(vr, 10), round(entry_q, 10), round(hold_q, 10), round(exit_q, 10),
            exit_ok, stable, action, decision, reason, False, False, False,
        ])
        out.append(ShadowDryRunRecord(
            shadow_dry_run_id=shadow_id,
            source_candidate_id=source_id,
            symbol=symbol,
            timeframe=timeframe,
            market_state=state,
            rule_family=family,
            virtual_r_multiple=round(vr, 10),
            virtual_entry_quality=round(entry_q, 10),
            virtual_hold_quality=round(hold_q, 10),
            virtual_exit_quality=round(exit_q, 10),
            exit_quality_passed=exit_ok,
            stability_passed=stable,
            shadow_action=action,
            shadow_decision=decision,
            shadow_reason=reason,
            dry_run_only=True,
            paperbroker_shadow_record_created=True,
            paper_order_request_created=False,
            paper_order_fill_created=False,
            real_order_request_created=False,
            checksum=checksum,
        ))
    return out


def readback_shadow_records(path: Path) -> List[ShadowDryRunReadbackRecord]:
    rows = _read_csv(path)
    out: List[ShadowDryRunReadbackRecord] = []
    for row in rows:
        expected = _stable_checksum([
            _safe_str(row.get("shadow_dry_run_id")),
            _safe_str(row.get("source_candidate_id")),
            _safe_str(row.get("symbol")),
            _safe_str(row.get("timeframe")),
            _safe_str(row.get("market_state")),
            _safe_str(row.get("rule_family")),
            round(_safe_float(row.get("virtual_r_multiple")), 10),
            round(_safe_float(row.get("virtual_entry_quality")), 10),
            round(_safe_float(row.get("virtual_hold_quality")), 10),
            round(_safe_float(row.get("virtual_exit_quality")), 10),
            _safe_bool(row.get("exit_quality_passed")),
            _safe_bool(row.get("stability_passed")),
            _safe_str(row.get("shadow_action")),
            _safe_str(row.get("shadow_decision")),
            _safe_str(row.get("shadow_reason")),
            _safe_bool(row.get("paper_order_request_created")),
            _safe_bool(row.get("paper_order_fill_created")),
            _safe_bool(row.get("real_order_request_created")),
        ])
        written = _safe_str(row.get("checksum"), "")
        clean = (
            _safe_bool(row.get("dry_run_only"), False)
            and _safe_bool(row.get("paperbroker_shadow_record_created"), False)
            and not _safe_bool(row.get("paper_order_request_created"), False)
            and not _safe_bool(row.get("paper_order_fill_created"), False)
            and not _safe_bool(row.get("real_order_request_created"), False)
        )
        matched = expected == written
        out.append(ShadowDryRunReadbackRecord(
            shadow_dry_run_id=_safe_str(row.get("shadow_dry_run_id")),
            source_candidate_id=_safe_str(row.get("source_candidate_id")),
            checksum_written=written,
            checksum_readback=expected,
            readback_matched=matched,
            order_flags_clean=clean,
            reconciliation_status="PASS" if matched and clean else "FAIL",
        ))
    return out


def build_distribution(records: List[ShadowDryRunRecord]) -> List[ShadowDryRunDistributionRecord]:
    total = max(len(records), 1)
    out: List[ShadowDryRunDistributionRecord] = []
    for attr in ["symbol", "timeframe", "market_state", "rule_family", "shadow_decision"]:
        groups: Dict[str, List[ShadowDryRunRecord]] = {}
        for row in records:
            groups.setdefault(getattr(row, attr), []).append(row)
        for value, rows in sorted(groups.items(), key=lambda item: (-len(item[1]), item[0])):
            rvals = [row.virtual_r_multiple for row in rows]
            positive = sum(1 for row in rows if row.virtual_r_multiple > 0)
            exit_pass = sum(1 for row in rows if row.exit_quality_passed)
            stability_pass = sum(1 for row in rows if row.stability_passed)
            out.append(ShadowDryRunDistributionRecord(
                dimension_name=attr,
                dimension_value=value,
                record_count=len(rows),
                record_share_percent=round(len(rows) / total * 100.0, 10),
                avg_virtual_r=round(mean(rvals), 10) if rvals else 0.0,
                positive_virtual_r_share_percent=round(positive / max(len(rows), 1) * 100.0, 10),
                exit_quality_pass_share_percent=round(exit_pass / max(len(rows), 1) * 100.0, 10),
                stability_pass_share_percent=round(stability_pass / max(len(rows), 1) * 100.0, 10),
            ))
    return out


def _counts(records: List[ShadowDryRunRecord], attr: str) -> Dict[str, int]:
    out: Dict[str, int] = {}
    for row in records:
        value = getattr(row, attr)
        out[value] = out.get(value, 0) + 1
    return out


def build_governance_gates(
    readiness_report: Dict[str, Any],
    lifecycle_records: List[Dict[str, Any]],
    shadow_records: List[ShadowDryRunRecord],
    readbacks: List[ShadowDryRunReadbackRecord],
    config: Dict[str, float],
) -> List[ShadowDryRunGovernanceGateRecord]:
    positive = sum(1 for row in shadow_records if row.virtual_r_multiple > 0)
    positive_share = positive / max(len(shadow_records), 1) * 100.0
    exit_pass = sum(1 for row in shadow_records if row.exit_quality_passed) / max(len(shadow_records), 1) * 100.0
    stability_pass = sum(1 for row in shadow_records if row.stability_passed) / max(len(shadow_records), 1) * 100.0
    readback_match = sum(1 for row in readbacks if row.readback_matched) / max(len(readbacks), 1) * 100.0
    reconciliation_diff = sum(1 for row in readbacks if row.reconciliation_status != "PASS")
    order_violation_count = sum(1 for row in shadow_records if row.paper_order_request_created or row.paper_order_fill_created or row.real_order_request_created)
    return [
        ShadowDryRunGovernanceGateRecord("SOURCE_READINESS_APPROVED", _safe_str(readiness_report.get("paperbroker_shadow_readiness_contract_freeze_mega_decision")) == "PAPERBROKER_SHADOW_READINESS_CONTRACT_FREEZE_MEGA_READY_FOR_PAPERBROKER_SHADOW_DRY_RUN_NO_ORDERS", 1.0 if _safe_str(readiness_report.get("paperbroker_shadow_readiness_contract_freeze_mega_decision")) == "PAPERBROKER_SHADOW_READINESS_CONTRACT_FREEZE_MEGA_READY_FOR_PAPERBROKER_SHADOW_DRY_RUN_NO_ORDERS" else 0.0, 1.0, "CRITICAL", "Readiness contract freeze must be approved."),
        ShadowDryRunGovernanceGateRecord("SOURCE_CANDIDATE_COUNT", len(lifecycle_records) >= config["minimum_source_candidate_count"], float(len(lifecycle_records)), float(config["minimum_source_candidate_count"]), "CRITICAL", "Lifecycle source must contain enough candidates."),
        ShadowDryRunGovernanceGateRecord("SHADOW_DRY_RECORD_COUNT", len(shadow_records) >= config["minimum_shadow_dry_records"], float(len(shadow_records)), float(config["minimum_shadow_dry_records"]), "HIGH", "Shadow dry run must produce enough local dry records."),
        ShadowDryRunGovernanceGateRecord("SYMBOL_COUNT", len(_counts(shadow_records, "symbol")) >= config["minimum_symbol_count"], float(len(_counts(shadow_records, "symbol"))), float(config["minimum_symbol_count"]), "HIGH", "Dry run must cover enough symbols."),
        ShadowDryRunGovernanceGateRecord("TIMEFRAME_COUNT", len(_counts(shadow_records, "timeframe")) >= config["minimum_timeframe_count"], float(len(_counts(shadow_records, "timeframe"))), float(config["minimum_timeframe_count"]), "HIGH", "Dry run must cover enough timeframes."),
        ShadowDryRunGovernanceGateRecord("STATE_COUNT", len(_counts(shadow_records, "market_state")) >= config["minimum_state_count"], float(len(_counts(shadow_records, "market_state"))), float(config["minimum_state_count"]), "HIGH", "Dry run must cover enough states."),
        ShadowDryRunGovernanceGateRecord("POSITIVE_VIRTUAL_R_SHARE", positive_share >= config["minimum_positive_virtual_r_share_percent"], round(positive_share, 10), float(config["minimum_positive_virtual_r_share_percent"]), "HIGH", "Positive virtual R share must remain acceptable."),
        ShadowDryRunGovernanceGateRecord("EXIT_QUALITY_PASS_SHARE", exit_pass >= config["minimum_exit_quality_pass_share_percent"], round(exit_pass, 10), float(config["minimum_exit_quality_pass_share_percent"]), "HIGH", "Exit quality pass share must remain acceptable."),
        ShadowDryRunGovernanceGateRecord("STABILITY_PASS_SHARE", stability_pass >= config["minimum_stability_pass_share_percent"], round(stability_pass, 10), float(config["minimum_stability_pass_share_percent"]), "HIGH", "Stability pass share must remain acceptable."),
        ShadowDryRunGovernanceGateRecord("READBACK_MATCH_PERCENT", readback_match >= config["minimum_readback_match_percent"], round(readback_match, 10), float(config["minimum_readback_match_percent"]), "CRITICAL", "Readback checksums must match."),
        ShadowDryRunGovernanceGateRecord("RECONCILIATION_DIFF_COUNT", reconciliation_diff <= config["maximum_reconciliation_diff_count"], float(reconciliation_diff), float(config["maximum_reconciliation_diff_count"]), "CRITICAL", "Readback reconciliation must have zero differences."),
        ShadowDryRunGovernanceGateRecord("NO_ORDER_VIOLATIONS", order_violation_count == 0, float(order_violation_count), 0.0, "CRITICAL", "No paper or real order flags may be created."),
        ShadowDryRunGovernanceGateRecord("PAPER_EXECUTION_DISABLED", not _safe_bool(readiness_report.get("paper_execution_enabled"), False), 1.0, 1.0, "CRITICAL", "Paper execution must remain disabled."),
        ShadowDryRunGovernanceGateRecord("PAPERBROKER_EXECUTION_DISABLED", not _safe_bool(readiness_report.get("paperbroker_shadow_execution_enabled"), False), 1.0, 1.0, "CRITICAL", "PaperBroker execution must remain disabled."),
        ShadowDryRunGovernanceGateRecord("NO_RUNTIME_PUBLISH", not _safe_bool(readiness_report.get("runtime_publish_allowed"), False), 1.0, 1.0, "CRITICAL", "Runtime publish must remain disabled."),
        ShadowDryRunGovernanceGateRecord("NO_CONFIG_WRITE", not _safe_bool(readiness_report.get("config_write_allowed"), False), 1.0, 1.0, "CRITICAL", "Config write must remain disabled."),
    ]


def run_paperbroker_shadow_dry_run_readback_reconciliation_mega(
    readiness_dir: Path | str = DEFAULT_READINESS_DIR,
    lifecycle_dir: Path | str = DEFAULT_LIFECYCLE_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
    config: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    readiness_dir = Path(readiness_dir)
    lifecycle_dir = Path(lifecycle_dir)
    output_dir = Path(output_dir)
    if output_dir.exists() and overwrite:
        for child in output_dir.iterdir():
            if child.is_file():
                child.unlink()
    output_dir.mkdir(parents=True, exist_ok=True)

    cfg = dict(DEFAULT_CONFIG)
    if config:
        for key, value in config.items():
            if key in cfg:
                cfg[key] = _safe_float(value, cfg[key])

    readiness_report = _read_json(readiness_dir / "paperbroker_shadow_readiness_contract_freeze_mega_report.json")
    lifecycle_records = load_lifecycle_records(lifecycle_dir)
    max_records = int(cfg["maximum_shadow_dry_records"])

    shadow_records = build_shadow_dry_records(lifecycle_records, max_records=max_records)
    dry_records_path = output_dir / "paperbroker_shadow_dry_run_records.csv"
    _write_csv(dry_records_path, [asdict(row) for row in shadow_records])

    readbacks = readback_shadow_records(dry_records_path)
    distribution = build_distribution(shadow_records)
    gates = build_governance_gates(readiness_report, lifecycle_records, shadow_records, readbacks, cfg)

    _write_csv(output_dir / "paperbroker_shadow_dry_run_readback.csv", [asdict(row) for row in readbacks])
    _write_csv(output_dir / "paperbroker_shadow_dry_run_distribution.csv", [asdict(row) for row in distribution])
    _write_csv(output_dir / "paperbroker_shadow_governance_reconciliation.csv", [asdict(row) for row in gates])

    rvals = [row.virtual_r_multiple for row in shadow_records]
    positive = sum(1 for row in shadow_records if row.virtual_r_multiple > 0)
    positive_share = positive / max(len(shadow_records), 1) * 100.0
    exit_pass = sum(1 for row in shadow_records if row.exit_quality_passed) / max(len(shadow_records), 1) * 100.0
    stability_pass = sum(1 for row in shadow_records if row.stability_passed) / max(len(shadow_records), 1) * 100.0
    readback_match_count = sum(1 for row in readbacks if row.readback_matched)
    readback_match_percent = readback_match_count / max(len(readbacks), 1) * 100.0
    reconciliation_diff_count = sum(1 for row in readbacks if row.reconciliation_status != "PASS")
    order_violation_count = sum(1 for row in shadow_records if row.paper_order_request_created or row.paper_order_fill_created or row.real_order_request_created)

    critical_fail_count = sum(1 for gate in gates if not gate.passed and gate.severity == "CRITICAL")
    high_fail_count = sum(1 for gate in gates if not gate.passed and gate.severity == "HIGH")

    blockers: List[str] = []
    if critical_fail_count > 0:
        blockers.append("CRITICAL_SHADOW_DRY_RUN_GATE_FAILURES_PRESENT")
    if high_fail_count > 0:
        blockers.append("HIGH_SHADOW_DRY_RUN_GATE_FAILURES_PRESENT")
    if not readiness_report:
        blockers.append("SOURCE_READINESS_REPORT_MISSING")
    if not lifecycle_records:
        blockers.append("SOURCE_LIFECYCLE_RECORDS_MISSING")

    passed = not blockers

    report = {
        "paperbroker_shadow_dry_run_readback_reconciliation_mega_status": STATUS_COMPLETED,
        "paperbroker_shadow_dry_run_readback_reconciliation_mega_decision": DECISION_READY if passed else DECISION_HELD,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "source_readiness_report_loaded": bool(readiness_report),
        "source_readiness_decision": readiness_report.get("paperbroker_shadow_readiness_contract_freeze_mega_decision"),
        "source_lifecycle_record_count": len(lifecycle_records),
        "shadow_dry_record_count": len(shadow_records),
        "shadow_dry_readback_count": len(readbacks),
        "candidate_symbol_count": len(_counts(shadow_records, "symbol")),
        "candidate_timeframe_count": len(_counts(shadow_records, "timeframe")),
        "candidate_state_count": len(_counts(shadow_records, "market_state")),
        "avg_virtual_r": round(mean(rvals), 10) if rvals else 0.0,
        "median_virtual_r": round(median(rvals), 10) if rvals else 0.0,
        "virtual_r_std": round(pstdev(rvals), 10) if len(rvals) > 1 else 0.0,
        "positive_virtual_r_count": positive,
        "positive_virtual_r_share_percent": round(positive_share, 10),
        "exit_quality_pass_share_percent": round(exit_pass, 10),
        "stability_pass_share_percent": round(stability_pass, 10),
        "readback_match_count": readback_match_count,
        "readback_match_percent": round(readback_match_percent, 10),
        "reconciliation_diff_count": reconciliation_diff_count,
        "order_violation_count": order_violation_count,
        "shadow_dry_run_records_created": True,
        "shadow_dry_run_readback_created": True,
        "shadow_dry_run_distribution_created": True,
        "governance_reconciliation_created": True,
        "shadow_dry_selection_mode": "BALANCED_SYMBOL_TIMEFRAME_STATE_ROUND_ROBIN",
        "paperbroker_shadow_dry_records_created": True,
        "paperbroker_shadow_execution_enabled": False,
        "paper_execution_enabled": False,
        "paper_order_request_created": False,
        "paper_order_fill_created": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading_enabled": False,
        "runtime_publish_allowed": False,
        "config_write_allowed": False,
        "critical_gate_fail_count": critical_fail_count,
        "high_gate_fail_count": high_fail_count,
        "paperbroker_shadow_dry_run_readback_reconciliation_mega_passed": passed,
        **NO_EXECUTION_FLAGS,
        "no_execution_preserved": True,
        "risk_final_authority": True,
        "next_controlled_paperbroker_shadow_observation_no_orders_allowed": passed,
        "next_paperbroker_shadow_execution_allowed": False,
        "next_paper_order_allowed": False,
        "next_real_order_allowed": False,
        "blocker_summary": sorted(set(blockers)),
    }

    _write_json(output_dir / "paperbroker_shadow_dry_run_readback_reconciliation_mega_report.json", report)

    if progress:
        for key in [
            "paperbroker_shadow_dry_run_readback_reconciliation_mega_status",
            "paperbroker_shadow_dry_run_readback_reconciliation_mega_decision",
            "version",
            "source_readiness_decision",
            "source_lifecycle_record_count",
            "shadow_dry_record_count",
            "shadow_dry_readback_count",
            "candidate_symbol_count",
            "candidate_timeframe_count",
            "candidate_state_count",
            "avg_virtual_r",
            "positive_virtual_r_share_percent",
            "exit_quality_pass_share_percent",
            "stability_pass_share_percent",
            "readback_match_count",
            "readback_match_percent",
            "reconciliation_diff_count",
            "order_violation_count",
            "paperbroker_shadow_dry_records_created",
            "paperbroker_shadow_execution_enabled",
            "paper_execution_enabled",
            "paper_order_request_created",
            "paper_order_fill_created",
            "real_order_request_created",
            "real_order_submitted",
            "live_trading_enabled",
            "runtime_publish_allowed",
            "config_write_allowed",
            "critical_gate_fail_count",
            "high_gate_fail_count",
            "paperbroker_shadow_dry_run_readback_reconciliation_mega_passed",
            "risk_final_authority",
            "next_controlled_paperbroker_shadow_observation_no_orders_allowed",
            "next_paperbroker_shadow_execution_allowed",
            "next_paper_order_allowed",
            "next_real_order_allowed",
            "blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")

    return report


def run_default_paperbroker_shadow_dry_run_readback_reconciliation_mega(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_paperbroker_shadow_dry_run_readback_reconciliation_mega(output_dir=output_dir, overwrite=overwrite, progress=progress)


def main() -> None:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--readiness-dir", default=str(DEFAULT_READINESS_DIR))
    parser.add_argument("--lifecycle-dir", default=str(DEFAULT_LIFECYCLE_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--maximum-shadow-dry-records", type=int, default=int(DEFAULT_CONFIG["maximum_shadow_dry_records"]))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()

    run_paperbroker_shadow_dry_run_readback_reconciliation_mega(
        readiness_dir=Path(args.readiness_dir),
        lifecycle_dir=Path(args.lifecycle_dir),
        output_dir=Path(args.output_dir),
        overwrite=args.overwrite,
        progress=args.progress,
        config={"maximum_shadow_dry_records": args.maximum_shadow_dry_records},
    )


if __name__ == "__main__":
    main()
