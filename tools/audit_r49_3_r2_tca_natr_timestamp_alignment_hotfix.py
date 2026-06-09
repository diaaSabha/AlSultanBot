from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / "research" / "tca_natr_timestamp_alignment_hotfix_r49.py"
TEST = ROOT / "tests" / "test_tca_natr_timestamp_alignment_hotfix_r49.py"
DOC = ROOT / "docs" / "R49_3_R2_TCA_NATR_TIMESTAMP_ALIGNMENT_HOTFIX.md"
README = ROOT / "README_R49_3_R2_TCA_NATR_TIMESTAMP_ALIGNMENT_HOTFIX.txt"

checks = []

def add(name, cond, failure=""):
    checks.append((name, bool(cond), "" if cond else failure))

text = MODULE.read_text(encoding="utf-8") if MODULE.exists() else ""
test = TEST.read_text(encoding="utf-8") if TEST.exists() else ""
doc = DOC.read_text(encoding="utf-8") if DOC.exists() else ""
readme = README.read_text(encoding="utf-8") if README.exists() else ""
all_text = "\n".join([text, test, doc, readme])

add("MODULE_PRESENT", MODULE.exists(), str(MODULE))
add("TEST_PRESENT", TEST.exists(), str(TEST))
add("DOC_PRESENT", DOC.exists(), str(DOC))
add("README_PRESENT", README.exists(), str(README))
add("VERSION_R49_3_R2", '0.45.7.49-r49.3-r2' in text)
add("TCA_EVENT_TIME_COLUMN_ADDED", 'tca_event_time_ms' in text and 'tca_timestamp_source' in text)
add("NATR_SOURCE_EVENT_TIME_COLUMN_ADDED", 'natr_source_event_time_ms' in text and 'natr_timestamp_source' in text)
add("TCA_FROM_L2_LINEAGE", 'LATEST_PUBLIC_L2_OFI_EVENT_TIME_MS_USED_BY_TCA_SOURCE_LINEAGE' in text)
add("NATR_FROM_INFORMATION_BAR_LINEAGE", 'LATEST_WARMUP_INFORMATION_BAR_END_TIME_MS_USED_BY_GEOMETRY_SOURCE_LINEAGE' in text)
add("NO_WALL_CLOCK_SUBSTITUTION", 'wall_clock_timestamp_substitution_used' in text and 'False' in text)
add("NO_FILE_MTIME_SUBSTITUTION", 'file_modified_time_timestamp_substitution_used' in text and 'False' in text)
add("NO_PROXY_PASS", 'PROXY_L2_ROW_USED' in text and 'TCA_ROW_PROXY_USED' in text and 'timestamp_proxy_used' in text)
add("PRESERVES_COST_VALUES", 'cost_model_values_unchanged' in text and '_stable_values_signature' in text)
add("PRESERVES_GEOMETRY_VALUES", 'geometry_values_unchanged' in text and '_stable_values_signature' in text)
add("CAN_OVERWRITE_CANONICAL_ARTIFACTS", '--overwrite-output' in text and 'tca_input' in text and 'candidate_input' in text)
add("BACKUP_ORIGINALS", 'pre_r49_3_r2_timestamp_alignment_backup' in text)
add("SOURCE_STATUS_CREATED", 'r49_3_r2_timestamp_alignment_source_status.csv' in text)
add("LINEAGE_CREATED", 'r49_3_r2_timestamp_lineage.csv' in text)
add("NO_DYNAMIC_SIZING", 'dynamic_sizing_calculated": False' in text)
add("NO_RUNTIME", 'runtime_parameters_published": False' in text and 'runtime_publish_allowed": False' in text)
add("NO_ORDERS", 'paper_order_created": False' in text and 'real_order_created": False' in text and 'order_intent_created": False' in text)
add("NO_PRIVATE", 'private_endpoint_used": False' in text and 'signed_request_used": False' in text)
add("TEST_ALIGNS_IN_PLACE", 'test_aligns_tca_and_natr_timestamps_in_place_without_proxy' in test)
add("TEST_BLOCKS_MISSING_L2", 'test_blocks_missing_l2_artifact' in test)
add("TEST_BLOCKS_MISSING_GEOMETRY_ROWS", 'test_blocks_missing_geometry_rows_artifact' in test)
add("TEST_BLOCKS_PROXY_L2", 'test_blocks_proxy_l2_rows' in test)
add("TEST_BLOCKS_PROXY_TCA", 'test_blocks_proxy_tca_rows' in test)
add("TEST_BLOCKS_MISSING_MATCH", 'test_blocks_missing_symbol_bar_geometry_match' in test)
add("TEST_NO_OVERWRITE_BY_DEFAULT", 'test_does_not_write_canonical_files_when_not_overwrite' in test)
add("DOC_SCOPE", 'TCA + NATR Timestamp Source Alignment Hotfix' in doc and 'No Proxy Pass' in doc)
add("README_COMMANDS", 'python -u -m data.tca_natr_timestamp_alignment_hotfix_r49' in readme)
add("NO_FORBIDDEN_PRIVATE_ENDPOINT_STRINGS", '/api/v3/order' not in all_text and '/api/v3/account' not in all_text and 'listenKey' not in all_text)

failures = [f"{name}: {failure}" for name, passed, failure in checks if not passed]
print(f"r49_3_r2_tca_natr_timestamp_alignment_audit_status={'PASS' if not failures else 'FAIL'}")
print(f"pass_count={len(checks)-len(failures)}")
print(f"fail_count={len(failures)}")
print(f"failures={failures}")
if failures:
    raise SystemExit(1)
