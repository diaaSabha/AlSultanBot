from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / "research" / "dynamic_sizing_input_contract_builder_r49_r1.py"
TEST = ROOT / "tests" / "test_dynamic_sizing_input_contract_builder_r49_r1.py"
DOC = ROOT / "docs" / "R49_3_R1_DYNAMIC_SIZING_INPUT_CONTRACT_TIMESTAMP_HARDENING.md"
README = ROOT / "README_R49_3_R1_DYNAMIC_SIZING_INPUT_CONTRACT_TIMESTAMP_HARDENING.txt"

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
add("VERSION_R49_3_R1", '0.45.7.49-r49.3-r1' in text)
add("CONTRACT_TIMESTAMP_HARDENED", 'SizingInputContract_v1_timestamp_hardened' in text)
add("TCA_TIMESTAMP_REQUIRED", 'tca_event_time_ms' in text and 'REQUIRED_TCA_COLUMNS' in text)
add("NATR_TIMESTAMP_REQUIRED", 'natr_source_event_time_ms' in text and 'REQUIRED_CANDIDATE_COLUMNS' in text)
add("FIVE_SOURCE_SYNC_MAP", 'market_l2_event_time_ms' in text and 'alpha_event_time_ms' in text and 'portfolio_event_time_ms' in text and 'tca_event_time_ms' in text and 'natr_source_event_time_ms' in text)
add("MISSING_TIMESTAMP_REJECTION", 'CONTRACT_REJECTED_MISSING_SOURCE_TIMESTAMP' in text)
add("STALE_OR_DESYNC_REJECTION", 'CONTRACT_REJECTED_STALE_OR_DESYNCED_SOURCE' in text)
add("SYNC_SOURCE_COUNT_RECORDED", 'sync_source_count' in text)
add("SYNC_ALL_SOURCES_RECORDED", 'sync_covered_all_required_sources' in text)
add("IMMUTABLE_FROZEN_DATACLASS", '@dataclass(frozen=True)' in text)
add("SHA256_SEAL", 'seal_hash_sha256' in text and 'canonical_hash' in text)
add("SOURCE_HASH_BUNDLE", 'source_hash_bundle_sha256' in text and 'source_hashes' in text)
add("NO_PROXY_PASS", 'PROXY_SOURCE_USED' in text and 'fail_on_any_proxy_source' in text)
add("ABSOLUTE_RISK_CAPACITY", 'available_risk_capacity_usd' in text and 'NAV * R_global' in doc)
add("INPUT_QUALITY_RATIO", 'input_quality_ratio' in text and 'IQR' in doc)
add("NO_DYNAMIC_SIZING_CALC", 'dynamic_sizing_calculated": False' in text)
add("NO_RUNTIME_PUBLISH", 'runtime_parameters_published": False' in text and 'runtime_publish_allowed": False' in text)
add("NO_ORDERS", 'order_endpoint_used": False' in text and 'order_intent_created": False' in text)
add("NO_PRIVATE_ENDPOINTS", 'private_endpoint_used": False' in text and 'signed_request_used": False' in text)
add("TEST_ACCEPTS_ALL_FIVE_TIMESTAMPS", 'test_accepts_only_when_all_five_source_timestamps_are_coherent' in test)
add("TEST_REJECTS_MISSING_TCA_TIMESTAMP", 'test_rejects_missing_tca_timestamp_schema' in test)
add("TEST_REJECTS_MISSING_NATR_TIMESTAMP", 'test_rejects_missing_natr_source_timestamp_schema' in test)
add("TEST_REJECTS_STALE_TCA", 'test_rejects_stale_tca_timestamp_even_when_schema_valid' in test)
add("TEST_REJECTS_STALE_NATR", 'test_rejects_stale_natr_timestamp_even_when_schema_valid' in test)
add("TEST_REJECTS_PROXY", 'test_rejects_proxy_sources' in test)
add("DOC_NO_PROXY_PASS", 'No Proxy Pass' in doc)
add("DOC_NO_RUNTIME", 'No Runtime' in doc)
add("DOC_NO_ORDERS", 'No Orders' in doc)
add("README_COMMANDS", 'python -u -m data.dynamic_sizing_input_contract_builder_r49_r1' in readme)
add("NO_FORBIDDEN_PRIVATE_ENDPOINT_STRING", '/api/v3/order' not in all_text and '/api/v3/account' not in all_text and 'listenKey' not in all_text)

failures = [f"{name}: {failure}" for name, passed, failure in checks if not passed]
print(f"r49_3_r1_dynamic_sizing_input_contract_timestamp_hardening_audit_status={'PASS' if not failures else 'FAIL'}")
print(f"pass_count={len(checks)-len(failures)}")
print(f"fail_count={len(failures)}")
print(f"failures={failures}")
if failures:
    raise SystemExit(1)
