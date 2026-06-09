"""Governance locks for the clean full rebuild."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class GovernanceState:
    design_only: bool = True
    research_diagnostic_only: bool = True
    runtime_enabled: bool = False
    network_used: bool = False
    public_network_requests_executed: bool = False
    api_key_required: bool = False
    api_key_input_allowed: bool = False
    private_endpoints_allowed: bool = False
    signed_requests_allowed: bool = False
    account_route_allowed: bool = False
    execution_route_allowed: bool = False
    withdrawal_route_allowed: bool = False
    real_order_request_created: bool = False
    real_order_submitted: bool = False
    paper_order_request_created: bool = False
    paper_order_fill_created: bool = False
    live_trading_enabled: bool = False
    ml_introduced: bool = False
    ev_introduced: bool = False
    kelly_introduced: bool = False
    leverage_execution_introduced: bool = False
    strategy_router_activated: bool = False
    orchestrator_bridge_created: bool = False
    risk_engine_final_authority: bool = True

    def assert_safe(self) -> None:
        unsafe = {
            "runtime_enabled": self.runtime_enabled,
            "network_used": self.network_used,
            "public_network_requests_executed": self.public_network_requests_executed,
            "api_key_required": self.api_key_required,
            "api_key_input_allowed": self.api_key_input_allowed,
            "private_endpoints_allowed": self.private_endpoints_allowed,
            "signed_requests_allowed": self.signed_requests_allowed,
            "account_route_allowed": self.account_route_allowed,
            "execution_route_allowed": self.execution_route_allowed,
            "withdrawal_route_allowed": self.withdrawal_route_allowed,
            "real_order_request_created": self.real_order_request_created,
            "real_order_submitted": self.real_order_submitted,
            "paper_order_request_created": self.paper_order_request_created,
            "paper_order_fill_created": self.paper_order_fill_created,
            "live_trading_enabled": self.live_trading_enabled,
            "ml_introduced": self.ml_introduced,
            "ev_introduced": self.ev_introduced,
            "kelly_introduced": self.kelly_introduced,
            "leverage_execution_introduced": self.leverage_execution_introduced,
            "strategy_router_activated": self.strategy_router_activated,
            "orchestrator_bridge_created": self.orchestrator_bridge_created,
        }
        offenders = [name for name, enabled in unsafe.items() if enabled]
        if offenders:
            raise RuntimeError("unsafe governance flags enabled: " + ", ".join(offenders))
        if not self.design_only or not self.research_diagnostic_only:
            raise RuntimeError("clean full rebuild must remain design/research diagnostic only")
        if not self.risk_engine_final_authority:
            raise RuntimeError("risk engine final authority must remain true")
