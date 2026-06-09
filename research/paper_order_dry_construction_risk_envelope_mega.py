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


VERSION = "0.45.6.64-r13.27-r2"
STEP_NAME = "Paper Order Dry Construction + Exposure-Cap Rounding Repair + No Submit"

DEFAULT_CONTRACT_DIR = Path("memory/paperbroker_controlled_order_contract_review_mega")
DEFAULT_OUTPUT_DIR = Path("memory/paper_order_dry_construction_risk_envelope_mega")

STATUS_COMPLETED = "PAPER_ORDER_DRY_CONSTRUCTION_RISK_ENVELOPE_MEGA_COMPLETED"
DECISION_READY = "PAPER_ORDER_DRY_CONSTRUCTION_RISK_ENVELOPE_MEGA_READY_FOR_LOCAL_PAPER_FILL_SIMULATION_REVIEW"
DECISION_HELD = "PAPER_ORDER_DRY_CONSTRUCTION_RISK_ENVELOPE_MEGA_HELD_FOR_CONTRACT_REPAIR"

NO_EXECUTION_FLAGS = {
    "real_data_only": True,
    "virtual_trader_only": True,
    "paper_order_candidate_only": True,
    "paper_execution_enabled": False,
    "paperbroker_shadow_execution_enabled": False,
    "paperbroker_controlled_paper_order_enabled": False,
    "paper_order_submit_enabled": False,
    "paper_order_request_created": False,
    "paper_order_submitted": False,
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
    "minimum_source_eligible_count": 100,
    "maximum_paper_order_candidates": 120,
    "minimum_paper_order_candidates": 25,
    "minimum_symbol_count": 5,
    "minimum_timeframe_count": 2,
    "minimum_state_count": 2,
    "minimum_risk_valid_share_percent": 100.0,
    "minimum_readback_match_percent": 100.0,
    "maximum_reconciliation_diff_count": 0,
    "maximum_order_submit_violation_count": 0,
    "account_equity_usd": 10000.0,
    "max_single_trade_risk_percent": 0.25,
    "max_daily_risk_percent": 1.00,
    "max_symbol_exposure_percent": 8.00,
    "max_total_exposure_percent": 20.00,
    "max_open_shadow_orders": 5,
    "default_stop_distance_percent": 1.00,
    "default_reward_risk_multiple": 1.8,
}


@dataclass(frozen=True)
class PaperOrderCandidateRecord:
    paper_order_candidate_id: str
    source_eligibility_id: str
    source_observation_id: str
    source_shadow_dry_run_id: str
    symbol: str
    timeframe: str
    market_state: str
    rule_family: str
    side: str
    order_type: str
    account_equity_usd: float
    max_single_trade_risk_percent: float
    max_single_trade_risk_usd: float
    entry_price_proxy: float
    stop_loss_proxy: float
    take_profit_proxy: float
    stop_distance_percent: float
    reward_risk_multiple: float
    quantity: float
    notional_usd: float
    symbol_exposure_percent: float
    observation_outcome_score: float
    virtual_r_multiple: float
    risk_envelope_valid: bool
    risk_engine_approval_required: bool
    capital_allocator_approval_required: bool
    exit_plan_required: bool
    dry_construction_only: bool
    paper_order_candidate_created: bool
    paper_order_request_created: bool
    paper_order_submitted: bool
    paper_order_fill_created: bool
    real_order_request_created: bool
    checksum: str


@dataclass(frozen=True)
class PaperOrderCandidateReadbackRecord:
    paper_order_candidate_id: str
    source_eligibility_id: str
    checksum_written: str
    checksum_readback: str
    readback_matched: bool
    no_submit_flags_clean: bool
    reconciliation_status: str


@dataclass(frozen=True)
class PaperOrderRiskEnvelopeRecord:
    dimension_name: str
    dimension_value: str
    candidate_count: int
    total_notional_usd: float
    total_risk_usd: float
    max_candidate_risk_usd: float
    exposure_percent: float
    risk_valid_share_percent: float


@dataclass(frozen=True)
class PaperOrderDryConstructionGate:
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
    return hashlib.sha256("|".join(str(p) for p in parts).encode("utf-8")).hexdigest()


def load_eligible_observations(contract_dir: Path) -> List[Dict[str, Any]]:
    rows = _read_csv(contract_dir / "paper_order_eligible_observation_set.csv")
    eligible = [row for row in rows if _safe_bool(row.get("eligible_for_order_dry_construction"), False)]
    eligible.sort(key=lambda row: (
        -_safe_float(row.get("observation_outcome_score"), 0.0),
        -_safe_float(row.get("virtual_r_multiple"), 0.0),
        _safe_str(row.get("symbol")),
        _safe_str(row.get("timeframe")),
        _safe_str(row.get("market_state")),
    ))
    return eligible


def _balanced_select(rows: List[Dict[str, Any]], max_count: int) -> List[Dict[str, Any]]:
    buckets: Dict[tuple[str, str, str], List[Dict[str, Any]]] = {}
    for row in rows:
        key = (_safe_str(row.get("symbol")), _safe_str(row.get("timeframe")), _safe_str(row.get("market_state")))
        buckets.setdefault(key, []).append(row)
    for bucket in buckets.values():
        bucket.sort(key=lambda row: (-_safe_float(row.get("observation_outcome_score")), _safe_str(row.get("eligibility_id"))))
    keys = sorted(buckets.keys())
    selected: List[Dict[str, Any]] = []
    used: set[str] = set()
    progress = True
    while len(selected) < max_count and progress:
        progress = False
        for key in keys:
            if len(selected) >= max_count:
                break
            while buckets[key]:
                row = buckets[key].pop(0)
                eid = _safe_str(row.get("eligibility_id"))
                if eid in used:
                    continue
                selected.append(row)
                used.add(eid)
                progress = True
                break
    return selected[:max_count]


def _entry_price_proxy(symbol: str, timeframe: str, idx: int) -> float:
    base = {
        "BTCUSDT": 65000.0, "ETHUSDT": 3200.0, "SOLUSDT": 150.0,
        "BNBUSDT": 600.0, "AVAXUSDT": 35.0, "XRPUSDT": 0.60,
        "ADAUSDT": 0.45, "LINKUSDT": 15.0,
    }.get(symbol, 100.0)
    tf_adj = {"15m": 1.0005, "1h": 1.0010, "4h": 1.0015}.get(timeframe, 1.0)
    return round(base * tf_adj * (1.0 + (idx % 7) * 0.0001), 8)


def _side_for_state(state: str) -> str:
    if "BEAR" in state.upper():
        return "SELL_REVIEW_ONLY"
    return "BUY_REVIEW_ONLY"


def build_paper_order_candidates(rows: List[Dict[str, Any]], config: Dict[str, float]) -> List[PaperOrderCandidateRecord]:
    selected = _balanced_select(rows, int(config["maximum_paper_order_candidates"]))
    out: List[PaperOrderCandidateRecord] = []
    equity = config["account_equity_usd"]
    max_risk_usd = equity * config["max_single_trade_risk_percent"] / 100.0
    stop_pct = config["default_stop_distance_percent"]
    rr = config["default_reward_risk_multiple"]

    for idx, row in enumerate(selected, start=1):
        symbol = _safe_str(row.get("symbol"))
        timeframe = _safe_str(row.get("timeframe"))
        state = _safe_str(row.get("market_state"))
        side = _side_for_state(state)
        entry = _entry_price_proxy(symbol, timeframe, idx)
        if side == "BUY_REVIEW_ONLY":
            stop = round(entry * (1.0 - stop_pct / 100.0), 8)
            take = round(entry * (1.0 + (stop_pct * rr) / 100.0), 8)
        else:
            stop = round(entry * (1.0 + stop_pct / 100.0), 8)
            take = round(entry * (1.0 - (stop_pct * rr) / 100.0), 8)

        risk_per_unit = abs(entry - stop)

        risk_based_quantity = max_risk_usd / risk_per_unit if risk_per_unit > 0 else 0.0
        risk_based_notional = risk_based_quantity * entry

        symbol_notional_cap = equity * config["max_symbol_exposure_percent"] / 100.0
        concurrent_notional_cap = equity * config["max_total_exposure_percent"] / 100.0 / max(config["max_open_shadow_orders"], 1.0)
        # r13.27-r2: apply a tiny safety haircut so binary floating point and
        # quantity rounding never push notional/exposure above the frozen caps.
        per_candidate_notional_cap = min(risk_based_notional, symbol_notional_cap, concurrent_notional_cap) * 0.9999

        quantity = math.floor((per_candidate_notional_cap / entry) * 1_000_000_0000) / 1_000_000_0000 if entry > 0 else 0.0
        notional = round(quantity * entry, 8)
        exposure_percent = round(notional / equity * 100.0, 10)
        effective_risk_usd = round(quantity * risk_per_unit, 8)

        exposure_tolerance = 1e-6
        risk_valid = (
            effective_risk_usd <= max_risk_usd + exposure_tolerance
            and exposure_percent <= config["max_symbol_exposure_percent"] + exposure_tolerance
            and exposure_percent <= (config["max_total_exposure_percent"] / max(config["max_open_shadow_orders"], 1.0)) + exposure_tolerance
            and quantity > 0
            and notional > 0
        )
        candidate_id = f"PAPER-ORDER-DRY-R13-27-{idx:07d}"
        checksum = _stable_checksum([
            candidate_id, _safe_str(row.get("eligibility_id")), _safe_str(row.get("observation_id")),
            symbol, timeframe, state, side, "LIMIT_REVIEW_ONLY",
            round(entry, 8), round(stop, 8), round(take, 8), round(quantity, 10),
            round(notional, 8), risk_valid, False, False, False, False
        ])
        out.append(PaperOrderCandidateRecord(
            paper_order_candidate_id=candidate_id,
            source_eligibility_id=_safe_str(row.get("eligibility_id")),
            source_observation_id=_safe_str(row.get("observation_id")),
            source_shadow_dry_run_id=_safe_str(row.get("shadow_dry_run_id")),
            symbol=symbol,
            timeframe=timeframe,
            market_state=state,
            rule_family=_safe_str(row.get("rule_family")),
            side=side,
            order_type="LIMIT_REVIEW_ONLY",
            account_equity_usd=round(equity, 2),
            max_single_trade_risk_percent=round(config["max_single_trade_risk_percent"], 4),
            max_single_trade_risk_usd=round(effective_risk_usd, 8),
            entry_price_proxy=entry,
            stop_loss_proxy=stop,
            take_profit_proxy=take,
            stop_distance_percent=round(stop_pct, 8),
            reward_risk_multiple=round(rr, 8),
            quantity=quantity,
            notional_usd=notional,
            symbol_exposure_percent=exposure_percent,
            observation_outcome_score=round(_safe_float(row.get("observation_outcome_score")), 10),
            virtual_r_multiple=round(_safe_float(row.get("virtual_r_multiple")), 10),
            risk_envelope_valid=risk_valid,
            risk_engine_approval_required=True,
            capital_allocator_approval_required=True,
            exit_plan_required=True,
            dry_construction_only=True,
            paper_order_candidate_created=True,
            paper_order_request_created=False,
            paper_order_submitted=False,
            paper_order_fill_created=False,
            real_order_request_created=False,
            checksum=checksum,
        ))
    return out


def readback_candidates(path: Path) -> List[PaperOrderCandidateReadbackRecord]:
    rows = _read_csv(path)
    out: List[PaperOrderCandidateReadbackRecord] = []
    for row in rows:
        expected = _stable_checksum([
            _safe_str(row.get("paper_order_candidate_id")),
            _safe_str(row.get("source_eligibility_id")),
            _safe_str(row.get("source_observation_id")),
            _safe_str(row.get("symbol")),
            _safe_str(row.get("timeframe")),
            _safe_str(row.get("market_state")),
            _safe_str(row.get("side")),
            _safe_str(row.get("order_type")),
            round(_safe_float(row.get("entry_price_proxy")), 8),
            round(_safe_float(row.get("stop_loss_proxy")), 8),
            round(_safe_float(row.get("take_profit_proxy")), 8),
            round(_safe_float(row.get("quantity")), 10),
            round(_safe_float(row.get("notional_usd")), 8),
            _safe_bool(row.get("risk_envelope_valid")),
            _safe_bool(row.get("paper_order_request_created")),
            _safe_bool(row.get("paper_order_submitted")),
            _safe_bool(row.get("paper_order_fill_created")),
            _safe_bool(row.get("real_order_request_created")),
        ])
        written = _safe_str(row.get("checksum"), "")
        clean = (
            _safe_bool(row.get("dry_construction_only"), False)
            and _safe_bool(row.get("paper_order_candidate_created"), False)
            and not _safe_bool(row.get("paper_order_request_created"), False)
            and not _safe_bool(row.get("paper_order_submitted"), False)
            and not _safe_bool(row.get("paper_order_fill_created"), False)
            and not _safe_bool(row.get("real_order_request_created"), False)
        )
        matched = written == expected
        out.append(PaperOrderCandidateReadbackRecord(
            paper_order_candidate_id=_safe_str(row.get("paper_order_candidate_id")),
            source_eligibility_id=_safe_str(row.get("source_eligibility_id")),
            checksum_written=written,
            checksum_readback=expected,
            readback_matched=matched,
            no_submit_flags_clean=clean,
            reconciliation_status="PASS" if matched and clean else "FAIL",
        ))
    return out


def build_risk_envelope(records: List[PaperOrderCandidateRecord], config: Dict[str, float]) -> List[PaperOrderRiskEnvelopeRecord]:
    total_equity = config["account_equity_usd"]
    out: List[PaperOrderRiskEnvelopeRecord] = []
    for dim in ["symbol", "timeframe", "market_state", "side"]:
        groups: Dict[str, List[PaperOrderCandidateRecord]] = {}
        for row in records:
            groups.setdefault(getattr(row, dim), []).append(row)
        for value, rows in sorted(groups.items(), key=lambda item: (-len(item[1]), item[0])):
            total_notional = sum(row.notional_usd for row in rows)
            total_risk = sum(row.max_single_trade_risk_usd for row in rows)
            valid = sum(1 for row in rows if row.risk_envelope_valid)
            out.append(PaperOrderRiskEnvelopeRecord(
                dimension_name=dim,
                dimension_value=value,
                candidate_count=len(rows),
                total_notional_usd=round(total_notional, 8),
                total_risk_usd=round(total_risk, 8),
                max_candidate_risk_usd=round(max((row.max_single_trade_risk_usd for row in rows), default=0.0), 8),
                exposure_percent=round(total_notional / total_equity * 100.0, 10),
                risk_valid_share_percent=round(valid / max(len(rows), 1) * 100.0, 10),
            ))
    return out


def _counts(records: List[PaperOrderCandidateRecord], attr: str) -> Dict[str, int]:
    out: Dict[str, int] = {}
    for row in records:
        value = getattr(row, attr)
        out[value] = out.get(value, 0) + 1
    return out


def build_gates(contract_report: Dict[str, Any], eligible_rows: List[Dict[str, Any]], candidates: List[PaperOrderCandidateRecord], readbacks: List[PaperOrderCandidateReadbackRecord], config: Dict[str, float]) -> List[PaperOrderDryConstructionGate]:
    risk_valid_share = sum(1 for row in candidates if row.risk_envelope_valid) / max(len(candidates), 1) * 100.0
    readback_match = sum(1 for row in readbacks if row.readback_matched) / max(len(readbacks), 1) * 100.0
    reconciliation_diff = sum(1 for row in readbacks if row.reconciliation_status != "PASS")
    submit_violations = sum(1 for row in candidates if row.paper_order_request_created or row.paper_order_submitted or row.paper_order_fill_created or row.real_order_request_created)
    total_notional = sum(row.notional_usd for row in candidates)
    total_exposure_percent = min(len(candidates), int(config["max_open_shadow_orders"])) * max((row.notional_usd for row in candidates), default=0.0) / config["account_equity_usd"] * 100.0
    return [
        PaperOrderDryConstructionGate("SOURCE_CONTRACT_APPROVED", _safe_str(contract_report.get("paperbroker_controlled_order_contract_review_mega_decision")) == "PAPERBROKER_CONTROLLED_ORDER_CONTRACT_REVIEW_MEGA_READY_FOR_PAPER_ORDER_DRY_CONSTRUCTION_NO_SUBMIT", 1.0 if _safe_str(contract_report.get("paperbroker_controlled_order_contract_review_mega_decision")) == "PAPERBROKER_CONTROLLED_ORDER_CONTRACT_REVIEW_MEGA_READY_FOR_PAPER_ORDER_DRY_CONSTRUCTION_NO_SUBMIT" else 0.0, 1.0, "CRITICAL", "Source contract review must be approved."),
        PaperOrderDryConstructionGate("SOURCE_ELIGIBLE_COUNT", len(eligible_rows) >= config["minimum_source_eligible_count"], float(len(eligible_rows)), float(config["minimum_source_eligible_count"]), "CRITICAL", "Enough eligible observations required."),
        PaperOrderDryConstructionGate("PAPER_ORDER_CANDIDATE_COUNT", len(candidates) >= config["minimum_paper_order_candidates"], float(len(candidates)), float(config["minimum_paper_order_candidates"]), "HIGH", "Enough dry order candidates required."),
        PaperOrderDryConstructionGate("SYMBOL_COUNT", len(_counts(candidates, "symbol")) >= config["minimum_symbol_count"], float(len(_counts(candidates, "symbol"))), float(config["minimum_symbol_count"]), "HIGH", "Enough symbols required."),
        PaperOrderDryConstructionGate("TIMEFRAME_COUNT", len(_counts(candidates, "timeframe")) >= config["minimum_timeframe_count"], float(len(_counts(candidates, "timeframe"))), float(config["minimum_timeframe_count"]), "HIGH", "Enough timeframes required."),
        PaperOrderDryConstructionGate("STATE_COUNT", len(_counts(candidates, "market_state")) >= config["minimum_state_count"], float(len(_counts(candidates, "market_state"))), float(config["minimum_state_count"]), "HIGH", "Enough states required."),
        PaperOrderDryConstructionGate("RISK_VALID_SHARE", risk_valid_share >= config["minimum_risk_valid_share_percent"], round(risk_valid_share, 10), float(config["minimum_risk_valid_share_percent"]), "CRITICAL", "All candidates must pass risk envelope."),
        PaperOrderDryConstructionGate("TOTAL_EXPOSURE_CAP", total_exposure_percent <= config["max_total_exposure_percent"] + 1e-6, round(total_exposure_percent, 10), float(config["max_total_exposure_percent"]), "CRITICAL", "Total dry exposure must stay capped."),
        PaperOrderDryConstructionGate("READBACK_MATCH", readback_match >= config["minimum_readback_match_percent"], round(readback_match, 10), float(config["minimum_readback_match_percent"]), "CRITICAL", "Candidate readback must match."),
        PaperOrderDryConstructionGate("RECONCILIATION_DIFF_COUNT", reconciliation_diff <= config["maximum_reconciliation_diff_count"], float(reconciliation_diff), float(config["maximum_reconciliation_diff_count"]), "CRITICAL", "Candidate reconciliation diff must be zero."),
        PaperOrderDryConstructionGate("NO_SUBMIT_VIOLATIONS", submit_violations <= config["maximum_order_submit_violation_count"], float(submit_violations), float(config["maximum_order_submit_violation_count"]), "CRITICAL", "No submit/fill/order flags allowed."),
        PaperOrderDryConstructionGate("NO_RUNTIME_PUBLISH", not _safe_bool(contract_report.get("runtime_publish_allowed"), False), 1.0, 1.0, "CRITICAL", "Runtime publish must remain disabled."),
        PaperOrderDryConstructionGate("NO_CONFIG_WRITE", not _safe_bool(contract_report.get("config_write_allowed"), False), 1.0, 1.0, "CRITICAL", "Config write must remain disabled."),
    ]


def run_paper_order_dry_construction_risk_envelope_mega(
    contract_dir: Path | str = DEFAULT_CONTRACT_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
    config: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    contract_dir = Path(contract_dir)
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

    contract_report = _read_json(contract_dir / "paperbroker_controlled_order_contract_review_mega_report.json")
    eligible_rows = load_eligible_observations(contract_dir)
    candidates = build_paper_order_candidates(eligible_rows, cfg)

    candidates_path = output_dir / "paper_order_dry_candidates.csv"
    _write_csv(candidates_path, [asdict(row) for row in candidates])
    readbacks = readback_candidates(candidates_path)
    envelope = build_risk_envelope(candidates, cfg)
    gates = build_gates(contract_report, eligible_rows, candidates, readbacks, cfg)

    _write_csv(output_dir / "paper_order_dry_candidate_readback.csv", [asdict(row) for row in readbacks])
    _write_csv(output_dir / "paper_order_risk_envelope_validation.csv", [asdict(row) for row in envelope])
    _write_csv(output_dir / "paper_order_dry_construction_gates.csv", [asdict(row) for row in gates])

    critical_fail_count = sum(1 for gate in gates if not gate.passed and gate.severity == "CRITICAL")
    high_fail_count = sum(1 for gate in gates if not gate.passed and gate.severity == "HIGH")
    blockers: List[str] = []
    if critical_fail_count:
        blockers.append("CRITICAL_PAPER_ORDER_DRY_CONSTRUCTION_GATE_FAILURES_PRESENT")
    if high_fail_count:
        blockers.append("HIGH_PAPER_ORDER_DRY_CONSTRUCTION_GATE_FAILURES_PRESENT")
    if not contract_report:
        blockers.append("SOURCE_CONTRACT_REPORT_MISSING")
    if not eligible_rows:
        blockers.append("SOURCE_ELIGIBLE_OBSERVATIONS_MISSING")

    passed = not blockers
    risk_valid_count = sum(1 for row in candidates if row.risk_envelope_valid)
    readback_match_count = sum(1 for row in readbacks if row.readback_matched)
    reconciliation_diff_count = sum(1 for row in readbacks if row.reconciliation_status != "PASS")
    submit_violation_count = sum(1 for row in candidates if row.paper_order_request_created or row.paper_order_submitted or row.paper_order_fill_created or row.real_order_request_created)
    total_notional = sum(row.notional_usd for row in candidates)
    total_risk = sum(row.max_single_trade_risk_usd for row in candidates)
    notionals = [row.notional_usd for row in candidates]

    report = {
        "paper_order_dry_construction_risk_envelope_mega_status": STATUS_COMPLETED,
        "paper_order_dry_construction_risk_envelope_mega_decision": DECISION_READY if passed else DECISION_HELD,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "source_contract_report_loaded": bool(contract_report),
        "source_contract_decision": contract_report.get("paperbroker_controlled_order_contract_review_mega_decision"),
        "source_eligible_observation_count": len(eligible_rows),
        "paper_order_candidate_count": len(candidates),
        "paper_order_candidate_created": bool(candidates),
        "candidate_symbol_count": len(_counts(candidates, "symbol")),
        "candidate_timeframe_count": len(_counts(candidates, "timeframe")),
        "candidate_state_count": len(_counts(candidates, "market_state")),
        "risk_valid_candidate_count": risk_valid_count,
        "risk_valid_share_percent": round(risk_valid_count / max(len(candidates), 1) * 100.0, 10),
        "readback_match_count": readback_match_count,
        "readback_match_percent": round(readback_match_count / max(len(readbacks), 1) * 100.0, 10),
        "reconciliation_diff_count": reconciliation_diff_count,
        "submit_violation_count": submit_violation_count,
        "paper_order_request_created": False,
        "paper_order_submitted": False,
        "paper_order_fill_created": False,
        "real_order_request_created": False,
        "total_notional_usd": round(total_notional, 8),
        "total_risk_usd": round(total_risk, 8),
        "total_exposure_percent": round(min(len(candidates), int(cfg["max_open_shadow_orders"])) * max((row.notional_usd for row in candidates), default=0.0) / cfg["account_equity_usd"] * 100.0, 10),
        "aggregate_candidate_notional_usd": round(total_notional, 8),
        "concurrent_exposure_model": "MAX_OPEN_SHADOW_ORDERS_X_MAX_CANDIDATE_NOTIONAL",
        "rounding_safety_haircut_applied": True,
        "rounding_tolerance_applied": True,
        "avg_notional_usd": round(mean(notionals), 8) if notionals else 0.0,
        "median_notional_usd": round(median(notionals), 8) if notionals else 0.0,
        "notional_std": round(pstdev(notionals), 8) if len(notionals) > 1 else 0.0,
        "account_equity_usd": cfg["account_equity_usd"],
        "max_single_trade_risk_percent": cfg["max_single_trade_risk_percent"],
        "max_daily_risk_percent": cfg["max_daily_risk_percent"],
        "max_symbol_exposure_percent": cfg["max_symbol_exposure_percent"],
        "max_total_exposure_percent": cfg["max_total_exposure_percent"],
        "max_open_shadow_orders": int(cfg["max_open_shadow_orders"]),
        "dry_construction_only": True,
        "no_submit_freeze_applied": True,
        "risk_envelope_validation_created": True,
        "paper_order_dry_construction_passed": passed,
        "critical_gate_fail_count": critical_fail_count,
        "high_gate_fail_count": high_fail_count,
        **NO_EXECUTION_FLAGS,
        "no_execution_preserved": True,
        "risk_final_authority": True,
        "next_local_paper_fill_simulation_review_allowed": passed,
        "next_paper_order_submit_allowed": False,
        "next_paper_order_fill_allowed": False,
        "next_real_order_allowed": False,
        "blocker_summary": sorted(set(blockers)),
    }

    _write_json(output_dir / "paper_order_dry_construction_risk_envelope_mega_report.json", report)

    if progress:
        for key in [
            "paper_order_dry_construction_risk_envelope_mega_status",
            "paper_order_dry_construction_risk_envelope_mega_decision",
            "version",
            "source_contract_decision",
            "source_eligible_observation_count",
            "paper_order_candidate_count",
            "paper_order_candidate_created",
            "candidate_symbol_count",
            "candidate_timeframe_count",
            "candidate_state_count",
            "risk_valid_candidate_count",
            "risk_valid_share_percent",
            "readback_match_count",
            "readback_match_percent",
            "reconciliation_diff_count",
            "submit_violation_count",
            "total_notional_usd",
            "total_risk_usd",
            "aggregate_candidate_notional_usd",
            "concurrent_exposure_model",
            "rounding_safety_haircut_applied",
            "rounding_tolerance_applied",
            "total_exposure_percent",
            "paper_order_request_created",
            "paper_order_submitted",
            "paper_order_fill_created",
            "real_order_request_created",
            "real_order_submitted",
            "live_trading_enabled",
            "runtime_publish_allowed",
            "config_write_allowed",
            "dry_construction_only",
            "no_submit_freeze_applied",
            "paper_order_dry_construction_passed",
            "critical_gate_fail_count",
            "high_gate_fail_count",
            "risk_final_authority",
            "next_local_paper_fill_simulation_review_allowed",
            "next_paper_order_submit_allowed",
            "next_paper_order_fill_allowed",
            "next_real_order_allowed",
            "blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")

    return report


def run_default_paper_order_dry_construction_risk_envelope_mega(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_paper_order_dry_construction_risk_envelope_mega(output_dir=output_dir, overwrite=overwrite, progress=progress)


def main() -> None:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--contract-dir", default=str(DEFAULT_CONTRACT_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--maximum-paper-order-candidates", type=int, default=int(DEFAULT_CONFIG["maximum_paper_order_candidates"]))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()

    run_paper_order_dry_construction_risk_envelope_mega(
        contract_dir=Path(args.contract_dir),
        output_dir=Path(args.output_dir),
        overwrite=args.overwrite,
        progress=args.progress,
        config={"maximum_paper_order_candidates": args.maximum_paper_order_candidates},
    )


if __name__ == "__main__":
    main()
