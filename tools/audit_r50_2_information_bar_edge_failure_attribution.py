"""Static audit for r50.2 Information-Bar Edge Failure Attribution."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / "research" / "information_bar_edge_failure_attribution_r50_2.py"
TEST = ROOT / "tests" / "test_information_bar_edge_failure_attribution_r50_2.py"
DOC = ROOT / "docs" / "R50_2_INFORMATION_BAR_EDGE_FAILURE_ATTRIBUTION.md"

checks = []
failures = []


def check(name, condition, detail=""):
    checks.append((name, bool(condition), detail))
    if not condition:
        failures.append(f"{name}:{detail}")

text = MODULE.read_text(encoding="utf-8") if MODULE.exists() else ""
check("module_exists", MODULE.exists(), str(MODULE))
check("tests_exist", TEST.exists(), str(TEST))
check("docs_exist", DOC.exists(), str(DOC))
check("version_r50_2", 'VERSION = "0.45.7.50-r50.2"' in text)
check("diagnostic_only_no_redesign", '"redesign_created": False' in text and '"new_candidate_created": False' in text)
check("no_tuning", '"grid_search_allowed": False' in text and '"threshold_tuning_allowed": False' in text and '"parameter_tuning_used": False' in text)
check("no_runtime", '"runtime_publish_allowed": False' in text and '"runtime_parameters_published": False' in text)
check("no_orders", '"orders_not_created": True' in text and '"order_intent_created": False' in text)
check("no_paper_start", '"paper_start_disabled": True' in text and '"paper_trading_started": False' in text)
check("r50_1_inputs", "DEFAULT_R50_1_REPORT" in text and "DEFAULT_R50_1_TRADES" in text and "DEFAULT_R50_1_DECISIONS" in text)
check("candidate_failure_attribution", "def candidate_failure_attribution" in text and "primary_root_cause" in text)
check("directional_signal_diagnostics", "def directional_signal_diagnostics" in text and "OFI_DIRECTION_INVERSION_SUSPECTED" in text)
check("alpha_gate_breakdown", "def alpha_gate_failure_breakdown" in text and "block_reason" in text)
check("horizon_diagnostic_only", "def horizon_diagnostics" in text and "DIAGNOSTIC_ONLY_HORIZON_SENSITIVITY_NOT_PARAMETER_SELECTION" in text)
check("regime_breakdown", "def regime_breakdown" in text and "volatility_regime_bucket" in text)
check("adverse_postmortem", "def adverse_selection_postmortem" in text and "maker_adverse_selection_failure_suspected" in text)
check("source_status_output", "r50_2_source_status.csv" in text)
check("integrity_audit_output", "r50_2_integrity_audit.csv" in text)
check("console_summary", "--- PRIMARY FAILURE ATTRIBUTION ---" in text and "--- FINAL VERDICT ---" in text)
check("output_report", "r50_2_information_bar_edge_failure_attribution_report.json" in text)
check("next_step_review_only", "R50_3_EDGE_REDESIGN_ITERATION_ALLOWED_AFTER_OPERATOR_REVIEW" in text)

pass_count = sum(1 for _, ok, _ in checks if ok)
fail_count = sum(1 for _, ok, _ in checks if not ok)
status = "PASS" if fail_count == 0 else "FAIL"
print(f"r50_2_edge_failure_attribution_audit_status={status}")
print(f"pass_count={pass_count}")
print(f"fail_count={fail_count}")
print(f"failures={failures}")
if fail_count:
    sys.exit(1)
