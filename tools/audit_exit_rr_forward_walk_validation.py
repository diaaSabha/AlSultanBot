import ast
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

REQUIRED_FILES = [
    "research/exit_rr_forward_walk_validation_constants.py",
    "research/exit_rr_forward_walk_validation_engine.py",
    "tests/test_exit_rr_forward_walk_validation_static.py",
    "tools/audit_exit_rr_forward_walk_validation.py",
    "docs/EXIT_RR_FORWARD_WALK_VALIDATION.md",
    "requirements-exit-rr-forward-walk-validation.txt",
    "RUN_CLEANFULL_v0.45.6.9.ps1",
]

REQUIRED_TOKENS = [
    "FORWARD_WALK_VALIDATION_OPTIMIZED_EXIT_RR_REAL_DATA_VIRTUAL_TRADER_ONLY",
    "EXIT_RR_FORWARD_WALK_VALIDATION_COMPLETED",
    "EXIT_RR_FORWARD_WALK_VALIDATION_READY_FOR_PAPER_RUNTIME_READINESS_REVIEW",
    "TRAIN_SELECTION_CONTEXT",
    "FORWARD_VALIDATION",
    "FORWARD_TEST",
    "exit_rr_forward_walk_windows.csv",
    "exit_rr_forward_walk_cell_stability.csv",
    "exit_rr_forward_walk_trade_decisions.csv",
    "exit_rr_forward_walk_validation_report.json",
    "real_money_execution_enabled",
    "virtual_trader_only",
]

FORBIDDEN_TOKENS = [
    "send_order(",
    "create_order(",
    "real_order_request_created = True",
    "live_trading_enabled = True",
    "api_key_required = True",
]


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8") if path.exists() else ""


def run_audit():
    findings = []

    def add(status, check, detail):
        findings.append({"status": status, "check": check, "detail": detail})

    for rel in REQUIRED_FILES:
        path = ROOT / rel
        add("PASS" if path.exists() else "FAIL", "REQUIRED_FILE", rel)
        if path.suffix == ".py" and path.exists():
            try:
                ast.parse(_read(path))
                add("PASS", "AST_PARSE", rel)
            except SyntaxError as exc:
                add("FAIL", "AST_PARSE", f"{rel}: {exc}")

    combined = "\n".join(_read(ROOT / rel) for rel in REQUIRED_FILES if (ROOT / rel).exists())
    runtime_combined = "\n".join(_read(ROOT / rel) for rel in ["research/exit_rr_forward_walk_validation_engine.py", "research/exit_rr_forward_walk_validation_constants.py"] if (ROOT / rel).exists())
    for token in REQUIRED_TOKENS:
        add("PASS" if token in combined else "FAIL", "REQUIRED_TOKEN", token)
    for token in FORBIDDEN_TOKENS:
        add("PASS" if token not in runtime_combined else "FAIL", "FORBIDDEN_TOKEN_ABSENT", token)

    fail_count = sum(1 for f in findings if f["status"] == "FAIL")
    return {"overall_status": "PASS" if fail_count == 0 else "FAIL", "pass_count": len(findings) - fail_count, "fail_count": fail_count, "findings": findings}


if __name__ == "__main__":
    print(json.dumps(run_audit(), indent=2))
