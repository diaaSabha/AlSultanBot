from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FILES_REQUIRED = [
    "research/edge_evidence_post_replay_triage_r51_1.py",
    "data/edge_evidence_post_replay_triage_r51_1.py",
    "tests/test_edge_evidence_post_replay_triage_r51_1.py",
    "docs/R51_1_EDGE_EVIDENCE_POST_REPLAY_TRIAGE.md",
]
FORBIDDEN_TEXT = [
    "create_order", "new_order", "order/test", "/api/v3/order", "/sapi/", "X-MBX-APIKEY",
    "private_endpoint_used = True", "signed_request_used = True", "live_trading = True",
    "paper_trading_started = True", "runtime_parameters_published = True", "real_order_created = True",
    "paper_order_created = True", "grid_search_allowed = True", "threshold_tuning_allowed = True",
]
REQUIRED_TEXT_BY_FILE = {
    "research/edge_evidence_post_replay_triage_r51_1.py": [
        "VERSION = \"0.45.7.51-r51.1\"",
        "actual_replay_trade_sample_sufficiency_passed",
        "mixed_sample_gate_contract_detected",
        "EDGE_FAILED_WITH_SUFFICIENT_REPLAY_SAMPLE",
        "R51_2_DIRECTION_AND_R48_BRAIN_GATE_RECONSTRUCTION_NO_ACTIVATION",
        "runtime_parameters_published",
        "real_order_created",
        "paper_start_allowed",
    ],
}


def main() -> None:
    checks = []

    def add(name: str, passed: bool, detail: str = "") -> None:
        checks.append((name, passed, detail))

    for rel in FILES_REQUIRED:
        add(f"required_file::{rel}", (ROOT / rel).exists())

    for rel in FILES_REQUIRED:
        path = ROOT / rel
        if not path.exists() or path.suffix != ".py":
            continue
        try:
            ast.parse(path.read_text(encoding="utf-8"))
            add(f"python_ast_parse::{rel}", True)
        except SyntaxError as exc:
            add(f"python_ast_parse::{rel}", False, str(exc))

    all_text = "\n".join((ROOT / rel).read_text(encoding="utf-8", errors="ignore") for rel in FILES_REQUIRED if (ROOT / rel).exists())
    for token in FORBIDDEN_TEXT:
        add(f"forbidden_text_absent::{token}", token not in all_text)

    for rel, tokens in REQUIRED_TEXT_BY_FILE.items():
        text = (ROOT / rel).read_text(encoding="utf-8", errors="ignore") if (ROOT / rel).exists() else ""
        for token in tokens:
            add(f"required_text::{rel}::{token}", token in text)

    add("no_network_module_imports", "from urllib" not in all_text and "import requests" not in all_text)
    add("no_strategy_activation_claim", "strategy_runtime_enabled\": True" not in all_text and "paper_start_allowed\": True" not in all_text)
    add("triage_creates_direction_attribution", "r51_1_direction_attribution.csv" in all_text)

    fail = [(n, d) for n, ok, d in checks if not ok]
    print("r51_1_edge_evidence_post_replay_triage_audit_status=" + ("PASS" if not fail else "FAIL"))
    print(f"pass_count={len(checks) - len(fail)}")
    print(f"fail_count={len(fail)}")
    print(f"failures={fail}")
    if fail:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
