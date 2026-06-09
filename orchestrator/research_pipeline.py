"""Research-only pipeline boundary.

This is not a runtime orchestrator and cannot execute or submit anything. It only
states which future bridge contract is missing.
"""
from __future__ import annotations


def bridge_status() -> dict[str, object]:
    return {
        "orchestrator_bridge_created": False,
        "runtime_claim_allowed": False,
        "reason": "Step45 research has no approved runtime bridge yet",
    }
