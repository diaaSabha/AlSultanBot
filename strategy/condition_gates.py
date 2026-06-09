"""Condition-first strategy family allowance.

This module does not generate trades. It only validates whether a strategy family
is compatible with a canonical market condition.
"""
from __future__ import annotations

from core.canonical_contracts import CANONICAL_STRATEGY_CONDITIONS, ConditionTag, StrategyFamily


def is_strategy_allowed(condition: ConditionTag, family: StrategyFamily) -> bool:
    return family in CANONICAL_STRATEGY_CONDITIONS[condition]
