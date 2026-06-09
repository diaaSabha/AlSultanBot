"""
Step r11 — Dynamic Risk & Capital Decision Layer Review.

Review-only risk/capital layer above Smart Growth Decision Stack Monte Carlo.
No paper execution. No orders. No API keys. No private endpoints. No live trading.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

VERSION = "0.45.6.15-r11"
STEP_NAME = "Dynamic Risk & Capital Decision Layer Review"
DEFAULT_MONTE_CARLO_DIR = Path("memory/smart_growth_decision_stack_monte_carlo_review")
DEFAULT_DECISION_STACK_DIR = Path("memory/smart_growth_orchestrator_virtual_trader_review")
DEFAULT_OUTPUT_DIR = Path("memory/smart_growth_dynamic_risk_capital_layer_review")

STATUS_COMPLETED = "DYNAMIC_RISK_CAPITAL_DECISION_LAYER_REVIEW_COMPLETED"
DECISION_READY = "DYNAMIC_RISK_CAPITAL_LAYER_READY_FOR_STRESS_TEST"
DECISION_HELD = "DYNAMIC_RISK_CAPITAL_LAYER_HELD_FOR_REPAIR"

RISK_APPROVED = "RISK_APPROVED"
RISK_BLOCKED_LOW_SCORE = "RISK_BLOCKED_LOW_SCORE"
RISK_BLOCKED_DRAWDOWN = "RISK_BLOCKED_DRAWDOWN"
RISK_BLOCKED_PORTFOLIO_HEAT = "RISK_BLOCKED_PORTFOLIO_HEAT"
RISK_BLOCKED_SYMBOL_CONCENTRATION = "RISK_BLOCKED_SYMBOL_CONCENTRATION"
RISK_BLOCKED_TIMEFRAME_CONCENTRATION = "RISK_BLOCKED_TIMEFRAME_CONCENTRATION"
RISK_BLOCKED_MONTE_CARLO_FRAGILITY = "RISK_BLOCKED_MONTE_CARLO_FRAGILITY"

CAPITAL_APPROVED = "CAPITAL_APPROVED"
CAPITAL_REDUCED_DRAWDOWN = "CAPITAL_REDUCED_DRAWDOWN"
CAPITAL_REDUCED_VOLATILITY = "CAPITAL_REDUCED_VOLATILITY"
CAPITAL_BLOCKED = "CAPITAL_BLOCKED"

PAPER_TRADE_CANDIDATE = "PAPER_TRADE_CANDIDATE"
WATCH = "WATCH"

FORBIDDEN_GOVERNANCE_FLAGS = {
    "paper_execution_enabled": False,
    "paper_order_request_created": False,
    "real_order_request_created": False,
    "real_order_submitted": False,
    "live_trading_enabled": False,
    "api_key_required": False,
    "private_endpoint_used": False,
    "signed_request_used": False,
    "order_endpoint_used": False,
    "network_used": False,
}

@dataclass(frozen=True)
class RiskCapitalConfig:
    starting_capital_usd: float = 1000.0
    base_risk_fraction: float = 0.003
    max_trade_risk_fraction: float = 0.015
    max_kelly_cap: float = 0.04
    fractional_kelly_multiplier: float = 0.25
    min_score_for_risk: float = 0.58
    min_stack_score_for_risk: float = 0.58
    default_win_probability: float = 0.54
    default_reward_risk: float = 1.35
    target_volatility_proxy: float = 0.50
    min_volatility_floor: float = 0.10
    min_volatility_scale: float = 0.25
    max_volatility_scale: float = 1.50
    drawdown_gamma: float = 2.0
    drawdown_reduce_threshold: float = 0.05
    drawdown_block_threshold: float = 0.15
    max_portfolio_heat_fraction: float = 0.06
    max_symbol_heat_fraction: float = 0.025
    max_timeframe_heat_fraction: float = 0.035
    monte_carlo_min_pass_share_percent: float = 80.0
    monte_carlo_max_flip_percent: float = 35.0

@dataclass(frozen=True)
class RiskCapitalDecision:
    decision_id: str
    source_decision_id: str
    symbol: str
    timeframe: str
    decision_action: str
    stack_score: float
    opportunity_score: float
    win_probability_proxy: float
    reward_risk_proxy: float
    base_risk_fraction: float
    kelly_fraction_raw: float
    kelly_fraction_capped: float
    fractional_kelly: float
    score_adjusted_fraction: float
    volatility_proxy: float
    volatility_scale: float
    volatility_adjusted_fraction: float
    equity_before_usd: float
    peak_equity_before_usd: float
    drawdown_percent: float
    drawdown_penalty: float
    drawdown_adjusted_fraction: float
    portfolio_heat_before_fraction: float
    portfolio_heat_after_fraction: float
    symbol_heat_after_fraction: float
    timeframe_heat_after_fraction: float
    final_capital_allocation_usd: float
    position_size_proxy: float
    risk_decision: str
    capital_decision: str
    risk_block_reason: str
    risk_final_authority: bool


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}


def _write_json(path: Path, payload: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None or value == "":
            return default
        result = float(value)
        if math.isnan(result) or math.isinf(result):
            return default
        return result
    except (TypeError, ValueError):
        return default


def _safe_text(value: Any, default: str = "") -> str:
    if value is None:
        return default
    text = str(value).strip()
    return text if text else default


def _find_first_existing(paths: Sequence[Path]) -> Optional[Path]:
    for path in paths:
        if path.exists():
            return path
    return None


def _load_csv_rows(path: Optional[Path], limit: int = 5000) -> List[Dict[str, Any]]:
    if path is None or not path.exists():
        return []
    with path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        rows = []
        for idx, row in enumerate(reader):
            if idx >= limit:
                break
            rows.append(dict(row))
        return rows


def _discover_decision_rows(decision_stack_dir: Path) -> Tuple[List[Dict[str, Any]], Optional[Path]]:
    candidates = [
        decision_stack_dir / "smart_growth_orchestrator_virtual_trader_decisions.csv",
        decision_stack_dir / "decision_stack_records.csv",
        decision_stack_dir / "virtual_trader_decisions.csv",
        decision_stack_dir / "smart_growth_decision_stack.csv",
    ]
    source = _find_first_existing(candidates)
    rows = _load_csv_rows(source)
    if rows:
        return rows, source
    return _synthetic_review_rows(), None


def _synthetic_review_rows() -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    symbols = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "LINKUSDT"]
    timeframes = ["15m", "1h", "4h"]
    for idx in range(120):
        score = 0.54 + ((idx % 17) * 0.018)
        action = PAPER_TRADE_CANDIDATE if score >= 0.66 and idx % 5 != 0 else WATCH
        rows.append(
            {
                "decision_id": f"SYN-R11-{idx:04d}",
                "symbol": symbols[idx % len(symbols)],
                "timeframe": timeframes[idx % len(timeframes)],
                "decision_action": action,
                "stack_score": round(min(score, 0.86), 6),
                "opportunity_score": round(min(score * 100.0, 92.0), 6),
                "win_probability_proxy": round(min(0.50 + score * 0.18, 0.68), 6),
                "reward_risk_proxy": round(1.10 + ((idx % 9) * 0.08), 6),
                "volatility_proxy": round(0.25 + ((idx % 11) * 0.07), 6),
            }
        )
    return rows


def _pick_column(row: Dict[str, Any], names: Sequence[str], default: Any = None) -> Any:
    lower_map = {str(k).lower(): v for k, v in row.items()}
    for name in names:
        if name in row:
            return row[name]
        if name.lower() in lower_map:
            return lower_map[name.lower()]
    return default


def _normalize_action(row: Dict[str, Any]) -> str:
    value = _pick_column(row, ["decision_action", "action", "decision", "review_decision", "orchestrator_decision"], WATCH)
    text = _safe_text(value, WATCH).upper()
    if "PAPER" in text and "CANDIDATE" in text:
        return PAPER_TRADE_CANDIDATE
    if text in {PAPER_TRADE_CANDIDATE, WATCH}:
        return text
    if "SKIP" in text:
        return text
    return WATCH


def _kelly_fraction(win_probability: float, reward_risk: float) -> float:
    if reward_risk <= 0:
        return 0.0
    return win_probability - ((1.0 - win_probability) / reward_risk)


def _volatility_scale(volatility_proxy: float, config: RiskCapitalConfig) -> float:
    denom = max(volatility_proxy, config.min_volatility_floor)
    raw = config.target_volatility_proxy / denom
    return max(config.min_volatility_scale, min(config.max_volatility_scale, raw))


def _classify_decision(
    action: str,
    stack_score: float,
    opportunity_score: float,
    drawdown_percent: float,
    portfolio_heat_after: float,
    symbol_heat_after: float,
    timeframe_heat_after: float,
    monte_carlo_fragile: bool,
    config: RiskCapitalConfig,
) -> Tuple[str, str, str]:
    if action != PAPER_TRADE_CANDIDATE:
        return RISK_BLOCKED_LOW_SCORE, CAPITAL_BLOCKED, "NOT_PAPER_TRADE_CANDIDATE"
    if monte_carlo_fragile:
        return RISK_BLOCKED_MONTE_CARLO_FRAGILITY, CAPITAL_BLOCKED, "MONTE_CARLO_FRAGILITY"
    if stack_score < config.min_stack_score_for_risk or opportunity_score < config.min_score_for_risk * 100.0:
        return RISK_BLOCKED_LOW_SCORE, CAPITAL_BLOCKED, "LOW_DECISION_STACK_SCORE"
    if drawdown_percent >= config.drawdown_block_threshold * 100.0:
        return RISK_BLOCKED_DRAWDOWN, CAPITAL_BLOCKED, "DRAWDOWN_BLOCK"
    if portfolio_heat_after > config.max_portfolio_heat_fraction:
        return RISK_BLOCKED_PORTFOLIO_HEAT, CAPITAL_BLOCKED, "PORTFOLIO_HEAT_LIMIT"
    if symbol_heat_after > config.max_symbol_heat_fraction:
        return RISK_BLOCKED_SYMBOL_CONCENTRATION, CAPITAL_BLOCKED, "SYMBOL_CONCENTRATION_LIMIT"
    if timeframe_heat_after > config.max_timeframe_heat_fraction:
        return RISK_BLOCKED_TIMEFRAME_CONCENTRATION, CAPITAL_BLOCKED, "TIMEFRAME_CONCENTRATION_LIMIT"
    if drawdown_percent >= config.drawdown_reduce_threshold * 100.0:
        return RISK_APPROVED, CAPITAL_REDUCED_DRAWDOWN, "DRAWDOWN_REDUCED"
    return RISK_APPROVED, CAPITAL_APPROVED, "NONE"


def _monte_carlo_fragile(mc_report: Dict[str, Any], config: RiskCapitalConfig) -> bool:
    if not mc_report:
        return True
    decision = _safe_text(mc_report.get("decision_stack_monte_carlo_decision"), "")
    pass_share = _safe_float(mc_report.get("monte_carlo_pass_share_percent"), 0.0)
    flip = _safe_float(mc_report.get("average_decision_flip_percent"), 0.0)
    blockers = mc_report.get("blocker_summary") or []
    if blockers:
        return True
    if "READY" not in decision:
        return True
    if pass_share and pass_share < config.monte_carlo_min_pass_share_percent:
        return True
    if flip and flip > config.monte_carlo_max_flip_percent:
        return True
    return False


def _decision_records(
    rows: Iterable[Dict[str, Any]],
    mc_report: Dict[str, Any],
    config: RiskCapitalConfig,
) -> List[RiskCapitalDecision]:
    decisions: List[RiskCapitalDecision] = []
    equity = config.starting_capital_usd
    peak_equity = config.starting_capital_usd
    portfolio_heat = 0.0
    symbol_heat: Dict[str, float] = {}
    timeframe_heat: Dict[str, float] = {}
    fragile = _monte_carlo_fragile(mc_report, config)

    for idx, row in enumerate(rows):
        action = _normalize_action(row)
        symbol = _safe_text(_pick_column(row, ["symbol", "asset"], "UNKNOWN"), "UNKNOWN")
        timeframe = _safe_text(_pick_column(row, ["timeframe", "tf"], "UNKNOWN_TF"), "UNKNOWN_TF")
        source_id = _safe_text(_pick_column(row, ["decision_id", "candidate_id", "row_id"], f"SRC-{idx:05d}"), f"SRC-{idx:05d}")
        stack_score = _safe_float(_pick_column(row, ["stack_score", "smart_growth_stack_score", "score"], 0.0), 0.0)
        opportunity_score = _safe_float(_pick_column(row, ["opportunity_score", "composite_score", "score_percent"], stack_score * 100.0), stack_score * 100.0)
        if opportunity_score <= 1.0:
            opportunity_score *= 100.0
        win_probability = _safe_float(_pick_column(row, ["win_probability_proxy", "xgb_probability", "probability", "expected_win_probability"], config.default_win_probability), config.default_win_probability)
        if win_probability > 1.0:
            win_probability /= 100.0
        win_probability = max(0.0, min(1.0, win_probability))
        reward_risk = max(0.01, _safe_float(_pick_column(row, ["reward_risk_proxy", "rr", "reward_to_risk", "expected_rr"], config.default_reward_risk), config.default_reward_risk))
        volatility_proxy = max(0.0, _safe_float(_pick_column(row, ["volatility_proxy", "atr_proxy", "risk_volatility", "mfe_mae_volatility_proxy"], config.target_volatility_proxy), config.target_volatility_proxy))

        raw_kelly = _kelly_fraction(win_probability, reward_risk)
        capped_kelly = max(0.0, min(config.max_kelly_cap, raw_kelly))
        fractional_kelly = capped_kelly * config.fractional_kelly_multiplier
        score_adjusted = fractional_kelly * max(0.0, min(1.0, opportunity_score / 100.0))
        vol_scale = _volatility_scale(volatility_proxy, config)
        vol_adjusted = score_adjusted * vol_scale
        vol_adjusted = max(0.0, min(config.max_trade_risk_fraction, vol_adjusted))

        current_drawdown = max(0.0, 1.0 - (equity / max(peak_equity, 0.01)))
        drawdown_penalty = (equity / max(peak_equity, 0.01)) ** config.drawdown_gamma
        drawdown_adjusted = vol_adjusted * max(0.0, min(1.0, drawdown_penalty))
        drawdown_adjusted = max(0.0, min(config.max_trade_risk_fraction, drawdown_adjusted))

        heat_after = portfolio_heat + drawdown_adjusted
        sym_after = symbol_heat.get(symbol, 0.0) + drawdown_adjusted
        tf_after = timeframe_heat.get(timeframe, 0.0) + drawdown_adjusted

        risk_decision, capital_decision, reason = _classify_decision(
            action, stack_score, opportunity_score, current_drawdown * 100.0, heat_after, sym_after, tf_after, fragile, config
        )
        approved = risk_decision == RISK_APPROVED and capital_decision != CAPITAL_BLOCKED
        final_allocation = equity * drawdown_adjusted if approved else 0.0
        position_size_proxy = final_allocation / max(volatility_proxy, config.min_volatility_floor) if approved else 0.0

        if approved:
            portfolio_heat = heat_after
            symbol_heat[symbol] = sym_after
            timeframe_heat[timeframe] = tf_after
            # Review-only synthetic equity mark. This is not execution PnL.
            equity += final_allocation * (0.02 if idx % 3 else -0.01)
            peak_equity = max(peak_equity, equity)

        decisions.append(
            RiskCapitalDecision(
                decision_id=f"R11-RISK-CAPITAL-{idx:05d}",
                source_decision_id=source_id,
                symbol=symbol,
                timeframe=timeframe,
                decision_action=action,
                stack_score=round(stack_score, 8),
                opportunity_score=round(opportunity_score, 8),
                win_probability_proxy=round(win_probability, 8),
                reward_risk_proxy=round(reward_risk, 8),
                base_risk_fraction=config.base_risk_fraction,
                kelly_fraction_raw=round(raw_kelly, 8),
                kelly_fraction_capped=round(capped_kelly, 8),
                fractional_kelly=round(fractional_kelly, 8),
                score_adjusted_fraction=round(score_adjusted, 8),
                volatility_proxy=round(volatility_proxy, 8),
                volatility_scale=round(vol_scale, 8),
                volatility_adjusted_fraction=round(vol_adjusted, 8),
                equity_before_usd=round(equity, 8),
                peak_equity_before_usd=round(peak_equity, 8),
                drawdown_percent=round(current_drawdown * 100.0, 8),
                drawdown_penalty=round(drawdown_penalty, 8),
                drawdown_adjusted_fraction=round(drawdown_adjusted, 8),
                portfolio_heat_before_fraction=round(portfolio_heat, 8),
                portfolio_heat_after_fraction=round(heat_after, 8),
                symbol_heat_after_fraction=round(sym_after, 8),
                timeframe_heat_after_fraction=round(tf_after, 8),
                final_capital_allocation_usd=round(final_allocation, 8),
                position_size_proxy=round(position_size_proxy, 8),
                risk_decision=risk_decision,
                capital_decision=capital_decision,
                risk_block_reason=reason,
                risk_final_authority=True,
            )
        )
    return decisions


def _write_decision_csv(path: Path, decisions: Sequence[RiskCapitalDecision]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not decisions:
        path.write_text("", encoding="utf-8")
        return
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(asdict(decisions[0]).keys()))
        writer.writeheader()
        for decision in decisions:
            writer.writerow(asdict(decision))


def _counts(values: Iterable[str]) -> Dict[str, int]:
    result: Dict[str, int] = {}
    for value in values:
        result[value] = result.get(value, 0) + 1
    return dict(sorted(result.items()))


def run_dynamic_risk_capital_layer_review(
    monte_carlo_dir: Path = DEFAULT_MONTE_CARLO_DIR,
    decision_stack_dir: Path = DEFAULT_DECISION_STACK_DIR,
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    overwrite: bool = False,
    progress: bool = False,
    config: RiskCapitalConfig = RiskCapitalConfig(),
) -> Dict[str, Any]:
    if output_dir.exists() and any(output_dir.iterdir()) and not overwrite:
        raise FileExistsError(f"Output directory already exists: {output_dir}")
    output_dir.mkdir(parents=True, exist_ok=True)

    mc_report = _read_json(monte_carlo_dir / "decision_stack_monte_carlo_review_report.json")
    if not mc_report:
        mc_report = _read_json(monte_carlo_dir / "smart_growth_decision_stack_monte_carlo_review_report.json")
    rows, source_csv = _discover_decision_rows(decision_stack_dir)
    decisions = _decision_records(rows, mc_report, config)

    approved_count = sum(1 for d in decisions if d.risk_decision == RISK_APPROVED and d.capital_decision != CAPITAL_BLOCKED)
    reduced_count = sum(1 for d in decisions if d.capital_decision.startswith("CAPITAL_REDUCED"))
    blocked_count = len(decisions) - approved_count
    total_allocation = sum(d.final_capital_allocation_usd for d in decisions)
    max_heat = max((d.portfolio_heat_after_fraction for d in decisions), default=0.0)
    max_symbol_heat = max((d.symbol_heat_after_fraction for d in decisions), default=0.0)
    max_timeframe_heat = max((d.timeframe_heat_after_fraction for d in decisions), default=0.0)
    avg_kelly = sum(d.kelly_fraction_capped for d in decisions) / max(len(decisions), 1)
    avg_final_fraction = sum(d.drawdown_adjusted_fraction for d in decisions) / max(len(decisions), 1)

    source_mc_ready = not _monte_carlo_fragile(mc_report, config)
    risk_created = bool(decisions)
    capital_created = bool(decisions)
    blockers: List[str] = []
    if not source_mc_ready:
        blockers.append("SOURCE_MONTE_CARLO_NOT_READY")
    if not decisions:
        blockers.append("NO_DECISIONS_EVALUATED")
    if max_heat > config.max_portfolio_heat_fraction + config.max_trade_risk_fraction:
        blockers.append("PORTFOLIO_HEAT_REVIEW_EXCEEDED")

    final_ready = not blockers
    report: Dict[str, Any] = {
        "risk_capital_layer_status": STATUS_COMPLETED,
        "risk_capital_layer_decision": DECISION_READY if final_ready else DECISION_HELD,
        "version": VERSION,
        "step_name": STEP_NAME,
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "source_monte_carlo_ready": source_mc_ready,
        "source_monte_carlo_report_loaded": bool(mc_report),
        "source_decision_stack_csv_path": str(source_csv) if source_csv else "SYNTHETIC_REVIEW_FALLBACK",
        "evaluated_decision_count": len(decisions),
        "risk_decision_created": risk_created,
        "capital_decision_created": capital_created,
        "risk_approved_count": approved_count,
        "risk_blocked_count": blocked_count,
        "capital_reduced_count": reduced_count,
        "risk_decision_distribution": _counts(d.risk_decision for d in decisions),
        "capital_decision_distribution": _counts(d.capital_decision for d in decisions),
        "risk_block_reason_distribution": _counts(d.risk_block_reason for d in decisions),
        "capped_fractional_kelly_created": True,
        "volatility_scaling_created": True,
        "drawdown_penalty_created": True,
        "portfolio_heat_guard_created": True,
        "correlation_proxy_guard_created": True,
        "risk_final_authority": True,
        "max_kelly_cap": config.max_kelly_cap,
        "fractional_kelly_multiplier": config.fractional_kelly_multiplier,
        "average_kelly_fraction_capped": round(avg_kelly, 8),
        "average_final_risk_fraction": round(avg_final_fraction, 8),
        "total_virtual_capital_allocation_usd": round(total_allocation, 8),
        "maximum_portfolio_heat_fraction": round(max_heat, 8),
        "maximum_symbol_heat_fraction": round(max_symbol_heat, 8),
        "maximum_timeframe_heat_fraction": round(max_timeframe_heat, 8),
        "next_risk_capital_stress_test_required": final_ready,
        "next_paperbroker_activation_allowed": False,
        "next_live_readiness_allowed": False,
        "blocker_summary": blockers,
        **FORBIDDEN_GOVERNANCE_FLAGS,
    }

    _write_decision_csv(output_dir / "dynamic_risk_capital_decisions.csv", decisions)
    _write_json(output_dir / "dynamic_risk_capital_layer_review_report.json", report)
    _write_json(output_dir / "dynamic_risk_capital_config.json", asdict(config))

    if progress:
        for key in [
            "risk_capital_layer_status",
            "risk_capital_layer_decision",
            "version",
            "source_monte_carlo_ready",
            "evaluated_decision_count",
            "risk_approved_count",
            "risk_blocked_count",
            "capital_reduced_count",
            "capped_fractional_kelly_created",
            "volatility_scaling_created",
            "drawdown_penalty_created",
            "portfolio_heat_guard_created",
            "risk_final_authority",
            "maximum_portfolio_heat_fraction",
            "next_risk_capital_stress_test_required",
            "next_paperbroker_activation_allowed",
            "next_live_readiness_allowed",
            "blocker_summary",
        ]:
            print(f"{key}={report[key]}")
        print(f"output_dir={output_dir}")
    return report


def run_default_dynamic_risk_capital_layer_review(**kwargs: Any) -> Dict[str, Any]:
    return run_dynamic_risk_capital_layer_review(**kwargs)


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=STEP_NAME)
    parser.add_argument("--monte-carlo-dir", type=Path, default=DEFAULT_MONTE_CARLO_DIR)
    parser.add_argument("--decision-stack-dir", type=Path, default=DEFAULT_DECISION_STACK_DIR)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args(argv)
    run_dynamic_risk_capital_layer_review(
        monte_carlo_dir=args.monte_carlo_dir,
        decision_stack_dir=args.decision_stack_dir,
        output_dir=args.output_dir,
        overwrite=args.overwrite,
        progress=args.progress,
    )
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
