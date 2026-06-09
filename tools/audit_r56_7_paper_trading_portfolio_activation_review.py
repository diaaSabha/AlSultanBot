"""Static audit for r56.7 Paper Trading Portfolio Activation Review."""
from __future__ import annotations

import ast
from pathlib import Path
from typing import List, Tuple

VERSION = "0.45.7.56-r56.7-audit"
REQUIRED_FILES = [
    Path("research/paper_trading_portfolio_activation_review_r56_7.py"),
    Path("data/paper_trading_portfolio_activation_review_r56_7.py"),
    Path("tests/test_paper_trading_portfolio_activation_review_r56_7.py"),
    Path("docs/PAPER_TRADING_PORTFOLIO_ACTIVATION_REVIEW_R56_7.md"),
]
FORBIDDEN_IMPORTS = {"requests", "aiohttp", "http.client", "urllib.request", "websocket"}
REQUIRED_SNIPPETS = [
    "SOURCE_R56_6_MANIFEST",
    "r56_7_paper_trading_portfolio_activation_review_report.json",
    "operator_approval_required",
    "operator_approval_granted",
    "paper_runtime_autostart_enabled",
    "paper_start_allowed",
    "real_credentials_loaded",
    "private_endpoint_used",
    "signed_request_used",
    "order_endpoint_used",
    "STANDARD",
    "STRICT",
    "portfolio_kelly_fraction",
    "quarter_kelly_applied",
    "OPERATOR_APPROVAL_REQUIRED_BEFORE_PAPER_RUNTIME_START",
]


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _audit_python_ast(path: Path) -> List[str]:
    failures: List[str] = []
    try:
        tree = ast.parse(_read(path))
    except SyntaxError as exc:
        return [f"SYNTAX_ERROR:{path}:{exc}"]
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name in FORBIDDEN_IMPORTS:
                    failures.append(f"FORBIDDEN_IMPORT:{path}:{alias.name}")
        elif isinstance(node, ast.ImportFrom):
            mod = node.module or ""
            if mod in FORBIDDEN_IMPORTS:
                failures.append(f"FORBIDDEN_IMPORT:{path}:{mod}")
    return failures


def run_audit(root: Path = Path(".")) -> Tuple[List[str], List[str]]:
    passes: List[str] = []
    failures: List[str] = []
    for rel in REQUIRED_FILES:
        path = root / rel
        if path.exists():
            passes.append(f"FILE_EXISTS:{rel}")
        else:
            failures.append(f"FILE_MISSING:{rel}")
    runtime = root / "research/paper_trading_portfolio_activation_review_r56_7.py"
    if runtime.exists():
        text = _read(runtime)
        for snippet in REQUIRED_SNIPPETS:
            if snippet in text:
                passes.append(f"SNIPPET_PRESENT:{snippet}")
            else:
                failures.append(f"SNIPPET_MISSING:{snippet}")
        failures.extend(_audit_python_ast(runtime))
        if "paper_start_allowed\": False" in text or '"paper_start_allowed": False' in text:
            passes.append("PAPER_START_FORCED_FALSE")
        else:
            failures.append("PAPER_START_FORCED_FALSE_MISSING")
        if "operator_approval_granted\": False" in text or '"operator_approval_granted": False' in text:
            passes.append("OPERATOR_APPROVAL_FORCED_FALSE")
        else:
            failures.append("OPERATOR_APPROVAL_FORCED_FALSE_MISSING")
    wrapper = root / "data/paper_trading_portfolio_activation_review_r56_7.py"
    if wrapper.exists():
        failures.extend(_audit_python_ast(wrapper))
    return passes, failures


def main() -> None:
    passes, failures = run_audit(Path("."))
    overall = "PASS" if not failures else "FAIL"
    print(f"r56_7_paper_trading_portfolio_activation_review_audit_status={overall}")
    print(f"overall_status={overall}")
    print(f"version={VERSION}")
    print(f"finding_count={len(passes)+len(failures)}")
    print(f"pass_count={len(passes)}")
    print(f"fail_count={len(failures)}")
    print(f"failures={failures}")
    print("network_used=False")
    print("api_key_required=False")
    print("private_endpoint_used=False")
    print("signed_request_used=False")
    print("order_endpoint_used=False")
    print("real_order_request_created=False")
    print("real_order_submitted=False")
    print("paper_start_allowed=False")
    print("live_trading_enabled=False")
    print("runtime_publish_allowed=False")
    print("config_write_allowed=False")


if __name__ == "__main__":
    main()
