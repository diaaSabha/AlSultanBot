"""Risk placeholder for clean research only."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ResearchRiskLimits:
    max_risk_fraction_per_idea: float = 0.0025
    max_daily_drawdown_fraction: float = 0.01
    max_correlated_symbol_count: int = 2

    def validate(self) -> None:
        if not (0.0 < self.max_risk_fraction_per_idea <= 0.01):
            raise ValueError("research risk per idea must be within (0, 1%]")
        if not (0.0 < self.max_daily_drawdown_fraction <= 0.05):
            raise ValueError("daily drawdown cap must be within (0, 5%]")
        if self.max_correlated_symbol_count < 1:
            raise ValueError("max_correlated_symbol_count must be positive")
