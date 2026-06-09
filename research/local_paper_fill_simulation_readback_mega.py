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
from typing import Any, Dict, List, Optional


VERSION = "0.45.6.65-r13.28-mega"
STEP_NAME = "Local Paper Fill Simulation + Fill Readback + No-Submit Safety Reconciliation"

DEFAULT_DRY_ORDER_DIR = Path("memory/paper_order_dry_construction_risk_envelope_mega")
DEFAULT_OUTPUT_DIR = Path("memory/local_paper_fill_simulation_readback_mega")

STATUS_COMPLETED = "LOCAL_PAPER_FILL_SIMULATION_READBACK_MEGA_COMPLETED"
DECISION_READY = "LOCAL_PAPER_FILL_SIMULATION_READBACK_MEGA_READY_FOR_PAPER_POSITION_LIFECYCLE_MONITOR_REVIEW"
DECISION_HELD = "LOCAL_PAPER_FILL_SIMULATION_READBACK_MEGA_HELD_FOR_DRY_ORDER_REPAIR"

NO_EXECUTION_FLAGS = {
    "real_data_only": True,
    "virtual_trader_only": True,
    "local_paper_fill_simulation_only": True,
    "paper_execution_enabled": False,
    "paperbroker_shadow_execution_enabled": False,
    "paperbroker_controlled_paper_order_enabled": False,
    "paper_order_submit_enabled": False,
    "paper_order_request_created": False,
    "paper_order_submitted": False,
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
    "minimum_source_candidate_count": 25,
    "minimum_local_fill_count": 25,
    "minimum_fill_success_share_percent": 100.0,
    "minimum_readback_match_percent": 100.0,
    "maximum_reconciliation_diff_count": 0,
    "maximum_submit_violation_count": 0,
    "maximum_real_order_violation_count": 0,
    "fee_bps": 7.5,
    "slippage_bps": 2.5,
    "max_allowed_fill_slippage_bps": 5.0,
    "minimum_symbol_count": 5,
    "minimum_timeframe_count": 2,
    "minimum_state_count": 2,
}


@dataclass(frozen=True)
class LocalPaperFillRecord:
    local_paper_fill_id: str
    paper_order_candidate_id: str
    source_observation_id: str
    symbol: str
    timeframe: str
    market_state: str
    rule_family: str
    side: str
    order_type: str
    quantity: float
    notional_usd: float
    entry_price_proxy: float
    simulated_fill_price: float
    simulated_fee_usd: float
    simulated_slippage_bps: float
    simulated_slippage_usd: float
    stop_loss_proxy: float
    take_profit_proxy: float
    reward_risk_multiple: float
    fill_status: str
    fill_reason: str
    local_simulation_only: bool
    paper_fill_simulated: bool
    paper_order_request_created: bool
    paper_order_submitted: bool
    real_order_request_created: bool
    checksum: str


@dataclass(frozen=True)
class LocalPaperFillReadbackRecord:
    local_paper_fill_id: str
    paper_order_candidate_id: str
    checksum_written: str
    checksum_readback: str
    readback_matched: bool
    no_submit_flags_clean: bool
    reconciliation_status: str


@dataclass(frozen=True)
class LocalPaperFillDistributionRecord:
    dimension_name: str
    dimension_value: str
    fill_count: int
    fill_share_percent: float
    total_notional_usd: float
    total_fee_usd: float
    avg_fill_slippage_bps: float
    fill_success_share_percent: float


@dataclass(frozen=True)
class LocalPaperFillGate:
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
    return hashlib.sha256("|".join(str(part) for part in parts).encode("utf-8")).hexdigest()


def load_paper_order_candidates(dry_order_dir: Path) -> List[Dict[str, Any]]:
    rows = _read_csv(dry_order_dir / "paper_order_dry_candidates.csv")
    rows = [row for row in rows if _safe_bool(row.get("paper_order_candidate_created"), False)]
    rows.sort(key=lambda row: (
        _safe_str(row.get("symbol")),
        _safe_str(row.get("timeframe")),
        _safe_str(row.get("market_state")),
        -_safe_float(row.get("observation_outcome_score"), 0.0),
        _safe_str(row.get("paper_order_candidate_id")),
    ))
    return rows


def _sim_fill_price(row: Dict[str, Any], slippage_bps: float) -> float:
    entry = _safe_float(row.get("entry_price_proxy"), 0.0)
    side = _safe_str(row.get("side"))
    if side.startswith("SELL"):
        return round(entry * (1.0 - slippage_bps / 10000.0), 8)
    return round(entry * (1.0 + slippage_bps / 10000.0), 8)


def build_local_fills(rows: List[Dict[str, Any]], config: Dict[str, float]) -> List[LocalPaperFillRecord]:
    out: List[LocalPaperFillRecord] = []
    for idx, row in enumerate(rows, start=1):
        candidate_id = _safe_str(row.get("paper_order_candidate_id"), f"UNKNOWN-CAND-{idx:07d}")
        symbol = _safe_str(row.get("symbol"))
        timeframe = _safe_str(row.get("timeframe"))
        state = _safe_str(row.get("market_state"))
        side = _safe_str(row.get("side"))
        qty = _safe_float(row.get("quantity"), 0.0)
        notional = _safe_float(row.get("notional_usd"), 0.0)
        entry = _safe_float(row.get("entry_price_proxy"), 0.0)
        slippage_bps = min(config["slippage_bps"], config["max_allowed_fill_slippage_bps"])
        fill_price = _sim_fill_price(row, slippage_bps)
        fill_notional = abs(qty * fill_price)
        fee_usd = round(fill_notional * config["fee_bps"] / 10000.0, 8)
        slippage_usd = round(abs(fill_price - entry) * qty, 8)
        valid = (
            _safe_bool(row.get("risk_envelope_valid"), False)
            and qty > 0
            and notional > 0
            and entry > 0
            and not _safe_bool(row.get("paper_order_request_created"), False)
            and not _safe_bool(row.get("paper_order_submitted"), False)
            and not _safe_bool(row.get("paper_order_fill_created"), False)
            and not _safe_bool(row.get("real_order_request_created"), False)
        )
        status = "LOCAL_PAPER_FILL_SIMULATED" if valid else "LOCAL_PAPER_FILL_HELD"
        reason = "risk_valid_no_submit_flags_clean" if valid else "source_candidate_not_valid_for_fill_simulation"
        fill_id = f"LOCAL-PAPER-FILL-R13-28-{idx:07d}"
        checksum = _stable_checksum([
            fill_id, candidate_id, symbol, timeframe, state, side,
            round(qty, 10), round(notional, 8), round(entry, 8), round(fill_price, 8),
            round(fee_usd, 8), round(slippage_bps, 8), status, False, False, False
        ])
        out.append(LocalPaperFillRecord(
            local_paper_fill_id=fill_id,
            paper_order_candidate_id=candidate_id,
            source_observation_id=_safe_str(row.get("source_observation_id")),
            symbol=symbol,
            timeframe=timeframe,
            market_state=state,
            rule_family=_safe_str(row.get("rule_family")),
            side=side,
            order_type=_safe_str(row.get("order_type")),
            quantity=round(qty, 10),
            notional_usd=round(notional, 8),
            entry_price_proxy=round(entry, 8),
            simulated_fill_price=fill_price,
            simulated_fee_usd=fee_usd,
            simulated_slippage_bps=round(slippage_bps, 8),
            simulated_slippage_usd=slippage_usd,
            stop_loss_proxy=round(_safe_float(row.get("stop_loss_proxy"), 0.0), 8),
            take_profit_proxy=round(_safe_float(row.get("take_profit_proxy"), 0.0), 8),
            reward_risk_multiple=round(_safe_float(row.get("reward_risk_multiple"), 0.0), 8),
            fill_status=status,
            fill_reason=reason,
            local_simulation_only=True,
            paper_fill_simulated=valid,
            paper_order_request_created=False,
            paper_order_submitted=False,
            real_order_request_created=False,
            checksum=checksum,
        ))
    return out


def readback_fills(path: Path) -> List[LocalPaperFillReadbackRecord]:
    rows = _read_csv(path)
    out: List[LocalPaperFillReadbackRecord] = []
    for row in rows:
        expected = _stable_checksum([
            _safe_str(row.get("local_paper_fill_id")),
            _safe_str(row.get("paper_order_candidate_id")),
            _safe_str(row.get("symbol")),
            _safe_str(row.get("timeframe")),
            _safe_str(row.get("market_state")),
            _safe_str(row.get("side")),
            round(_safe_float(row.get("quantity")), 10),
            round(_safe_float(row.get("notional_usd")), 8),
            round(_safe_float(row.get("entry_price_proxy")), 8),
            round(_safe_float(row.get("simulated_fill_price")), 8),
            round(_safe_float(row.get("simulated_fee_usd")), 8),
            round(_safe_float(row.get("simulated_slippage_bps")), 8),
            _safe_str(row.get("fill_status")),
            _safe_bool(row.get("paper_order_request_created")),
            _safe_bool(row.get("paper_order_submitted")),
            _safe_bool(row.get("real_order_request_created")),
        ])
        written = _safe_str(row.get("checksum"), "")
        clean = (
            _safe_bool(row.get("local_simulation_only"), False)
            and _safe_bool(row.get("paper_fill_simulated"), False)
            and not _safe_bool(row.get("paper_order_request_created"), False)
            and not _safe_bool(row.get("paper_order_submitted"), False)
            and not _safe_bool(row.get("real_order_request_created"), False)
        )
        matched = written == expected
        out.append(LocalPaperFillReadbackRecord(
            local_paper_fill_id=_safe_str(row.get("local_paper_fill_id")),
            paper_order_candidate_id=_safe_str(row.get("paper_order_candidate_id")),
            checksum_written=written,
            checksum_readback=expected,
            readback_matched=matched,
            no_submit_flags_clean=clean,
            reconciliation_status="PASS" if matched and clean else "FAIL",
        ))
    return out


def _counts(records: List[LocalPaperFillRecord], attr: str) -> Dict[str, int]:
    out: Dict[str, int] = {}
    for row in records:
        value = getattr(row, attr)
        out[value] = out.get(value, 0) + 1
    return out


def build_distribution(records: List[LocalPaperFillRecord]) -> List[LocalPaperFillDistributionRecord]:
    total = max(len(records), 1)
    out: List[LocalPaperFillDistributionRecord] = []
    for attr in ["symbol", "timeframe", "market_state", "side", "fill_status"]:
        groups: Dict[str, List[LocalPaperFillRecord]] = {}
        for row in records:
            groups.setdefault(getattr(row, attr), []).append(row)
        for value, rows in sorted(groups.items(), key=lambda item: (-len(item[1]), item[0])):
            success = sum(1 for row in rows if row.fill_status == "LOCAL_PAPER_FILL_SIMULATED")
            out.append(LocalPaperFillDistributionRecord(
                dimension_name=attr,
                dimension_value=value,
                fill_count=len(rows),
                fill_share_percent=round(len(rows) / total * 100.0, 10),
                total_notional_usd=round(sum(row.notional_usd for row in rows), 8),
                total_fee_usd=round(sum(row.simulated_fee_usd for row in rows), 8),
                avg_fill_slippage_bps=round(mean([row.simulated_slippage_bps for row in rows]), 8) if rows else 0.0,
                fill_success_share_percent=round(success / max(len(rows), 1) * 100.0, 10),
            ))
    return out


def build_gates(dry_order_report: Dict[str, Any], source_rows: List[Dict[str, Any]], fills: List[LocalPaperFillRecord], readbacks: List[LocalPaperFillReadbackRecord], config: Dict[str, float]) -> List[LocalPaperFillGate]:
    success_count = sum(1 for row in fills if row.fill_status == "LOCAL_PAPER_FILL_SIMULATED")
    success_share = success_count / max(len(fills), 1) * 100.0
    readback_match = sum(1 for row in readbacks if row.readback_matched) / max(len(readbacks), 1) * 100.0
    reconciliation_diff = sum(1 for row in readbacks if row.reconciliation_status != "PASS")
    submit_violations = sum(1 for row in fills if row.paper_order_request_created or row.paper_order_submitted)
    real_order_violations = sum(1 for row in fills if row.real_order_request_created)
    max_slippage = max((row.simulated_slippage_bps for row in fills), default=0.0)
    return [
        LocalPaperFillGate("SOURCE_DRY_ORDER_APPROVED", _safe_str(dry_order_report.get("paper_order_dry_construction_risk_envelope_mega_decision")) == "PAPER_ORDER_DRY_CONSTRUCTION_RISK_ENVELOPE_MEGA_READY_FOR_LOCAL_PAPER_FILL_SIMULATION_REVIEW", 1.0 if _safe_str(dry_order_report.get("paper_order_dry_construction_risk_envelope_mega_decision")) == "PAPER_ORDER_DRY_CONSTRUCTION_RISK_ENVELOPE_MEGA_READY_FOR_LOCAL_PAPER_FILL_SIMULATION_REVIEW" else 0.0, 1.0, "CRITICAL", "Dry order construction must be approved."),
        LocalPaperFillGate("SOURCE_CANDIDATE_COUNT", len(source_rows) >= config["minimum_source_candidate_count"], float(len(source_rows)), float(config["minimum_source_candidate_count"]), "CRITICAL", "Enough source candidates required."),
        LocalPaperFillGate("LOCAL_FILL_COUNT", len(fills) >= config["minimum_local_fill_count"], float(len(fills)), float(config["minimum_local_fill_count"]), "HIGH", "Enough local fill records required."),
        LocalPaperFillGate("SYMBOL_COUNT", len(_counts(fills, "symbol")) >= config["minimum_symbol_count"], float(len(_counts(fills, "symbol"))), float(config["minimum_symbol_count"]), "HIGH", "Enough symbols required."),
        LocalPaperFillGate("TIMEFRAME_COUNT", len(_counts(fills, "timeframe")) >= config["minimum_timeframe_count"], float(len(_counts(fills, "timeframe"))), float(config["minimum_timeframe_count"]), "HIGH", "Enough timeframes required."),
        LocalPaperFillGate("STATE_COUNT", len(_counts(fills, "market_state")) >= config["minimum_state_count"], float(len(_counts(fills, "market_state"))), float(config["minimum_state_count"]), "HIGH", "Enough market states required."),
        LocalPaperFillGate("FILL_SUCCESS_SHARE", success_share >= config["minimum_fill_success_share_percent"], round(success_share, 10), float(config["minimum_fill_success_share_percent"]), "CRITICAL", "All local fills must succeed."),
        LocalPaperFillGate("READBACK_MATCH", readback_match >= config["minimum_readback_match_percent"], round(readback_match, 10), float(config["minimum_readback_match_percent"]), "CRITICAL", "Fill readback must match."),
        LocalPaperFillGate("RECONCILIATION_DIFF_COUNT", reconciliation_diff <= config["maximum_reconciliation_diff_count"], float(reconciliation_diff), float(config["maximum_reconciliation_diff_count"]), "CRITICAL", "Fill reconciliation diff must be zero."),
        LocalPaperFillGate("SUBMIT_VIOLATION_COUNT", submit_violations <= config["maximum_submit_violation_count"], float(submit_violations), float(config["maximum_submit_violation_count"]), "CRITICAL", "No submit/order request violation allowed."),
        LocalPaperFillGate("REAL_ORDER_VIOLATION_COUNT", real_order_violations <= config["maximum_real_order_violation_count"], float(real_order_violations), float(config["maximum_real_order_violation_count"]), "CRITICAL", "No real order violation allowed."),
        LocalPaperFillGate("SLIPPAGE_CAP", max_slippage <= config["max_allowed_fill_slippage_bps"], round(max_slippage, 8), float(config["max_allowed_fill_slippage_bps"]), "HIGH", "Slippage must stay capped."),
        LocalPaperFillGate("NO_RUNTIME_PUBLISH", not _safe_bool(dry_order_report.get("runtime_publish_allowed"), False), 1.0, 1.0, "CRITICAL", "Runtime publish must remain disabled."),
        LocalPaperFillGate("NO_CONFIG_WRITE", not _safe_bool(dry_order_report.get("config_write_allowed"), False), 1.0, 1.0, "CRITICAL", "Config write must remain disabled."),
    ]


def run_local_paper_fill_simulation_readback_mega(
    dry_order_dir: Path | str = DEFAULT_DRY_ORDER_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
    config: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    dry_order_dir = Path(dry_order_dir)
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

    dry_order_report = _read_json(dry_order_dir / "paper_order_dry_construction_risk_envelope_mega_report.json")
    source_rows = load_paper_order_candidates(dry_order_dir)
    fills = build_local_fills(source_rows, cfg)

    fills_path = output_dir / "local_paper_fill_records.csv"
    _write_csv(fills_path, [asdict(row) for row in fills])
    readbacks = readback_fills(fills_path)
    distribution = build_distribution(fills)
    gates = build_gates(dry_order_report, source_rows, fills, readbacks, cfg)

    _write_csv(output_dir / "local_paper_fill_readback.csv", [asdict(row) for row in readbacks])
    _write_csv(output_dir / "local_paper_fill_distribution.csv", [asdict(row) for row in distribution])
    _write_csv(output_dir / "local_paper_fill_safety_reconciliation.csv", [asdict(row) for row in gates])

    success_count = sum(1 for row in fills if row.fill_status == "LOCAL_PAPER_FILL_SIMULATED")
    readback_match_count = sum(1 for row in readbacks if row.readback_matched)
    reconciliation_diff_count = sum(1 for row in readbacks if row.reconciliation_status != "PASS")
    submit_violation_count = sum(1 for row in fills if row.paper_order_request_created or row.paper_order_submitted)
    real_order_violation_count = sum(1 for row in fills if row.real_order_request_created)

    critical_gate_fail_count = sum(1 for gate in gates if not gate.passed and gate.severity == "CRITICAL")
    high_gate_fail_count = sum(1 for gate in gates if not gate.passed and gate.severity == "HIGH")

    blockers: List[str] = []
    if critical_gate_fail_count:
        blockers.append("CRITICAL_LOCAL_PAPER_FILL_GATE_FAILURES_PRESENT")
    if high_gate_fail_count:
        blockers.append("HIGH_LOCAL_PAPER_FILL_GATE_FAILURES_PRESENT")
    if not dry_order_report:
        blockers.append("SOURCE_DRY_ORDER_REPORT_MISSING")
    if not source_rows:
        blockers.append("SOURCE_PAPER_ORDER_CANDIDATES_MISSING")

    passed = not blockers
    fees = [row.simulated_fee_usd for row in fills]
    slippage = [row.simulated_slippage_bps for row in fills]

    report = {
        "local_paper_fill_simulation_readback_mega_status": STATUS_COMPLETED,
        "local_paper_fill_simulation_readback_mega_decision": DECISION_READY if passed else DECISION_HELD,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "source_dry_order_report_loaded": bool(dry_order_report),
        "source_dry_order_decision": dry_order_report.get("paper_order_dry_construction_risk_envelope_mega_decision"),
        "source_paper_order_candidate_count": len(source_rows),
        "local_paper_fill_count": len(fills),
        "local_paper_fill_simulated_count": success_count,
        "local_paper_fill_success_share_percent": round(success_count / max(len(fills), 1) * 100.0, 10),
        "candidate_symbol_count": len(_counts(fills, "symbol")),
        "candidate_timeframe_count": len(_counts(fills, "timeframe")),
        "candidate_state_count": len(_counts(fills, "market_state")),
        "fill_readback_count": len(readbacks),
        "fill_readback_match_count": readback_match_count,
        "fill_readback_match_percent": round(readback_match_count / max(len(readbacks), 1) * 100.0, 10),
        "fill_reconciliation_diff_count": reconciliation_diff_count,
        "submit_violation_count": submit_violation_count,
        "real_order_violation_count": real_order_violation_count,
        "total_fill_notional_usd": round(sum(row.notional_usd for row in fills), 8),
        "total_simulated_fee_usd": round(sum(fees), 8),
        "avg_simulated_fee_usd": round(mean(fees), 8) if fees else 0.0,
        "median_simulated_fee_usd": round(median(fees), 8) if fees else 0.0,
        "avg_slippage_bps": round(mean(slippage), 8) if slippage else 0.0,
        "max_slippage_bps": round(max(slippage), 8) if slippage else 0.0,
        "fee_bps": cfg["fee_bps"],
        "slippage_bps": cfg["slippage_bps"],
        "local_paper_fill_records_created": True,
        "local_paper_fill_readback_created": True,
        "local_paper_fill_distribution_created": True,
        "local_paper_fill_safety_reconciliation_created": True,
        "local_paper_fill_simulation_passed": passed,
        "critical_gate_fail_count": critical_gate_fail_count,
        "high_gate_fail_count": high_gate_fail_count,
        "paper_fill_simulated": bool(fills),
        "paper_order_request_created": False,
        "paper_order_submitted": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        **NO_EXECUTION_FLAGS,
        "no_submit_preserved": True,
        "no_execution_preserved": True,
        "risk_final_authority": True,
        "next_paper_position_lifecycle_monitor_review_allowed": passed,
        "next_paper_order_submit_allowed": False,
        "next_real_order_allowed": False,
        "blocker_summary": sorted(set(blockers)),
    }

    _write_json(output_dir / "local_paper_fill_simulation_readback_mega_report.json", report)

    if progress:
        for key in [
            "local_paper_fill_simulation_readback_mega_status",
            "local_paper_fill_simulation_readback_mega_decision",
            "version",
            "source_dry_order_decision",
            "source_paper_order_candidate_count",
            "local_paper_fill_count",
            "local_paper_fill_simulated_count",
            "local_paper_fill_success_share_percent",
            "candidate_symbol_count",
            "candidate_timeframe_count",
            "candidate_state_count",
            "fill_readback_match_count",
            "fill_readback_match_percent",
            "fill_reconciliation_diff_count",
            "submit_violation_count",
            "real_order_violation_count",
            "total_fill_notional_usd",
            "total_simulated_fee_usd",
            "avg_slippage_bps",
            "max_slippage_bps",
            "paper_fill_simulated",
            "paper_order_request_created",
            "paper_order_submitted",
            "real_order_request_created",
            "real_order_submitted",
            "live_trading_enabled",
            "runtime_publish_allowed",
            "config_write_allowed",
            "local_paper_fill_simulation_passed",
            "critical_gate_fail_count",
            "high_gate_fail_count",
            "risk_final_authority",
            "next_paper_position_lifecycle_monitor_review_allowed",
            "next_paper_order_submit_allowed",
            "next_real_order_allowed",
            "blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")

    return report


def run_default_local_paper_fill_simulation_readback_mega(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_local_paper_fill_simulation_readback_mega(output_dir=output_dir, overwrite=overwrite, progress=progress)


def main() -> None:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--dry-order-dir", default=str(DEFAULT_DRY_ORDER_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    run_local_paper_fill_simulation_readback_mega(
        dry_order_dir=Path(args.dry_order_dir),
        output_dir=Path(args.output_dir),
        overwrite=args.overwrite,
        progress=args.progress,
    )


if __name__ == "__main__":
    main()
