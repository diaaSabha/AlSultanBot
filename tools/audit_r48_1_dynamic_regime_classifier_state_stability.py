"""Static audit for r48.1 Dynamic Regime Classifier + State Stability."""
from __future__ import annotations

import ast
from pathlib import Path
from typing import List, Tuple

ROOT = Path(__file__).resolve().parents[1]
REQUIRED_FILES = [
    "research/dynamic_regime_classifier.py",
    "data/dynamic_regime_classifier_r48_smoke.py",
    "tests/test_dynamic_regime_classifier_state_stability.py",
    "docs/R48_1_DYNAMIC_REGIME_CLASSIFIER_STATE_STABILITY.md",
]
REQUIRED_STRINGS = {
    "research/dynamic_regime_classifier.py": [
        "MIN_BARS_15M",
        "MIN_BARS_1H",
        "MIN_BARS_4H",
        "hurst_rs",
        "atr_ratio",
        "volume_zscore",
        "adx_metrics",
        "price_structure",
        "StateStabilityTracker",
        "compute_mtf_agreement",
        "r48_1_regime_timeline.csv",
        "r48_1_flip_rate_summary.csv",
        "r48_1_state_distribution.csv",
        "r48_1_regime_classifier_report.json",
        "entry_signal_created",
        "xgboost_created",
        "sizing_created",
        "make_state_coverage_symbol_frames",
        "snapshot_from_timeline_row",
        "fixture_state_coverage_passed",
        "regime_snapshot_bridge_created",
    ],
    "research/market_brain_contracts.py": [
        "confidence_label",
        "hurst_1h",
        "state_4h",
        "state_1h",
        "state_15m",
        "mtf_agreement_score",
        "transition_confirmed",
    ],
}
FORBIDDEN_SNIPPETS = [
    "train_test_split",
    "import xgboost",
    "from xgboost",
    "import sklearn",
    "from sklearn",
    "requests.get",
    "httpx",
    "websocket",
    "create_order",
    "submit_order",
    "api_key",
    "secret_key",
]


def _check(condition: bool, label: str, detail: str, failures: List[Tuple[str, str]]) -> None:
    if not condition:
        failures.append((label, detail))


def run_audit() -> int:
    failures: List[Tuple[str, str]] = []
    for rel in REQUIRED_FILES:
        _check((ROOT / rel).exists(), "REQUIRED_FILE", rel, failures)
    for rel in REQUIRED_FILES + ["research/market_brain_contracts.py"]:
        path = ROOT / rel
        if path.exists() and path.suffix == ".py":
            try:
                ast.parse(path.read_text(encoding="utf-8"))
            except SyntaxError as exc:
                failures.append(("AST_PARSE", f"{rel}: {exc}"))
    for rel, needles in REQUIRED_STRINGS.items():
        path = ROOT / rel
        text = path.read_text(encoding="utf-8") if path.exists() else ""
        for needle in needles:
            _check(needle in text, f"REQUIRED_STRING::{needle}", rel, failures)
    classifier_text = (ROOT / "research/dynamic_regime_classifier.py").read_text(encoding="utf-8") if (ROOT / "research/dynamic_regime_classifier.py").exists() else ""
    for snippet in FORBIDDEN_SNIPPETS:
        _check(snippet not in classifier_text, f"FORBIDDEN_SNIPPET::{snippet}", "research/dynamic_regime_classifier.py", failures)
    _check("MIN_RUN_LENGTH" in classifier_text and "MarketState.CHAOS.value: 1" in classifier_text, "CHAOS_IMMEDIATE_RUN_LENGTH", "MIN_RUN_LENGTH", failures)
    _check("REQUIRED_TIMEFRAMES = (\"15m\", \"1h\", \"4h\")" in classifier_text, "THREE_TIMEFRAME_REQUIREMENT", "REQUIRED_TIMEFRAMES", failures)
    _check("metric_count\": 5" in classifier_text, "FIVE_METRIC_REQUIREMENT", "report metric_count", failures)
    _check("internet_fetch_created\": False" in classifier_text, "NO_DIRECT_INTERNET_FETCH", "report flag", failures)

    print("r48_1_audit_status=" + ("PASS" if not failures else "FAIL"))
    print(f"r48_1_audit_pass_count={36 - len(failures)}")
    print(f"r48_1_audit_fail_count={len(failures)}")
    print(f"r48_1_audit_failures={failures}")
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(run_audit())
