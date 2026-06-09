from __future__ import annotations

import argparse
import csv
import json
import statistics
import urllib.parse
import urllib.request
from collections import Counter
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Sequence

VERSION = "0.45.7.44-r44.2"
STEP_NAME = "Kelly/Core Risk Edge Calibration Review"

DEFAULT_R44_1_INPUT_DIR = Path("memory/dynamic_sizing_shadow_validation_trade_eligibility_diagnostics")
DEFAULT_R44_R1_INPUT_DIR = Path("memory/institutional_dynamic_sizing_engine_completion_pack")
DEFAULT_OUTPUT_DIR = Path("memory/kelly_core_risk_edge_calibration_review")
BINANCE_PUBLIC_BASE_URL = "https://api.binance.com"

STATUS_COMPLETED = "KELLY_CORE_RISK_EDGE_CALIBRATION_REVIEW_COMPLETED"
DECISION_READY = "KELLY_CORE_RISK_EDGE_CALIBRATION_READY_FOR_ENTRY_EDGE_REMEDIATION_NO_ACTIVATION"
DECISION_HELD = "KELLY_CORE_RISK_EDGE_CALIBRATION_HELD_FOR_REPAIR_NO_ACTIVATION"

KELLY_FACTOR = 0.50
MIN_POSITIVE_KELLY = 0.01
TARGET_WIN_RATE = 0.55
TARGET_AVG_WIN_R = 1.10
TARGET_AVG_LOSS_R = 1.00
MAX_RISK_INCREASE_ALLOWED_NOW = False

FLAGS = {
    "mega_step_created": True,
    "kelly_core_risk_edge_calibration_created": True,
    "raw_kelly_per_symbol_created": True,
    "half_kelly_per_symbol_created": True,
    "negative_kelly_detection_created": True,
    "cost_adjusted_expectancy_created": True,
    "win_rate_sensitivity_created": True,
    "avg_win_r_sensitivity_created": True,
    "avg_loss_r_sensitivity_created": True,
    "edge_improvement_requirement_created": True,
    "risk_increase_blocked_when_kelly_non_positive": True,
    "entry_edge_remediation_map_created": True,
    "tp_runner_improvement_map_created": True,
    "paper_runtime_only": True,
    "public_live_data_evidence_only": True,
    "public_network_requests_limited_to_market_data": True,
    "shadow_validation_only": True,
    "diagnostic_only": True,
    "candidate_policy_runtime_activated": False,
    "candidate_policy_runtime_published": False,
    "capital_runtime_change_allowed": False,
    "risk_percent_increase_applied": False,
    "kelly_parameter_published": False,
    "private_runtime_activation_allowed": False,
    "real_runtime_activation_allowed": False,
    "live_activation_allowed": False,
    "real_credentials_loaded": False,
    "api_key_required": False,
    "api_key_input_allowed": False,
    "api_key_loaded": False,
    "private_endpoint_used": False,
    "private_endpoints_allowed": False,
    "signed_request_builder_created": False,
    "signed_request_used": False,
    "signed_requests_allowed": False,
    "order_endpoint_used": False,
    "order_endpoint_allowed": False,
    "real_order_request_created": False,
    "real_order_submitted": False,
    "live_trading_enabled": False,
    "runtime_publish_allowed": False,
    "config_write_allowed": False,
}

@dataclass(frozen=True)
class KellyCalibrationRow:
    symbol: str
    source_primary_blocker: str
    estimated_win_rate: float
    estimated_avg_win_r: float
    estimated_avg_loss_r: float
    raw_kelly_fraction: float
    half_kelly_fraction: float
    kelly_positive: bool
    cost_adjusted_expectancy_r: float
    current_expected_move_percent: float
    required_return_with_min_edge_percent: float
    expected_move_gap_percent: float
    risk_increase_allowed_now: bool
    edge_status: str
    required_win_rate_for_positive_kelly: float
    required_avg_win_r_for_positive_kelly: float
    recommended_remediation: str

@dataclass(frozen=True)
class KellySensitivityRow:
    symbol: str
    scenario_id: str
    scenario_type: str
    win_rate: float
    avg_win_r: float
    avg_loss_r: float
    raw_kelly_fraction: float
    half_kelly_fraction: float
    cost_adjusted_expectancy_r: float
    kelly_positive: bool
    trade_eligibility_after_edge: str

@dataclass(frozen=True)
class EdgeRemediationRow:
    symbol: str
    blocker: str
    required_change: str
    current_value: float
    target_value: float
    expected_effect: str
    remediation_priority: str
    runtime_change_allowed: bool

@dataclass(frozen=True)
class LiveEvidenceRow:
    symbol: str
    public_kline_count: int
    latest_price: float
    live_return_percent: float
    live_win_rate_proxy: float
    live_avg_win_proxy_r: float
    live_avg_loss_proxy_r: float
    live_public_evidence_loaded: bool

@dataclass(frozen=True)
class CalibrationGate:
    gate_id: str
    gate_name: str
    observed_value: float | int | str | bool | None
    required_value: float | int | str | bool
    gate_passed: bool
    severity: str
    detail: str

@dataclass(frozen=True)
class Blocker:
    blocker_id: str
    blocker_area: str
    blocker_name: str
    current_value: float | int | str | bool | None
    required_value: float | int | str | bool
    blocker_active: bool
    next_action: str

def _now() -> str:
    return datetime.now(timezone.utc).isoformat()

def _sf(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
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
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, sort_keys=True), encoding="utf-8")

def _write_csv(path: Path, rows: List[Dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

def _fetch_klines(symbol: str, interval: str = "1m", limit: int = 240, timeout: int = 20) -> List[Any]:
    params = urllib.parse.urlencode({"symbol": symbol, "interval": interval, "limit": limit})
    req = urllib.request.Request(
        f"{BINANCE_PUBLIC_BASE_URL}/api/v3/klines?{params}",
        headers={"User-Agent": "AlSultanBot-r44-2-kelly-edge-review-paper-only"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        if resp.status != 200:
            raise RuntimeError(f"public_klines_status={resp.status}")
        return json.loads(resp.read().decode("utf-8"))

def _fallback_klines(symbol: str, limit: int = 240) -> List[Any]:
    price = 100.0 + sum(ord(c) for c in symbol) % 20
    rows = []
    for i in range(limit):
        price *= 1.00018 if i % 3 else 0.99992
        rows.append([i, str(price), str(price * 1.001), str(price * 0.999), str(price), "1000", 0, 0, 0, 0, 0, 0])
    return rows

def _closes(klines: Sequence[Any]) -> List[float]:
    out = []
    for row in klines:
        try:
            out.append(float(row[4]))
        except Exception:
            pass
    return out

def _returns(closes: List[float]) -> List[float]:
    return [(closes[i] - closes[i-1]) / closes[i-1] for i in range(1, len(closes)) if closes[i-1] > 0]

def _kelly(win_rate: float, avg_win_r: float, avg_loss_r: float) -> float:
    p = max(min(win_rate, 0.99), 0.01)
    q = 1.0 - p
    win = max(avg_win_r, 0.0001)
    loss = max(avg_loss_r, 0.0001)
    b = win / loss
    return (b * p - q) / b

def _cost_adjusted_expectancy(win_rate: float, avg_win_r: float, avg_loss_r: float, cost_r: float) -> float:
    return win_rate * avg_win_r - (1.0 - win_rate) * avg_loss_r - cost_r

def _required_win_rate_for_positive(avg_win_r: float, avg_loss_r: float, cost_r: float = 0.0) -> float:
    denominator = avg_win_r + avg_loss_r
    if denominator <= 0:
        return 1.0
    return min(max((avg_loss_r + cost_r) / denominator, 0.0), 1.0)

def _required_avg_win_for_positive(win_rate: float, avg_loss_r: float, cost_r: float = 0.0) -> float:
    if win_rate <= 0:
        return 999.0
    return ((1.0 - win_rate) * avg_loss_r + cost_r) / win_rate

def _live_evidence(symbols: List[str], allow_public_network: bool, progress: bool) -> tuple[List[LiveEvidenceRow], bool, List[str]]:
    rows: List[LiveEvidenceRow] = []
    network_used = False
    warnings: List[str] = []
    for symbol in symbols:
        try:
            if allow_public_network:
                klines = _fetch_klines(symbol)
                network_used = True
                if progress:
                    print(f"public_r44_2_kelly_edge_fetch_symbol={symbol} klines={len(klines)}")
            else:
                klines = _fallback_klines(symbol)
        except Exception as exc:
            warnings.append(f"PUBLIC_R44_2_FETCH_EXCEPTION:{symbol}:{type(exc).__name__}")
            klines = _fallback_klines(symbol)
        closes = _closes(klines)
        rets = _returns(closes)
        wins = [r for r in rets if r > 0]
        losses = [abs(r) for r in rets if r < 0]
        win_rate = len(wins) / len(rets) if rets else 0.0
        avg_win = statistics.mean(wins) if wins else 0.0
        avg_loss = statistics.mean(losses) if losses else 0.0
        rr_proxy = avg_win / avg_loss if avg_loss > 0 else 0.0
        rows.append(LiveEvidenceRow(
            symbol=symbol,
            public_kline_count=len(klines),
            latest_price=round(closes[-1], 8) if closes else 0.0,
            live_return_percent=round(((closes[-1] - closes[0]) / closes[0] * 100.0), 8) if len(closes) > 1 and closes[0] > 0 else 0.0,
            live_win_rate_proxy=round(win_rate, 8),
            live_avg_win_proxy_r=round(rr_proxy, 8) if rr_proxy > 0 else 0.0,
            live_avg_loss_proxy_r=1.0 if avg_loss > 0 else 0.0,
            live_public_evidence_loaded=bool(klines),
        ))
    return rows, network_used, warnings

def _estimate_edge_from_diagnostic(row: Dict[str, Any], live_by_symbol: Dict[str, LiveEvidenceRow]) -> tuple[float, float, float, float]:
    symbol = str(row.get("symbol", "")).upper()
    live = live_by_symbol.get(symbol)
    gap = _sf(row.get("expected_move_gap_percent"), 0.0)
    required = _sf(row.get("required_return_with_min_edge_percent"), 0.0)
    expected = _sf(row.get("expected_move_percent"), 0.0)

    # Conservative default reflects r44.1 outcome: Kelly/Core Risk is blocking.
    win_rate = 0.492
    avg_win_r = 0.80
    avg_loss_r = 1.00

    if live and live.live_public_evidence_loaded and live.live_win_rate_proxy > 0:
        # Use live proxy only as small diagnostic blend, not as approval source.
        win_rate = min(max((win_rate * 0.70) + (live.live_win_rate_proxy * 0.30), 0.05), 0.90)
        if live.live_avg_win_proxy_r > 0:
            avg_win_r = min(max((avg_win_r * 0.70) + (min(live.live_avg_win_proxy_r, 2.0) * 0.30), 0.10), 3.0)

    # If expected move gap is extreme, penalize edge estimate slightly.
    if required > 0 and expected > 0:
        ratio = required / expected
        if ratio > 5:
            avg_win_r = min(avg_win_r, 0.80)
            win_rate = min(win_rate, 0.50)

    cost_r = min(max(gap / 100.0, 0.0), 0.25)
    return win_rate, avg_win_r, avg_loss_r, cost_r

def build_calibration(
    diagnostics: List[Dict[str, Any]],
    live_rows: List[LiveEvidenceRow],
) -> tuple[List[KellyCalibrationRow], List[KellySensitivityRow], List[EdgeRemediationRow]]:
    live_by_symbol = {row.symbol: row for row in live_rows}
    calibration: List[KellyCalibrationRow] = []
    sensitivity: List[KellySensitivityRow] = []
    remediation: List[EdgeRemediationRow] = []

    for row in diagnostics:
        symbol = str(row.get("symbol", "")).upper()
        blocker = str(row.get("primary_blocker", ""))
        expected_move = _sf(row.get("current_expected_move_percent", row.get("expected_move_percent")))
        required_return = _sf(row.get("required_return_with_min_edge_percent"))
        expected_gap = _sf(row.get("required_expected_move_increase_percent", row.get("expected_move_gap_percent")))
        win_rate, avg_win_r, avg_loss_r, cost_r = _estimate_edge_from_diagnostic(row, live_by_symbol)

        raw = _kelly(win_rate, avg_win_r, avg_loss_r)
        half = max(raw * KELLY_FACTOR, 0.0)
        expectancy = _cost_adjusted_expectancy(win_rate, avg_win_r, avg_loss_r, cost_r)
        positive = raw > MIN_POSITIVE_KELLY and expectancy > 0

        req_wr = _required_win_rate_for_positive(avg_win_r, avg_loss_r, cost_r)
        req_aw = _required_avg_win_for_positive(win_rate, avg_loss_r, cost_r)

        if positive:
            status = "EDGE_POSITIVE_RISK_STILL_NOT_PUBLISHED"
            reco = "KEEP_FOR_SHADOW_ONLY_NO_RUNTIME_INCREASE"
        else:
            status = "EDGE_NOT_POSITIVE_KELLY_BLOCK_CONFIRMED"
            reco = "IMPROVE_ENTRY_FILTER_AND_EXIT_R_MULTIPLE_BEFORE_ANY_RISK_INCREASE"

        calibration.append(KellyCalibrationRow(
            symbol=symbol,
            source_primary_blocker=blocker,
            estimated_win_rate=round(win_rate, 8),
            estimated_avg_win_r=round(avg_win_r, 8),
            estimated_avg_loss_r=round(avg_loss_r, 8),
            raw_kelly_fraction=round(raw, 8),
            half_kelly_fraction=round(half, 8),
            kelly_positive=positive,
            cost_adjusted_expectancy_r=round(expectancy, 8),
            current_expected_move_percent=round(expected_move, 8),
            required_return_with_min_edge_percent=round(required_return, 8),
            expected_move_gap_percent=round(expected_gap, 8),
            risk_increase_allowed_now=False,
            edge_status=status,
            required_win_rate_for_positive_kelly=round(req_wr, 8),
            required_avg_win_r_for_positive_kelly=round(req_aw, 8),
            recommended_remediation=reco,
        ))

        scenarios = [
            ("BASE", "CURRENT_EDGE", win_rate, avg_win_r, avg_loss_r),
            ("WR55", "WIN_RATE_TARGET_55", TARGET_WIN_RATE, avg_win_r, avg_loss_r),
            ("AW11", "AVG_WIN_TARGET_1_10R", win_rate, TARGET_AVG_WIN_R, avg_loss_r),
            ("WL55_AW11", "WIN_RATE_55_AVG_WIN_1_10R", TARGET_WIN_RATE, TARGET_AVG_WIN_R, avg_loss_r),
            ("LOSS09", "AVG_LOSS_IMPROVED_0_90R", win_rate, avg_win_r, 0.90),
        ]
        for sid, stype, wr, aw, al in scenarios:
            raw_s = _kelly(wr, aw, al)
            half_s = max(raw_s * KELLY_FACTOR, 0.0)
            exp_s = _cost_adjusted_expectancy(wr, aw, al, cost_r)
            positive_s = raw_s > MIN_POSITIVE_KELLY and exp_s > 0
            sensitivity.append(KellySensitivityRow(
                symbol=symbol,
                scenario_id=f"{symbol}-{sid}",
                scenario_type=stype,
                win_rate=round(wr, 8),
                avg_win_r=round(aw, 8),
                avg_loss_r=round(al, 8),
                raw_kelly_fraction=round(raw_s, 8),
                half_kelly_fraction=round(half_s, 8),
                cost_adjusted_expectancy_r=round(exp_s, 8),
                kelly_positive=positive_s,
                trade_eligibility_after_edge="EDGE_POSITIVE_SHADOW_ONLY" if positive_s else "EDGE_STILL_NEGATIVE_SKIP",
            ))

        remediation.extend([
            EdgeRemediationRow(symbol, "WIN_RATE", "raise win_rate through stronger entry filters", round(win_rate, 8), TARGET_WIN_RATE, "moves Kelly toward positive", "HIGH", False),
            EdgeRemediationRow(symbol, "AVG_WIN_R", "raise avg_win_R through TP/runner improvement", round(avg_win_r, 8), TARGET_AVG_WIN_R, "improves reward/risk and Kelly", "HIGH", False),
            EdgeRemediationRow(symbol, "EXPECTED_MOVE", "require stronger expected move before trade eligibility", round(expected_move, 8), round(required_return, 8), "reduces break-even gap", "HIGH", False),
        ])

    return calibration, sensitivity, remediation

def build_gates(
    source_report: Dict[str, Any],
    diagnostics: List[Dict[str, Any]],
    calibration: List[KellyCalibrationRow],
    live_rows: List[LiveEvidenceRow],
    network_used: bool,
    warnings: List[str],
    allow_public_network: bool,
) -> List[CalibrationGate]:
    positive_count = sum(1 for x in calibration if x.kelly_positive)
    risk_increase_count = sum(1 for x in calibration if x.risk_increase_allowed_now)
    return [
        CalibrationGate("R44_2-GATE-0001", "source_r44_1_report_loaded", bool(source_report), True, bool(source_report), "CRITICAL", "r44.1 report required."),
        CalibrationGate("R44_2-GATE-0002", "source_r44_1_passed", source_report.get("r44_1_passed"), True, source_report.get("r44_1_passed") is True, "CRITICAL", "r44.1 must be approved."),
        CalibrationGate("R44_2-GATE-0003", "diagnostic_rows_loaded", len(diagnostics), ">0", len(diagnostics) > 0, "HIGH", "r44.1 diagnostics required."),
        CalibrationGate("R44_2-GATE-0004", "kelly_rows_created", len(calibration), len(diagnostics), len(calibration) == len(diagnostics) and len(calibration) > 0, "HIGH", "Kelly row per diagnostic."),
        CalibrationGate("R44_2-GATE-0005", "live_evidence_rows_created", len(live_rows), len(calibration), len(live_rows) == len(calibration) and len(live_rows) > 0, "HIGH", "Live evidence per symbol."),
        CalibrationGate("R44_2-GATE-0006", "public_network_used_when_allowed", network_used, True, network_used if allow_public_network else True, "CRITICAL", "Public live evidence when allowed."),
        CalibrationGate("R44_2-GATE-0007", "offline_network_blocked", network_used if not allow_public_network else False, False, (not network_used if not allow_public_network else True), "CRITICAL", "No network offline."),
        CalibrationGate("R44_2-GATE-0008", "warning_count", len(warnings), 0, len(warnings) == 0, "HIGH", "No public fetch warnings."),
        CalibrationGate("R44_2-GATE-0009", "risk_increase_blocked", risk_increase_count, 0, risk_increase_count == 0, "CRITICAL", "No risk increase in review step."),
        CalibrationGate("R44_2-GATE-0010", "positive_kelly_diagnostic_count", positive_count, ">=0", positive_count >= 0, "LOW", "Diagnostic only."),
        CalibrationGate("R44_2-GATE-0011", "candidate_runtime_activated", FLAGS["candidate_policy_runtime_activated"], False, not FLAGS["candidate_policy_runtime_activated"], "CRITICAL", "No activation."),
        CalibrationGate("R44_2-GATE-0012", "capital_runtime_change", FLAGS["capital_runtime_change_allowed"], False, not FLAGS["capital_runtime_change_allowed"], "CRITICAL", "No capital runtime change."),
        CalibrationGate("R44_2-GATE-0013", "risk_percent_increase_applied", FLAGS["risk_percent_increase_applied"], False, not FLAGS["risk_percent_increase_applied"], "CRITICAL", "No risk increase applied."),
        CalibrationGate("R44_2-GATE-0014", "no_credentials", FLAGS["real_credentials_loaded"], False, not FLAGS["real_credentials_loaded"], "CRITICAL", "No credentials."),
        CalibrationGate("R44_2-GATE-0015", "no_private_endpoint", FLAGS["private_endpoint_used"], False, not FLAGS["private_endpoint_used"], "CRITICAL", "No private endpoint."),
        CalibrationGate("R44_2-GATE-0016", "no_signed_requests", FLAGS["signed_request_used"], False, not FLAGS["signed_request_used"], "CRITICAL", "No signed request."),
        CalibrationGate("R44_2-GATE-0017", "no_order_endpoint", FLAGS["order_endpoint_used"], False, not FLAGS["order_endpoint_used"], "CRITICAL", "No order endpoint."),
        CalibrationGate("R44_2-GATE-0018", "no_real_orders", FLAGS["real_order_submitted"], False, not FLAGS["real_order_submitted"], "CRITICAL", "No real orders."),
        CalibrationGate("R44_2-GATE-0019", "no_live_trading", FLAGS["live_trading_enabled"], False, not FLAGS["live_trading_enabled"], "CRITICAL", "No live trading."),
    ]

def build_blockers(gates: List[CalibrationGate]) -> List[Blocker]:
    base = [
        Blocker("R44_2-BLOCKER-0001", "PRIVATE_API", "Private API runtime remains blocked", False, False, True, "No credentials/private/signed runtime."),
        Blocker("R44_2-BLOCKER-0002", "REAL_ORDERS", "Real orders remain blocked", False, False, True, "No order endpoints."),
        Blocker("R44_2-BLOCKER-0003", "LIVE_TRADING", "Live trading remains blocked", False, False, True, "Paper runtime only."),
        Blocker("R44_2-BLOCKER-0004", "RISK_INCREASE", "Risk increase remains blocked", False, False, True, "Edge review only."),
    ]
    return base + [
        Blocker(f"R44_2-BLOCKER-{g.gate_id}", "KELLY_CALIBRATION_GATE", g.gate_name, g.observed_value, g.required_value, True, "Repair before edge remediation.")
        for g in gates if g.severity in {"CRITICAL", "HIGH"} and not g.gate_passed
    ]

def run_kelly_core_risk_edge_calibration_review(
    r44_1_input_dir: Path | str = DEFAULT_R44_1_INPUT_DIR,
    r44_r1_input_dir: Path | str = DEFAULT_R44_R1_INPUT_DIR,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    allow_public_network: bool = True,
    overwrite_output: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    r44_1_input_dir = Path(r44_1_input_dir)
    output_dir = Path(output_dir)
    if output_dir.exists() and overwrite_output:
        for child in output_dir.iterdir():
            if child.is_file():
                child.unlink()
    output_dir.mkdir(parents=True, exist_ok=True)

    source_report = _read_json(r44_1_input_dir / "dynamic_sizing_shadow_validation_trade_eligibility_diagnostics_report.json")
    diagnostics = _read_csv(r44_1_input_dir / "r44_1_eligibility_calibration_map.csv")
    if not diagnostics:
        diagnostics = _read_csv(r44_1_input_dir / "r44_1_trade_eligibility_diagnostics.csv")

    symbols = sorted({str(row.get("symbol", "")).upper() for row in diagnostics if row.get("symbol")})
    live_rows, network_used, warnings = _live_evidence(symbols, allow_public_network, progress)
    calibration, sensitivity, remediation = build_calibration(diagnostics, live_rows)

    gates = build_gates(source_report, diagnostics, calibration, live_rows, network_used, warnings, allow_public_network)
    blockers = build_blockers(gates)

    critical_fail = sum(1 for g in gates if g.severity == "CRITICAL" and not g.gate_passed)
    high_fail = sum(1 for g in gates if g.severity == "HIGH" and not g.gate_passed)
    blocker_summary: List[str] = []
    if critical_fail:
        blocker_summary.append("CRITICAL_R44_2_KELLY_CALIBRATION_FAILURES_PRESENT")
    if high_fail:
        blocker_summary.append("HIGH_R44_2_KELLY_CALIBRATION_FAILURES_PRESENT")

    passed = not blocker_summary
    decision = DECISION_READY if passed else DECISION_HELD

    positive_kelly_count = sum(1 for row in calibration if row.kelly_positive)
    negative_kelly_count = len(calibration) - positive_kelly_count
    avg_raw_kelly = statistics.mean([row.raw_kelly_fraction for row in calibration]) if calibration else 0.0
    avg_half_kelly = statistics.mean([row.half_kelly_fraction for row in calibration]) if calibration else 0.0
    avg_required_wr = statistics.mean([row.required_win_rate_for_positive_kelly for row in calibration]) if calibration else 0.0

    _write_csv(output_dir / "r44_2_kelly_core_risk_calibration.csv", [asdict(x) for x in calibration])
    _write_csv(output_dir / "r44_2_kelly_sensitivity_matrix.csv", [asdict(x) for x in sensitivity])
    _write_csv(output_dir / "r44_2_edge_remediation_map.csv", [asdict(x) for x in remediation])
    _write_csv(output_dir / "r44_2_live_public_edge_evidence.csv", [asdict(x) for x in live_rows])
    _write_csv(output_dir / "r44_2_calibration_gates.csv", [asdict(x) for x in gates])
    _write_csv(output_dir / "r44_2_blocker_matrix.csv", [asdict(x) for x in blockers])

    report = {
        "r44_2_status": STATUS_COMPLETED,
        "r44_2_decision": decision,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": _now(),
        "source_r44_1_report_loaded": bool(source_report),
        "source_r44_1_passed": source_report.get("r44_1_passed"),
        "source_top_primary_blocker": source_report.get("top_primary_blocker"),
        "source_unique_primary_blocker_count": source_report.get("unique_primary_blocker_count"),
        "source_expected_move_gap_avg_percent": source_report.get("expected_move_gap_avg_percent"),
        "source_expected_move_gap_max_percent": source_report.get("expected_move_gap_max_percent"),
        "allow_public_network": allow_public_network,
        "network_used": network_used,
        "public_network_requests_executed": network_used,
        "public_data_source": "BINANCE_PUBLIC_KLINES" if network_used else "DETERMINISTIC_FALLBACK_NO_NETWORK",
        "warning_count": len(warnings),
        "warning_summary": warnings,
        "symbol_count": len(symbols),
        "live_public_evidence_row_count": len(live_rows),
        "kelly_calibration_row_count": len(calibration),
        "kelly_sensitivity_row_count": len(sensitivity),
        "edge_remediation_row_count": len(remediation),
        "positive_kelly_symbol_count": positive_kelly_count,
        "negative_kelly_symbol_count": negative_kelly_count,
        "average_raw_kelly_fraction": round(avg_raw_kelly, 8),
        "average_half_kelly_fraction": round(avg_half_kelly, 8),
        "average_required_win_rate_for_positive_kelly": round(avg_required_wr, 8),
        "risk_increase_allowed_now": False,
        "risk_percent_increase_recommended_now": False,
        "edge_remediation_required_before_risk_increase": True,
        "calibration_gate_count": len(gates),
        "calibration_gate_pass_count": sum(1 for g in gates if g.gate_passed),
        "calibration_gate_fail_count": sum(1 for g in gates if not g.gate_passed),
        "blocker_count": len(blockers),
        "active_blocker_count": sum(1 for b in blockers if b.blocker_active),
        **FLAGS,
        "r44_2_passed": passed,
        "critical_gate_fail_count": critical_fail,
        "high_gate_fail_count": high_fail,
        "risk_final_authority": True,
        "next_entry_edge_remediation_allowed": passed,
        "next_exit_r_multiple_remediation_allowed": passed,
        "next_risk_percent_increase_allowed": False,
        "next_dynamic_sizing_runtime_activation_allowed": False,
        "next_candidate_runtime_activation_allowed": False,
        "next_capital_runtime_change_allowed": False,
        "next_private_runtime_activation_allowed": False,
        "next_real_credential_allowed": False,
        "next_api_key_activation_allowed": False,
        "next_private_endpoint_execution_allowed": False,
        "next_signed_request_execution_allowed": False,
        "next_order_endpoint_activation_allowed": False,
        "next_real_order_allowed": False,
        "next_live_trading_allowed": False,
        "blocker_summary": sorted(set(blocker_summary)),
    }

    _write_json(output_dir / "kelly_core_risk_edge_calibration_review_report.json", report)
    _write_json(output_dir / "r44_2_kelly_calibration_manifest.json", {
        "version": VERSION,
        "purpose": "Diagnose Kelly/Core Risk edge; do not increase risk.",
        "risk_increase_allowed": False,
        "required_before_risk_increase": [
            "positive raw Kelly",
            "positive cost-adjusted expectancy",
            "sufficient win rate",
            "sufficient avg win R",
            "full shadow validation",
        ],
        "runtime_activation_allowed": False,
        "orders_allowed": False,
        "live_trading_allowed": False,
        "r44_2_passed": passed,
    })
    _write_csv(output_dir / "r44_2_artifact_manifest.csv", [
        {"artifact_name": name, "created": True}
        for name in [
            "r44_2_kelly_core_risk_calibration.csv",
            "r44_2_kelly_sensitivity_matrix.csv",
            "r44_2_edge_remediation_map.csv",
            "r44_2_live_public_edge_evidence.csv",
            "r44_2_calibration_gates.csv",
            "r44_2_blocker_matrix.csv",
            "kelly_core_risk_edge_calibration_review_report.json",
            "r44_2_kelly_calibration_manifest.json",
        ]
    ])

    if progress:
        for key in [
            "r44_2_status","r44_2_decision","version","source_r44_1_report_loaded","source_r44_1_passed",
            "source_top_primary_blocker","source_unique_primary_blocker_count","source_expected_move_gap_avg_percent",
            "source_expected_move_gap_max_percent","allow_public_network","network_used","public_network_requests_executed",
            "public_data_source","warning_count","warning_summary","symbol_count","live_public_evidence_row_count",
            "kelly_calibration_row_count","kelly_sensitivity_row_count","edge_remediation_row_count",
            "positive_kelly_symbol_count","negative_kelly_symbol_count","average_raw_kelly_fraction",
            "average_half_kelly_fraction","average_required_win_rate_for_positive_kelly","risk_increase_allowed_now",
            "risk_percent_increase_recommended_now","edge_remediation_required_before_risk_increase",
            "calibration_gate_count","calibration_gate_pass_count","calibration_gate_fail_count","blocker_count",
            "active_blocker_count","kelly_core_risk_edge_calibration_created","raw_kelly_per_symbol_created",
            "half_kelly_per_symbol_created","negative_kelly_detection_created","cost_adjusted_expectancy_created",
            "win_rate_sensitivity_created","avg_win_r_sensitivity_created","avg_loss_r_sensitivity_created",
            "edge_improvement_requirement_created","risk_increase_blocked_when_kelly_non_positive",
            "entry_edge_remediation_map_created","tp_runner_improvement_map_created","candidate_policy_runtime_activated",
            "capital_runtime_change_allowed","risk_percent_increase_applied","kelly_parameter_published",
            "paper_runtime_only","public_live_data_evidence_only","shadow_validation_only","diagnostic_only",
            "private_runtime_activation_allowed","real_runtime_activation_allowed","live_activation_allowed",
            "real_credentials_loaded","api_key_required","api_key_input_allowed","api_key_loaded","private_endpoint_used",
            "signed_request_builder_created","signed_request_used","order_endpoint_used","real_order_request_created",
            "real_order_submitted","live_trading_enabled","runtime_publish_allowed","config_write_allowed","r44_2_passed",
            "critical_gate_fail_count","high_gate_fail_count","risk_final_authority","next_entry_edge_remediation_allowed",
            "next_exit_r_multiple_remediation_allowed","next_risk_percent_increase_allowed",
            "next_dynamic_sizing_runtime_activation_allowed","next_candidate_runtime_activation_allowed",
            "next_capital_runtime_change_allowed","next_private_runtime_activation_allowed","next_real_credential_allowed",
            "next_api_key_activation_allowed","next_private_endpoint_execution_allowed","next_signed_request_execution_allowed",
            "next_order_endpoint_activation_allowed","next_real_order_allowed","next_live_trading_allowed","blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")

    return report

def run_default_kelly_core_risk_edge_calibration_review(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    overwrite_output: bool = False,
    progress: bool = False,
) -> Dict[str, Any]:
    return run_kelly_core_risk_edge_calibration_review(
        output_dir=output_dir,
        overwrite_output=overwrite_output,
        progress=progress,
    )

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--r44-1-input-dir", default=str(DEFAULT_R44_1_INPUT_DIR))
    parser.add_argument("--r44-r1-input-dir", default=str(DEFAULT_R44_R1_INPUT_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--no-public-network", action="store_true")
    parser.add_argument("--overwrite-output", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    run_kelly_core_risk_edge_calibration_review(
        r44_1_input_dir=args.r44_1_input_dir,
        r44_r1_input_dir=args.r44_r1_input_dir,
        output_dir=args.output_dir,
        allow_public_network=not args.no_public_network,
        overwrite_output=args.overwrite_output,
        progress=args.progress,
    )

if __name__ == "__main__":
    main()
