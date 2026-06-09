from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Dict, Any

VERSION = "0.45.7.27-r29.0"
POLICY_ID = "BREATHING_ROOM_TRAILING_CANDIDATE_R27_R2"
POLICY_NAME = "Cost-Aware Breathing Room Trailing Exit Candidate"
POLICY_SCOPE = "PAPER_RUNTIME_DEFAULT_ONLY"

@dataclass(frozen=True)
class CostAwareExitPolicyDecision:
    policy_id: str
    policy_scope: str
    paper_runtime_default_enabled: bool
    live_runtime_enabled: bool
    real_order_enabled: bool
    reason: str
    minimum_net_profit_after_cost_usd: float
    cost_floor_multiplier: float
    minimum_reward_risk_ratio: float
    trailing_activation_after_cost_floor: bool
    break_even_after_fees_slippage: bool
    loss_compression_enabled: bool
    micro_profit_exit_blocked: bool
    risk_engine_final_authority: bool

def get_cost_aware_exit_policy_contract() -> Dict[str, Any]:
    decision = CostAwareExitPolicyDecision(
        policy_id=POLICY_ID,
        policy_scope=POLICY_SCOPE,
        paper_runtime_default_enabled=True,
        live_runtime_enabled=False,
        real_order_enabled=False,
        reason="Approved by r28 live-public paper rerun for paper runtime default candidate only.",
        minimum_net_profit_after_cost_usd=0.0,
        cost_floor_multiplier=2.10,
        minimum_reward_risk_ratio=1.0,
        trailing_activation_after_cost_floor=True,
        break_even_after_fees_slippage=True,
        loss_compression_enabled=True,
        micro_profit_exit_blocked=True,
        risk_engine_final_authority=True,
    )
    return asdict(decision)

def evaluate_exit_policy_context(
    gross_pnl_usd: float,
    fees_usd: float,
    slippage_usd: float,
    expected_reward_risk_ratio: float,
    risk_engine_approved: bool,
) -> Dict[str, Any]:
    total_cost = abs(fees_usd) + abs(slippage_usd)
    net_after_cost = gross_pnl_usd - total_cost
    contract = get_cost_aware_exit_policy_contract()
    cost_floor_usd = total_cost * contract["cost_floor_multiplier"]
    cost_floor_passed = gross_pnl_usd >= cost_floor_usd
    rr_passed = expected_reward_risk_ratio >= contract["minimum_reward_risk_ratio"]
    approved_for_paper_exit = bool(risk_engine_approved and cost_floor_passed and rr_passed)
    return {
        "policy_id": POLICY_ID,
        "policy_scope": POLICY_SCOPE,
        "gross_pnl_usd": float(gross_pnl_usd),
        "fees_usd": float(fees_usd),
        "slippage_usd": float(slippage_usd),
        "total_cost_usd": float(total_cost),
        "net_after_cost_usd": float(net_after_cost),
        "cost_floor_usd": float(cost_floor_usd),
        "cost_floor_passed": cost_floor_passed,
        "expected_reward_risk_ratio": float(expected_reward_risk_ratio),
        "reward_risk_passed": rr_passed,
        "risk_engine_approved": bool(risk_engine_approved),
        "approved_for_paper_exit": approved_for_paper_exit,
        "paper_runtime_default_enabled": True,
        "live_runtime_enabled": False,
        "real_order_enabled": False,
        "risk_engine_final_authority": True,
    }
