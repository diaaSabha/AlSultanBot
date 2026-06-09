"""Static audit for r56.8 paper runtime start contract."""
from __future__ import annotations

import ast
from pathlib import Path

VERSION = "0.45.7.56-r56.8-r1-audit"
RUNTIME_FILES = [
    Path("research/paper_runtime_start_contract_r56_8.py"),
    Path("data/paper_runtime_start_contract_r56_8.py"),
    Path("tests/test_paper_runtime_start_contract_r56_8.py"),
    Path("docs/PAPER_RUNTIME_START_CONTRACT_R56_8.md"),
]
REQUIRED_STRINGS = [
    "Operator Approval Gate + Paper Runtime Start Contract",
    "operator_approval_required",
    "operator_approval_granted",
    "paper_runtime_start_allowed",
    "paper_runtime_started",
    "paper_runtime_autostart_enabled",
    "real_credentials_loaded",
    "paper_order_request_created",
    "real_order_request_created",
    "live_trading",
    "no_real_credentials_confirmed",
    "no_real_orders_confirmed",
    "no_autostart_confirmed",
    "r56_8_operator_approval_template.json",
]
FORBIDDEN_RUNTIME_STRINGS = [
    "requests.", "aiohttp", "urllib.request", "binance", "api_secret", "secret_key",
    "create_order", "submit_order", "send_order", "live_order",
]
FORBIDDEN_EXECUTABLE_CALLS = {
    "create_order", "submit_order", "send_order", "live_order", "real_order_submit",
}
ALLOWED_STATUS_FIELDS = {
    "real_order_submitted", "real_order_request_created", "paper_order_request_created",
}


def _call_name(node: ast.AST) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        base = _call_name(node.value)
        return f"{base}.{node.attr}" if base else node.attr
    return ""



def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def main() -> None:
    failures = []
    pass_count = 0
    for path in RUNTIME_FILES:
        if path.exists():
            pass_count += 1
        else:
            failures.append(f"MISSING_FILE:{path}")
    runtime = Path("research/paper_runtime_start_contract_r56_8.py")
    if runtime.exists():
        text = read(runtime)
        tree = None
        try:
            tree = ast.parse(text)
            pass_count += 1
        except SyntaxError as exc:
            failures.append(f"SYNTAX_ERROR:{exc}")
        for needle in REQUIRED_STRINGS:
            if needle in text:
                pass_count += 1
            else:
                failures.append(f"MISSING_REQUIRED_STRING:{needle}")
        lowered = text.lower()
        for forbidden in FORBIDDEN_RUNTIME_STRINGS:
            if forbidden.lower() in lowered:
                # Allow required safety/status fields such as real_order_submitted=False;
                # these are not executable order APIs and are intentionally emitted.
                if forbidden.lower() in ALLOWED_STATUS_FIELDS:
                    pass_count += 1
                else:
                    failures.append(f"FORBIDDEN_RUNTIME_STRING:{forbidden}")
            else:
                pass_count += 1
        if tree is not None:
            called_names = {_call_name(node.func).lower() for node in ast.walk(tree) if isinstance(node, ast.Call)}
            forbidden_calls = sorted(name for name in called_names if name.split(".")[-1] in FORBIDDEN_EXECUTABLE_CALLS)
            if forbidden_calls:
                failures.append(f"FORBIDDEN_EXECUTABLE_ORDER_CALLS:{forbidden_calls}")
            else:
                pass_count += 1
        if "paper_runtime_started\": False" in text or '"paper_runtime_started", False' in text:
            pass_count += 1
        else:
            failures.append("PAPER_RUNTIME_STARTED_FALSE_NOT_ENFORCED")
        if "paper_runtime_autostart_enabled\": False" in text or '"paper_runtime_autostart_enabled", False' in text:
            pass_count += 1
        else:
            failures.append("AUTOSTART_FALSE_NOT_ENFORCED")
    else:
        failures.append("MISSING_RUNTIME_FILE")

    fail_count = len(failures)
    print(f"r56_8_paper_runtime_start_contract_audit_status={'PASS' if fail_count == 0 else 'FAIL'}")
    print(f"overall_status={'PASS' if fail_count == 0 else 'FAIL'}")
    print(f"version={VERSION}")
    print(f"finding_count={pass_count + fail_count}")
    print(f"pass_count={pass_count}")
    print(f"fail_count={fail_count}")
    print(f"failures={failures}")
    print("network_used=False")
    print("api_key_required=False")
    print("private_endpoint_used=False")
    print("signed_request_used=False")
    print("order_endpoint_used=False")
    print("paper_order_request_created=False")
    print("real_order_request_created=False")
    print("real_order_submitted=False")
    print("paper_runtime_autostart_enabled=False")
    print("live_trading_enabled=False")
    print("runtime_publish_allowed=False")
    print("config_write_allowed=False")


if __name__ == "__main__":
    main()
