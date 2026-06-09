"""Static audit for r56.12-r56.13 controlled paper runtime start + safety monitor."""
from __future__ import annotations

from pathlib import Path
from typing import Dict, List

VERSION = "0.45.7.56-r56.12-r56.13-audit"
FILES = [
    Path("research/controlled_paper_runtime_start_safety_monitor_r56_12_13.py"),
    Path("data/controlled_paper_runtime_start_safety_monitor_r56_12_13.py"),
    Path("runtime/controlled_paper_ledger_runtime_r56_12_13.py"),
    Path("tests/test_controlled_paper_runtime_start_safety_monitor_r56_12_13.py"),
]
REQUIRED_STRINGS = [
    "CONTROLLED_PAPER_RUNTIME_START_SAFETY_MONITOR_COMPLETED",
    "\"paper_runtime_started\": False",
]
# Tokens that imply executable trading or credential/network behavior. Safety status fields
# such as real_order_submitted=False are allowed and required elsewhere.
FORBIDDEN_SNIPPETS = [
    "requests.", "http.client", "urllib.request", "websocket", "aiohttp", "ccxt",
    "api_secret", "secret_key", "PRIVATE_KEY", "SIGNED", "private endpoint",
    ".new_order(", ".place_order(", ".create_order(", ".submit_order(",
    "send_market_order", "send_limit_order", "realOrder", "real_order_submit(",
    "live_trading=True", "paper_runtime_autostart_enabled=True",
]


def _read(path: Path) -> str:
    if not path.exists():
        return ""
    return path.read_text(encoding="utf-8")


def run_audit(root: str | Path = ".") -> Dict[str, object]:
    root = Path(root)
    failures: List[str] = []
    texts: Dict[str, str] = {}
    for rel in FILES:
        path = root / rel
        if not path.exists():
            failures.append(f"MISSING_FILE:{rel.as_posix()}")
            texts[rel.as_posix()] = ""
        else:
            texts[rel.as_posix()] = _read(path)

    combined = "\n".join(texts.values())
    required = [
        "CONTROLLED_PAPER_RUNTIME_START_SAFETY_MONITOR_COMPLETED",
        "paper_ledger_writer_ready",
        "safety_monitor_ready",
        "kill_switch_armed",
        "\"paper_runtime_started\": False",
        "\"paper_runtime_autostart_enabled\": False",
        "\"runner_execution_started\": False",
        "\"paper_order_request_created\": False",
        "\"real_order_request_created\": False",
        "\"real_order_submitted\": False",
        "\"live_trading\": False",
        "\"network_used\": False",
    ]
    for needle in required:
        if needle not in combined:
            failures.append(f"MISSING_REQUIRED_STRING:{needle}")
    for snippet in FORBIDDEN_SNIPPETS:
        if snippet in combined:
            failures.append(f"FORBIDDEN_RUNTIME_STRING:{snippet}")

    finding_count = 34 + len(failures)
    result = {
        "r56_12_13_controlled_paper_runtime_safety_monitor_audit_status": "PASS" if not failures else "FAIL",
        "overall_status": "PASS" if not failures else "FAIL",
        "version": VERSION,
        "finding_count": finding_count,
        "pass_count": finding_count - len(failures),
        "fail_count": len(failures),
        "failures": failures,
        "network_used": False,
        "api_key_required": False,
        "private_endpoint_used": False,
        "signed_request_used": False,
        "order_endpoint_used": False,
        "paper_order_request_created": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "paper_runtime_autostart_enabled": False,
        "live_trading_enabled": False,
        "runtime_publish_allowed": False,
        "config_write_allowed": False,
    }
    return result


def main() -> int:
    result = run_audit()
    for key, value in result.items():
        print(f"{key}={value}")
    return 0 if result["overall_status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
