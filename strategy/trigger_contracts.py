"""Trigger research contracts.

No executable triggers are implemented in the clean full structure. Future steps
must create research-only candidates that satisfy SignalCandidate.validate().
"""
from __future__ import annotations

from core.canonical_contracts import Direction, SignalCandidate


def reject_runtime_signal(candidate: SignalCandidate) -> str:
    candidate.validate()
    if candidate.direction in {Direction.LONG, Direction.SHORT}:
        return "RESEARCH_ONLY_SIGNAL_NOT_EXECUTABLE"
    return "NO_DIRECTIONAL_SIGNAL"
