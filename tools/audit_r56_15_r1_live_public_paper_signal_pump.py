from __future__ import annotations

import ast
from pathlib import Path

VERSION = "0.45.7.56-r56.15-r1-audit"
FILES = [
    Path("research/live_public_paper_signal_pump_r56_15_r1.py"),
    Path("data/live_public_paper_signal_pump_r56_15_r1.py"),
    Path("runtime/live_public_paper_signal_pump_r56_15_r1.py"),
]
FORBIDDEN_CALL_NAMES = {
    "create_order",
    "submit_order",
    "send_order",
    "place_order",
    "cancel_order",
    "withdraw",
    "transfer",
    "load_api_key",
}
FORBIDDEN_STRING_FRAGMENTS = [
    "api/v3/order",
    "fapi/v1/order",
    "sapi/",
    "signature=",
    "X-MBX-APIKEY",
    "api_key_input_allowed=True",
    "private_endpoint_used=True",
    "signed_request_used=True",
    "order_endpoint_used=True",
    "real_order_request_created=True",
    "real_order_submitted=True",
    "live_trading=True",
]
REQUIRED_STRINGS = [
    "paper_order_request_created",
    "real_order_request_created",
    "real_order_submitted",
    "live_trading",
    "private_endpoint_used",
    "signed_request_used",
    "order_endpoint_used",
    "public_market_data_read",
    "R56_15_LEDGER",
]


def main() -> int:
    findings = []
    failures = []
    for path in FILES:
        exists = path.exists()
        findings.append((f"FILE_EXISTS:{path.as_posix()}", exists))
        if not exists:
            failures.append(f"MISSING_FILE:{path.as_posix()}")
            continue
        text = path.read_text(encoding="utf-8")
        try:
            ast.parse(text)
            findings.append((f"AST_PARSE:{path.as_posix()}", True))
        except SyntaxError as exc:
            findings.append((f"AST_PARSE:{path.as_posix()}", False))
            failures.append(f"AST_PARSE_FAILED:{path.as_posix()}:{exc}")
            continue
        if path.as_posix() == "research/live_public_paper_signal_pump_r56_15_r1.py":
            for needle in REQUIRED_STRINGS:
                ok = needle in text
                findings.append((f"REQUIRED_STRING:{path.as_posix()}:{needle}", ok))
                if not ok:
                    failures.append(f"MISSING_REQUIRED_STRING:{needle}")
        for forbidden in FORBIDDEN_STRING_FRAGMENTS:
            ok = forbidden not in text
            findings.append((f"FORBIDDEN_STRING_ABSENT:{path.as_posix()}:{forbidden}", ok))
            if not ok:
                failures.append(f"FORBIDDEN_STRING:{forbidden}")
        tree = ast.parse(text)
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                name = ""
                if isinstance(node.func, ast.Name):
                    name = node.func.id
                elif isinstance(node.func, ast.Attribute):
                    name = node.func.attr
                if name in FORBIDDEN_CALL_NAMES:
                    failures.append(f"FORBIDDEN_CALL:{path.as_posix()}:{name}")
                    findings.append((f"FORBIDDEN_CALL_ABSENT:{path.as_posix()}:{name}", False))
    pass_count = sum(1 for _, ok in findings if ok)
    fail_count = len(findings) - pass_count + len(set(failures))
    overall = "PASS" if not failures else "FAIL"
    print(f"r56_15_r1_live_public_paper_signal_pump_audit_status={overall}")
    print(f"overall_status={overall}")
    print(f"version={VERSION}")
    print(f"finding_count={len(findings)}")
    print(f"pass_count={pass_count}")
    print(f"fail_count={0 if overall == 'PASS' else fail_count}")
    print(f"failures={failures}")
    print("network_used=False")
    print("api_key_required=False")
    print("private_endpoint_used=False")
    print("signed_request_used=False")
    print("order_endpoint_used=False")
    print("paper_order_request_created=False")
    print("real_order_request_created=False")
    print("real_order_submitted=False")
    print("live_trading_enabled=False")
    print("runtime_publish_allowed=False")
    print("config_write_allowed=False")
    return 0 if overall == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
