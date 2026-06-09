from __future__ import annotations

from dataclasses import dataclass, asdict
from pathlib import Path
import json
from typing import Any, Dict, List

VERSION = "0.45.7.60-r60.14-FS3-r59-contract-compat"
DASHBOARD_DIR = Path("memory/institutional_runner_v2")
EVIDENCE_PATH = DASHBOARD_DIR / "r59_0_regime_evidence_latest.json"
BRIDGE_DECISION_PATH = DASHBOARD_DIR / "r59_0_regime_bridge_latest.json"
BULL_TIMING_PATH = DASHBOARD_DIR / "r59_0_bull_entry_timing_latest.json"

EDGE_CATALOG_R59 = [
    {"edge_id": "Edge #1", "edge_name": "TREND", "edge_type": "TREND_BULL_LONG", "symbol": "BTCUSDT", "direction": "LONG"},
    {"edge_id": "Edge #2", "edge_name": "SHORT", "edge_type": "FUNDING_SHORT", "symbol": "ETHUSDT", "direction": "SHORT"},
    {"edge_id": "Edge #3", "edge_name": "VOL", "edge_type": "VOLATILITY_PULLBACK", "symbol": "SOLUSDT", "direction": "LONG"},
    {"edge_id": "Edge #3", "edge_name": "BNB_PULLBACK", "edge_type": "SIDEWAYS_REDUCED_LONG", "symbol": "BNBUSDT", "direction": "LONG"},
]


@dataclass
class EdgeRouteDecisionR590:
    edge_id: str
    edge_name: str
    edge_type: str
    symbol: str
    direction: str
    decision: str
    allowed: bool
    risk_multiplier: float
    reason: str
    resolved_regime: str
    requested_regime: str
    active_regime: str
    regime_bridge_used: bool = False
    dashboard_compatible: bool = True
    dashboard_rebuild_required: bool = False
    runner_logic_changed: bool = False
    paper_only: bool = True
    public_data_only: bool = True
    private_endpoint_used: bool = False
    signed_request_used: bool = False
    order_endpoint_used: bool = False
    real_order_submitted: bool = False
    live_trading: bool = False

    def to_dict(self) -> dict:
        return asdict(self)

    def get(self, key: str, default=None):
        return self.to_dict().get(key, default)

    def __getitem__(self, key: str):
        return self.to_dict()[key]


def _safe_load_json(path: Path) -> dict:
    try:
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}
    return {}


def _bridge_regime(input_regime: str) -> tuple[str, bool]:
    requested = str(input_regime or "SIDEWAYS").upper()
    evidence = _safe_load_json(EVIDENCE_PATH)
    if evidence.get("evidence_available") and evidence.get("classifier_calibrated"):
        ev = str(evidence.get("evidence_regime") or "").upper()
        if ev and ev != requested:
            return ev, True
    return requested, False


def _bull_timing_for(symbol: str) -> dict:
    payload = _safe_load_json(BULL_TIMING_PATH)
    if payload.get("bull_entry_timing_available") and isinstance(payload.get("symbol_timing"), dict):
        return payload["symbol_timing"].get(symbol, {})
    return {}


def _base_edge(edge: Dict[str, Any]) -> dict:
    return {
        "edge_id": str(edge.get("edge_id", "")),
        "edge_name": str(edge.get("edge_name", edge.get("edge_type", ""))),
        "edge_type": str(edge.get("edge_type", "")),
        "symbol": str(edge.get("symbol", "")),
        "direction": str(edge.get("direction", "")),
    }


def _decision(edge: Dict[str, Any], requested_regime: str, active_regime: str, confidence_points: int = 0, confidence_ratio: float = 0.0, regime_bridge_used: bool = False) -> EdgeRouteDecisionR590:
    base = _base_edge(edge)
    resolved = str(active_regime or requested_regime or "SIDEWAYS").upper()
    et = base["edge_type"].upper()
    symbol = base["symbol"].upper()
    direction = base["direction"].upper()

    allowed = False
    decision = "BLOCKED"
    risk = 0.0
    reason = "BLOCKED_BY_REGIME"

    if direction == "SHORT" and resolved == "EXTREME_BULL":
        allowed = False
        decision = "BLOCKED"
        risk = 0.0
        reason = "EXTREME_BULL_BLOCK_SHORT"
    elif et == "FUNDING_SHORT":
        if resolved in {"SIDEWAYS", "BEAR", "HIGH_VOLATILITY"}:
            allowed = True
            decision = "ALLOWED"
            risk = 1.0
            reason = f"{resolved}_ALLOW_FUNDING_SHORT"
        else:
            allowed = False
            decision = "BLOCKED"
            risk = 0.0
            reason = f"{resolved}_BLOCK_FUNDING_SHORT"
    elif et == "TREND_BULL_LONG":
        if resolved in {"BULL", "EXTREME_BULL"}:
            allowed = True
            decision = "ALLOWED"
            risk = 1.0
            reason = f"{resolved}_ALLOW_TREND_LONG"
        elif resolved == "HIGH_VOLATILITY":
            allowed = True
            decision = "REDUCED"
            risk = 0.5
            reason = "HIGH_VOLATILITY_REDUCE_TREND_EDGE"
        else:
            allowed = False
            decision = "BLOCKED"
            risk = 0.0
            reason = f"{resolved}_BLOCK_TREND_CHASE"
    elif et == "VOLATILITY_PULLBACK":
        if resolved == "SIDEWAYS":
            allowed = False
            decision = "BLOCKED"
            risk = 0.0
            reason = "MOVEMENT_TOO_SMALL_VS_COST_SIDEWAYS"
        elif resolved in {"HIGH_VOLATILITY", "BEAR", "EXTREME_BULL", "BULL"}:
            allowed = True
            decision = "ALLOWED" if resolved != "HIGH_VOLATILITY" else "REDUCED"
            risk = 1.0 if resolved != "HIGH_VOLATILITY" else 0.5
            reason = f"{resolved}_ALLOW_VOLATILITY_PULLBACK"
    elif et == "SIDEWAYS_REDUCED_LONG":
        if resolved == "SIDEWAYS":
            allowed = True
            decision = "REDUCED"
            risk = 0.5
            reason = "SIDEWAYS_REDUCED_LONG_ALLOWED"
        elif resolved in {"BULL", "EXTREME_BULL"}:
            allowed = True
            decision = "ALLOWED"
            risk = 1.0
            reason = f"{resolved}_ALLOW_PULLBACK_LONG"
        elif resolved == "HIGH_VOLATILITY":
            allowed = True
            decision = "REDUCED"
            risk = 0.5
            reason = "HIGH_VOLATILITY_REDUCE_PULLBACK_LONG"

    # Bull timing gate applies only when bridge/evidence resolves to bull regimes and timing file exists.
    if resolved in {"BULL", "EXTREME_BULL"} and direction == "LONG":
        timing = _bull_timing_for(symbol)
        if timing:
            if not bool(timing.get("entry_allowed")):
                allowed = False
                decision = "BLOCKED"
                risk = 0.0
                reason = str(timing.get("reason") or "BULL_ENTRY_WAITING_FOR_PULLBACK")
            else:
                allowed = True
                decision = "ALLOWED"
                try:
                    risk = float(timing.get("risk_multiplier", risk or 0.75))
                except Exception:
                    risk = 0.75
                reason = str(timing.get("reason") or "BULL_PULLBACK_ENTRY_ALLOWED")

    return EdgeRouteDecisionR590(
        **base,
        decision=decision,
        allowed=bool(allowed),
        risk_multiplier=float(risk),
        reason=reason,
        resolved_regime=resolved,
        requested_regime=str(requested_regime or "").upper(),
        active_regime=resolved,
        regime_bridge_used=bool(regime_bridge_used),
    )


class AdaptiveEdgeRouterR590:
    def route(self, edge: dict, detected_regime: str = "SIDEWAYS", active_regime: str | None = None, confidence_points: int = 0, confidence_ratio: float = 0.0) -> EdgeRouteDecisionR590:
        requested = str(detected_regime or "SIDEWAYS").upper()
        active = str(active_regime or requested).upper()
        return _decision(edge, requested, active, confidence_points, confidence_ratio, False)

    def route_edges(self, regime: str = "SIDEWAYS", confidence_ratio: float = 0.625):
        return route_edges(regime, confidence_ratio)

    def edge3_policy_contract(self) -> dict:
        return edge3_policy_contract()

    def bridge_contract(self) -> dict:
        return bridge_contract()


def route_edges(regime: str = "SIDEWAYS", confidence_ratio: float = 0.625, edges: list | None = None):
    # Legacy calls use route_edges("SIDEWAYS", 0.625). Keep that contract.
    requested = str(regime or "SIDEWAYS").upper()
    resolved, bridge_used = _bridge_regime(requested)
    active_edges = edges or EDGE_CATALOG_R59
    decisions = [_decision(edge, requested, resolved, 0, float(confidence_ratio or 0), bridge_used).to_dict() for edge in active_edges]
    try:
        BRIDGE_DECISION_PATH.parent.mkdir(parents=True, exist_ok=True)
        BRIDGE_DECISION_PATH.write_text(json.dumps({
            "requested_regime": requested,
            "resolved_regime": resolved,
            "regime_bridge_used": bridge_used,
            "dashboard_compatible": True,
            "runner_logic_changed": False,
        }, indent=2), encoding="utf-8")
    except Exception:
        pass
    return decisions


def edge3_policy_contract() -> dict:
    return {
        "dashboard_compatible": True,
        "paper_only": True,
        "dashboard_rebuild_required": False,
        "runner_logic_changed": False,
        "private_endpoint_used": False,
        "signed_request_used": False,
        "order_endpoint_used": False,
        "real_order_submitted": False,
        "live_trading": False,
    }


def bridge_contract() -> dict:
    return {
        "dashboard_compatible": True,
        "dashboard_rebuild_required": False,
        "runner_logic_changed": False,
        "private_endpoint_used": False,
        "signed_request_used": False,
        "order_endpoint_used": False,
        "real_order_submitted": False,
        "live_trading": False,
    }


def r9_contract() -> dict:
    return {
        "dashboard_compatible": True,
        "dashboard_rebuild_required": False,
        "runner_logic_changed": False,
        "private_endpoint_used": False,
        "signed_request_used": False,
        "order_endpoint_used": False,
        "real_order_submitted": False,
        "live_trading": False,
    }

# === R60_14_FS3_HF1_ROUTER_INIT_COMPAT ===
# Hotfix: accept legacy constructor kwargs used by r59 runners.
# No r60.14 change / no order path / no live trading.

class AdaptiveEdgeRouterR590:
    def __init__(self, *args, **kwargs):
        self.allow_extreme_bear_short = bool(kwargs.get("allow_extreme_bear_short", False))
        self.args = args
        self.kwargs = kwargs

    def route(self, edge: dict, detected_regime: str = "SIDEWAYS", active_regime: str | None = None, confidence_points: int = 0, confidence_ratio: float = 0.0):
        requested = str(detected_regime or "SIDEWAYS").upper()
        active = str(active_regime or requested).upper()
        return _decision(edge, requested, active, confidence_points, confidence_ratio, False)

    def route_edges(self, regime: str = "SIDEWAYS", confidence_ratio: float = 0.625):
        return route_edges(regime, confidence_ratio)

    def edge3_policy_contract(self) -> dict:
        return edge3_policy_contract()

    def bridge_contract(self) -> dict:
        return bridge_contract()

