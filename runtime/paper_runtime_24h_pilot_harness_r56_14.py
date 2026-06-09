"""Local 24h paper pilot harness contract loader for r56.14.

The helper only reads a local contract and returns safe defaults. It does not start a
runner loop, does not use network, and does not create executable trading artifacts.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict

CONTRACT_PATH = Path("memory/auto_edge_discovery_engine_r56/r56_14_24h_pilot_contract.json")


def load_24h_pilot_contract(root: str | Path = ".") -> Dict[str, Any]:
    path = Path(root) / CONTRACT_PATH
    if not path.exists():
        return {
            "contract_loaded": False,
            "pilot_manual_start_ready": False,
            "paper_runtime_started": False,
            "pilot_runtime_started": False,
            "runner_execution_started": False,
            "paper_order_request_created": False,
            "real_order_request_created": False,
            "live_trading": False,
            "network_used": False,
        }
    payload = json.loads(path.read_text(encoding="utf-8"))
    payload["contract_loaded"] = True
    payload["paper_runtime_started"] = False
    payload["pilot_runtime_started"] = False
    payload["runner_execution_started"] = False
    payload["paper_order_request_created"] = False
    payload["real_order_request_created"] = False
    payload["live_trading"] = False
    payload["network_used"] = False
    return payload
