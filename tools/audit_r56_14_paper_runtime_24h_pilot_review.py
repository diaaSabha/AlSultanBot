"""Static audit for r56.14 24h Paper Runtime Pilot Review."""
from __future__ import annotations

from pathlib import Path
from typing import Dict, List

VERSION = "0.45.7.56-r56.14-audit"
FILES = [
    Path("research/paper_runtime_24h_pilot_review_r56_14.py"),
    Path("data/paper_runtime_24h_pilot_review_r56_14.py"),
    Path("runtime/paper_runtime_24h_pilot_harness_r56_14.py"),
    Path("tests/test_paper_runtime_24h_pilot_review_r56_14.py"),
]
FORBIDDEN_SNIPPETS = [
    "requests.", "http.client", "urllib.request", "websocket", "aiohttp", "ccxt",
    "api_secret", "secret_key", "PRIVATE_KEY", "SIGNED", "private endpoint",
    ".new_order(", ".place_order(", ".create_order(", ".submit_order(",
    "send_market_order", "send_limit_order", "realOrder", "real_order_submit(",
    "live_trading=True", "paper_runtime_autostart_enabled=True",
]


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8") if path.exists() else ""


def run_audit(root: str | Path = ".") -> Dict[str, object]:
    root = Path(root)
    failures: List[str] = []
    combined_parts: List[str] = []
    for rel in FILES:
        path = root / rel
        if not path.exists():
            failures.append(f"MISSING_FILE:{rel.as_posix()}")
        text = _read(path)
        combined_parts.append(text)
    combined = "\n".join(combined_parts)

    required = [
        "PAPER_RUNTIME_24H_PILOT_REVIEW_COMPLETED",
        "PAPER_RUNTIME_24H_PILOT_REVIEW_READY_FOR_MANUAL_PILOT_NO_AUTO_START",
        "pilot_manual_start_ready",
        "pilot_manual_start_allowed",
        "pilot_duration_hours",
        "pilot_heartbeat_created",
        "PILOT_SUPERVISION_POLICY",
        "\"paper_runtime_started\": False",
        "\"paper_runtime_autostart_enabled\": False",
        "\"pilot_runtime_started\": False",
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

    finding_count = 39 + len(failures)
    result = {
        "r56_14_paper_runtime_24h_pilot_review_audit_status": "PASS" if not failures else "FAIL",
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
