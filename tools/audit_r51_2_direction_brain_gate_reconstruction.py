from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FILES_REQUIRED = [
    "research/direction_brain_gate_reconstruction_r51_2.py",
    "data/direction_brain_gate_reconstruction_r51_2.py",
    "tests/test_direction_brain_gate_reconstruction_r51_2.py",
    "docs/R51_2_DIRECTION_BRAIN_GATE_RECONSTRUCTION.md",
]
FORBIDDEN_TEXT = [
    "create_order", "new_order", "order/test", "/api/v3/order", "/sapi/", "X-MBX-APIKEY",
    "private_endpoint_used = True", "signed_request_used = True", "live_trading = True",
    "paper_trading_started = True", "runtime_parameters_published = True", "real_order_created = True",
    "paper_order_created = True", "grid_search_allowed = True", "threshold_tuning_allowed = True",
    "xgb_retrained = True", "model_weights_persisted = True",
]
REQUIRED_TEXT_BY_FILE = {
    "research/direction_brain_gate_reconstruction_r51_2.py": [
        "VERSION = \"0.45.7.51-r51.2\"",
        "R51_3_TRUE_R48_BRAIN_FEATURE_ALIGNMENT_THEN_SHADOW_REPLAY_NO_ACTIVATION",
        "DIRECTION_BRAIN_GATE_RECONSTRUCTION_COMPLETED",
        "brain_source_temporal_alignment_passed",
        "edge_evidence_approved_for_activation",
        "paper_start_allowed",
        "runtime_parameters_published",
        "real_order_created",
        "FLIPPED_MOMENTUM",
        "BRAIN_ALIGNED_DIRECTION",
        "BRAIN_FILTERED_MEAN_REVERSION",
        "R48_BRAIN_TEMPORAL_ALIGNMENT_NOT_PROVEN",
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

    add("no_network_module_imports", "from urllib" not in all_text and "import requests" not in all_text and "aiohttp" not in all_text)
    add("no_activation_claim", "edge_evidence_approved_for_activation\": True" not in all_text and "paper_start_allowed\": True" not in all_text)
    add("no_training_claim", "xgb_retrained\": True" not in all_text and "model_weights_persisted\": True" not in all_text)
    add("variant_summary_created", "r51_2_direction_variant_replay_summary.csv" in all_text)
    add("brain_alignment_audit_created", "r51_2_brain_source_alignment_audit.csv" in all_text)

    fail = [(n, d) for n, ok, d in checks if not ok]
    print("r51_2_direction_brain_gate_reconstruction_audit_status=" + ("PASS" if not fail else "FAIL"))
    print(f"pass_count={len(checks) - len(fail)}")
    print(f"fail_count={len(fail)}")
    print(f"failures={fail}")
    if fail:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
