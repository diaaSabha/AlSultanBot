"""Research exit model contracts.

The clean full rebuild has no execution exit engine. These models are contracts
for later research-only comparison.
"""
from __future__ import annotations

from core.canonical_contracts import ExitModel, ExitModelType


def default_research_exit_model() -> ExitModel:
    model = ExitModel(model_type=ExitModelType.ATR_ADAPTIVE_RESEARCH, atr_stop_multiplier=1.5, atr_take_profit_multiplier=2.5)
    model.validate()
    return model
