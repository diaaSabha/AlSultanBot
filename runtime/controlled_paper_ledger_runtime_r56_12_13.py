"""Local paper-ledger runtime bootstrap contract for r56.12-r56.13.

This file intentionally exposes only read-only/ledger-only helpers. It does not contain
market execution logic, credential loading, or network calls.
"""
from __future__ import annotations

from pathlib import Path
from typing import Dict, Any
import json

CONTRACT_PATH = Path("memory/auto_edge_discovery_engine_r56/r56_12_13_paper_ledger_runtime_contract.json")


def load_paper_ledger_runtime_contract(root: str | Path = ".") -> Dict[str, Any]:
    path = Path(root) / CONTRACT_PATH
    if not path.exists():
        return {"contract_loaded": False, "paper_ledger_only": True, "executable_order_output_allowed": False}
    payload = json.loads(path.read_text(encoding="utf-8"))
    payload["contract_loaded"] = True
    payload["paper_ledger_only"] = bool(payload.get("paper_ledger_only", True))
    payload["executable_order_output_allowed"] = False
    return payload
