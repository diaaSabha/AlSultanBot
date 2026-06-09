from pathlib import Path

REQUIRED_TEXT = {
    "research/paper_runtime_shadow_validation_controlled_micro_sizing_candidate.py": [
        "VERSION = \"0.43.0-r1-r1-patch3\"",
        "def _infer_project_root_from_output_dir",
        "explicit_source_seen",
        "candidate_freeze_decision",
        "controlled_micro_sizing_candidate_frozen",
        '"real_order_request_created": False',
    ],
    "tests/test_paper_runtime_shadow_validation_controlled_micro_sizing_candidate_r1_r1_patch3.py": [
        "test_ready_legacy_fixture_without_project_root_uses_output_dir_parent",
        "test_offline_legacy_fixture_source_network_false_holds",
        "test_private_endpoint_still_blocks_ready_legacy_source",
    ],
}


def main():
    failures = []
    passes = 0
    for rel, snippets in REQUIRED_TEXT.items():
        path = Path(rel)
        if not path.exists():
            failures.append(f"MISSING_FILE:{rel}")
            continue
        text = path.read_text(encoding="utf-8")
        for snippet in snippets:
            if str(snippet) in text:
                passes += 1
            else:
                failures.append(f"MISSING_TEXT:{rel}:{snippet}")
    print(f"audit_status={'PASS' if not failures else 'FAIL'}")
    print(f"pass_count={passes}")
    print(f"fail_count={len(failures)}")
    for item in failures:
        print(item)
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
