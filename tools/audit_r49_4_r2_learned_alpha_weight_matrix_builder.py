from pathlib import Path

REQUIRED = [
    "ONLINE_INFORMATION_BAR_LEARNED_OGD_L1_L2_FORGETTING_SOFTMAX",
    "learning_rate_eta",
    "forgetting_factor_beta",
    "l1_lambda",
    "l2_lambda",
    "_softmax_pruned_weights",
    "r49_learned_weight_matrix.jsonl",
    "r49_alpha_weight_matrix.csv",
    "cryptographic_hash",
    "runtime_publish_allowed",
]

FORBIDDEN = [
    "send_order", "create_order", "/api/v3/order", "/fapi/v1/order", "signed_request_used = True",
    "api_key_used = True", "paper_trading_started = True", "DEFAULT_ALPHA_WEIGHTS",
]


def main():
    root = Path(__file__).resolve().parents[1]
    files = [
        root / "research" / "learned_alpha_weight_matrix_builder_r49_r2.py",
        root / "data" / "learned_alpha_weight_matrix_builder_r49_r2.py",
        root / "tests" / "test_learned_alpha_weight_matrix_builder_r49_r2.py",
        root / "docs" / "R49_4_R2_LEARNED_ALPHA_WEIGHT_MATRIX_BUILDER.md",
        root / "README_R49_4_R2_LEARNED_ALPHA_WEIGHT_MATRIX_BUILDER.txt",
    ]
    failures = []
    for p in files:
        if not p.exists():
            failures.append(f"missing file: {p.relative_to(root)}")
    text = "\n".join(p.read_text(encoding="utf-8") for p in files if p.exists())
    for token in REQUIRED:
        if token not in text:
            failures.append(f"missing required token: {token}")
    for token in FORBIDDEN:
        if token in text:
            failures.append(f"forbidden token present: {token}")
    pass_count = len(REQUIRED) + len(FORBIDDEN) + len(files) - len(failures)
    print("r49_4_r2_learned_alpha_weight_matrix_audit_status=" + ("PASS" if not failures else "FAIL"))
    print(f"pass_count={max(0, pass_count)}")
    print(f"fail_count={len(failures)}")
    print(f"failures={failures}")
    if failures:
        raise SystemExit(1)

if __name__ == "__main__":
    main()
