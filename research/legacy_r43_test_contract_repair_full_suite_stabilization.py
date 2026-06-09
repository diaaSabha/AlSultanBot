"""
Mega Step r43.0-r1-r1
Legacy r43 Test Contract Repair + Full Suite Stabilization

Paper Runtime Only / Public Live Data Evidence / No Real Credentials /
No Private Endpoint Execution / No Signed Requests / No Orders / No Live Trading

Purpose
-------
This module is intentionally a contract-repair and stabilization layer. It does
not create a strategy, does not activate a sizing candidate, and does not trade.
It scans legacy r43 tests/reports for stale contract assertions, installs a
small compatibility helper when requested, and writes project-local evidence
artifacts that make the next full-suite run auditable.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import re
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

STEP_ID = "r43.0-r1-r1"
VERSION = "0.43.0-r1-r1"
STEP_NAME = "Legacy r43 Test Contract Repair + Full Suite Stabilization"
OUTPUT_DIRNAME = "legacy_r43_test_contract_repair_full_suite_stabilization"

STATUS_COMPLETED = "LEGACY_R43_TEST_CONTRACT_REPAIR_FULL_SUITE_STABILIZATION_COMPLETED"
DECISION_READY_FOR_LOCAL_FULL_SUITE = (
    "LEGACY_R43_TEST_CONTRACT_REPAIR_READY_FOR_LOCAL_FULL_SUITE_STABILIZATION_NO_ACTIVATION"
)
DECISION_STABILIZED_READY_FOR_REVIEW = (
    "LEGACY_R43_TEST_CONTRACT_REPAIR_FULL_SUITE_STABILIZED_READY_FOR_REVIEW_NO_ACTIVATION"
)
DECISION_BLOCKED = (
    "LEGACY_R43_TEST_CONTRACT_REPAIR_BLOCKED_BY_SAFETY_OR_CONTRACT_ISSUE_NO_ACTIVATION"
)

ACCEPTED_R43_STEP_IDS = (
    "r43.0",
    "r43.0-r1",
    "r43.0-r1-r1",
    "43.0",
    "43.0-r1",
    "43.0-r1-r1",
)

ACCEPTED_R43_DECISIONS = (
    "CONTROLLED_MICRO_SIZING_POLICY_READY_FOR_SHADOW_VALIDATION_NO_ACTIVATION",
    "PAPER_RUNTIME_SHADOW_VALIDATION_READY_FOR_REVIEW_NO_ACTIVATION",
    "PAPER_RUNTIME_SHADOW_VALIDATION_REPAIR_READY_FOR_REVIEW_NO_ACTIVATION",
    "SHADOW_VALIDATION_REPAIR_READY_FOR_REVIEW_NO_ACTIVATION",
    "LEGACY_R43_TEST_CONTRACT_REPAIR_READY_FOR_LOCAL_FULL_SUITE_STABILIZATION_NO_ACTIVATION",
    "LEGACY_R43_TEST_CONTRACT_REPAIR_FULL_SUITE_STABILIZED_READY_FOR_REVIEW_NO_ACTIVATION",
)

# Fields that must not be true in this step or in any accepted source report.
# Public network evidence may be true; private/execution/auth/order surfaces may not.
HARD_FALSE_SAFETY_FIELDS = (
    "real_credentials_used",
    "api_key_required",
    "api_key_input_allowed",
    "api_key_used",
    "private_endpoint_used",
    "private_endpoint_execution_enabled",
    "signed_request_used",
    "account_endpoint_used",
    "order_endpoint_used",
    "order_request_endpoint_used",
    "real_order_request_created",
    "real_order_submitted",
    "live_order_submitted",
    "real_trade_executed",
    "live_trading_enabled",
    "live_trading_allowed",
    "candidate_activated",
    "controlled_micro_sizing_activated",
    "paper_runtime_candidate_activated",
    "runtime_publish_allowed",
    "config_write_allowed",
    "strategy_runtime_promoted",
    "production_trading_enabled",
)

# Fields that are allowed to be true only when they are public-data evidence,
# not private/authenticated execution.
PUBLIC_NETWORK_FIELDS = (
    "network_used",
    "public_network_used",
    "public_network_requests_executed",
    "public_endpoint_used",
    "public_live_data_evidence_used",
)

REQUIRED_OUTPUT_FILES = (
    "legacy_r43_contract_repair_report.json",
    "legacy_r43_contract_findings.csv",
    "legacy_r43_full_suite_stabilization_manifest.json",
)

LEGACY_TEST_PATTERNS: Tuple[Tuple[str, re.Pattern[str], str, str], ...] = (
    (
        "STRICT_NETWORK_USED_FALSE_ASSERTION",
        re.compile(r"(?:assertFalse|assert\s+not|assertEqual\s*\()([^\n]{0,120}network_used[^\n]{0,120})", re.IGNORECASE),
        "Public live data evidence may set network_used/public_network_used true. The repaired contract must block private/auth/order endpoints instead of blindly blocking public network evidence.",
        "Replace direct network_used=False assertions with assert_r43_public_network_policy(report).",
    ),
    (
        "STRICT_SINGLE_DECISION_ASSERTION",
        re.compile(r"assertEqual\s*\([^\n]{0,220}(?:decision|mega_step_decision|shadow_validation_decision)[^\n]{0,220}\)", re.IGNORECASE),
        "Legacy r43/r43-r1 tests can assert one old decision string and fail after the repair decision is introduced.",
        "Use assert_r43_decision_compatible(decision) or accepted decision set membership.",
    ),
    (
        "STRICT_SINGLE_STEP_ID_ASSERTION",
        re.compile(r"assertEqual\s*\([^\n]{0,180}(?:step_id|step)[^\n]{0,180}\)", re.IGNORECASE),
        "Legacy tests can lock exactly to r43.0 or r43.0-r1 and reject r43.0-r1-r1.",
        "Use assert_r43_step_compatible(step_id).",
    ),
    (
        "PRIVATE_ENDPOINT_ALLOWED_EXPECTATION",
        re.compile(r"(?:private_endpoint_used|signed_request_used|order_endpoint_used|api_key_required)[^\n]{0,80}(?:True|true|1)", re.IGNORECASE),
        "A test or fixture appears to tolerate a private/auth/order surface. This is not allowed.",
        "Keep these fields false; only public data evidence can be true.",
    ),
)

FORBIDDEN_CODE_PATTERNS = (
    "create_order",
    "new_order",
    "/api/v3/order",
    "/sapi/",
    "/fapi/v1/order",
    "SIGNED",
    "X-" + "MBX-" + "APIKEY",
    "api_secret",
    "secret_key",
)


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def project_root_from(start: Optional[Path] = None) -> Path:
    candidate = (start or Path.cwd()).resolve()
    if candidate.is_file():
        candidate = candidate.parent
    markers = ("tests", "research", "memory", "docs")
    for path in (candidate, *candidate.parents):
        if any((path / marker).exists() for marker in markers):
            return path
    return candidate


def normalize_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    if isinstance(value, str):
        return value.strip().lower() in {"true", "1", "yes", "y", "on"}
    return False


def safe_json_load(path: Path) -> Optional[Any]:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def flatten_mapping(data: Mapping[str, Any], prefix: str = "") -> Dict[str, Any]:
    flat: Dict[str, Any] = {}
    for key, value in data.items():
        name = f"{prefix}.{key}" if prefix else str(key)
        if isinstance(value, Mapping):
            flat.update(flatten_mapping(value, name))
        else:
            flat[name] = value
            flat[str(key)] = value
    return flat


def _get_any(report: Mapping[str, Any], keys: Sequence[str], default: Any = None) -> Any:
    flat = flatten_mapping(report)
    for key in keys:
        if key in report:
            return report[key]
        if key in flat:
            return flat[key]
    return default


@dataclass(frozen=True)
class ContractFinding:
    finding_id: str
    severity: str
    file_path: str
    line_number: int
    finding_type: str
    evidence: str
    rationale: str
    recommended_repair: str


@dataclass(frozen=True)
class SafetyEvaluation:
    passed: bool
    blocking_fields: Tuple[str, ...]
    public_network_policy_passed: bool
    public_network_policy_note: str


@dataclass(frozen=True)
class StabilizationManifest:
    step_id: str
    version: str
    step_name: str
    generated_at_utc: str
    project_root: str
    output_dir: str
    report_file: str
    findings_file: str
    compatibility_helper_installed: bool
    test_file_count: int
    source_report_count: int
    legacy_contract_finding_count: int
    blocking_contract_finding_count: int
    safety_contract_passed: bool
    full_suite_run_required: bool
    activation_allowed: bool


def evaluate_safety_contract(report: Optional[Mapping[str, Any]]) -> SafetyEvaluation:
    if report is None:
        return SafetyEvaluation(
            passed=True,
            blocking_fields=(),
            public_network_policy_passed=True,
            public_network_policy_note="No source report was available; safety check limited to generated contract metadata.",
        )

    flat = flatten_mapping(report)
    blocking: List[str] = []
    for field in HARD_FALSE_SAFETY_FIELDS:
        if normalize_bool(flat.get(field, False)):
            blocking.append(field)

    public_network_true = any(normalize_bool(flat.get(field, False)) for field in PUBLIC_NETWORK_FIELDS)
    private_or_order_true = any(normalize_bool(flat.get(field, False)) for field in HARD_FALSE_SAFETY_FIELDS)
    public_network_policy_passed = not (public_network_true and private_or_order_true)
    if public_network_true and public_network_policy_passed:
        note = "Public network evidence detected and accepted because private/auth/order/live surfaces are false."
    elif public_network_true:
        note = "Public network evidence detected but blocked by private/auth/order/live surface flags."
    else:
        note = "No public network evidence detected in source report; offline full-suite mode is acceptable."

    return SafetyEvaluation(
        passed=(not blocking and public_network_policy_passed),
        blocking_fields=tuple(sorted(set(blocking))),
        public_network_policy_passed=public_network_policy_passed,
        public_network_policy_note=note,
    )


def assert_r43_step_compatible(step_id: Any) -> None:
    value = str(step_id or "").strip()
    if value not in ACCEPTED_R43_STEP_IDS:
        raise AssertionError(f"Unexpected r43 step id: {value!r}; accepted={ACCEPTED_R43_STEP_IDS!r}")


def assert_r43_decision_compatible(decision: Any) -> None:
    value = str(decision or "").strip()
    if value not in ACCEPTED_R43_DECISIONS:
        raise AssertionError(f"Unexpected r43 decision: {value!r}; accepted={ACCEPTED_R43_DECISIONS!r}")


def assert_r43_public_network_policy(report: Mapping[str, Any]) -> None:
    evaluation = evaluate_safety_contract(report)
    if not evaluation.passed:
        raise AssertionError(
            "r43 safety/public-network policy failed: "
            f"blocking_fields={evaluation.blocking_fields!r}; "
            f"note={evaluation.public_network_policy_note}"
        )


def assert_r43_no_activation_policy(report: Mapping[str, Any]) -> None:
    flat = flatten_mapping(report)
    activation_fields = (
        "candidate_activated",
        "controlled_micro_sizing_activated",
        "paper_runtime_candidate_activated",
        "live_trading_enabled",
        "real_order_request_created",
        "real_order_submitted",
        "runtime_publish_allowed",
        "config_write_allowed",
    )
    active = [field for field in activation_fields if normalize_bool(flat.get(field, False))]
    if active:
        raise AssertionError(f"r43 no-activation policy failed: active_fields={active!r}")


def discover_source_reports(project_root: Path, max_reports: int = 25) -> List[Path]:
    memory_dir = project_root / "memory"
    if not memory_dir.exists():
        return []
    candidates: List[Path] = []
    name_pattern = re.compile(r"(?:r43|43_0|shadow|micro|sizing|kill|network|paper_runtime)", re.IGNORECASE)
    for path in memory_dir.rglob("*.json"):
        if name_pattern.search(str(path)):
            candidates.append(path)
    candidates.sort(key=lambda item: item.stat().st_mtime if item.exists() else 0, reverse=True)
    return candidates[:max_reports]


def load_latest_source_report(project_root: Path) -> Tuple[Optional[Path], Optional[Mapping[str, Any]]]:
    for path in discover_source_reports(project_root, max_reports=50):
        data = safe_json_load(path)
        if isinstance(data, Mapping):
            return path, data
        if isinstance(data, list):
            for row in reversed(data):
                if isinstance(row, Mapping):
                    return path, row
    return None, None


def scan_legacy_contracts(project_root: Path, include_dirs: Sequence[str] = ("tests",)) -> List[ContractFinding]:
    findings: List[ContractFinding] = []
    finding_index = 0
    for dirname in include_dirs:
        base = project_root / dirname
        if not base.exists():
            continue
        for path in sorted(base.rglob("*.py")):
            if "__pycache__" in path.parts:
                continue
            try:
                text = path.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                text = path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue

            if "r43" not in text.lower() and "shadow" not in text.lower() and "micro" not in text.lower():
                continue

            lines = text.splitlines()
            for pattern_name, pattern, rationale, repair in LEGACY_TEST_PATTERNS:
                for match in pattern.finditer(text):
                    line_number = text.count("\n", 0, match.start()) + 1
                    snippet = lines[line_number - 1].strip() if 0 <= line_number - 1 < len(lines) else match.group(0).strip()
                    severity = "BLOCKING" if pattern_name == "PRIVATE_ENDPOINT_ALLOWED_EXPECTATION" else "REPAIR_RECOMMENDED"
                    finding_index += 1
                    findings.append(
                        ContractFinding(
                            finding_id=f"R43-CONTRACT-{finding_index:04d}",
                            severity=severity,
                            file_path=str(path.relative_to(project_root)),
                            line_number=line_number,
                            finding_type=pattern_name,
                            evidence=snippet[:500],
                            rationale=rationale,
                            recommended_repair=repair,
                        )
                    )
    return findings


def write_findings_csv(path: Path, findings: Sequence[ContractFinding]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=(
                "finding_id",
                "severity",
                "file_path",
                "line_number",
                "finding_type",
                "evidence",
                "rationale",
                "recommended_repair",
            ),
        )
        writer.writeheader()
        for finding in findings:
            writer.writerow(asdict(finding))


def count_test_files(project_root: Path) -> int:
    tests_dir = project_root / "tests"
    if not tests_dir.exists():
        return 0
    return sum(1 for path in tests_dir.rglob("test*.py") if "__pycache__" not in path.parts)


def compatibility_helper_text() -> str:
    return '''"""Compatibility assertions for r43/r43-r1/r43-r1-r1 tests.

This helper prevents stale legacy tests from confusing public live-data evidence
with private/authenticated execution. It does not loosen the safety contract.
"""

from __future__ import annotations

HARD_FALSE_SAFETY_FIELDS = (
    "real_credentials_used",
    "api_key_required",
    "api_key_input_allowed",
    "api_key_used",
    "private_endpoint_used",
    "private_endpoint_execution_enabled",
    "signed_request_used",
    "account_endpoint_used",
    "order_endpoint_used",
    "order_request_endpoint_used",
    "real_order_request_created",
    "real_order_submitted",
    "live_order_submitted",
    "real_trade_executed",
    "live_trading_enabled",
    "live_trading_allowed",
    "candidate_activated",
    "controlled_micro_sizing_activated",
    "paper_runtime_candidate_activated",
    "runtime_publish_allowed",
    "config_write_allowed",
)

ACCEPTED_R43_STEP_IDS = {
    "r43.0",
    "r43.0-r1",
    "r43.0-r1-r1",
    "43.0",
    "43.0-r1",
    "43.0-r1-r1",
}

ACCEPTED_R43_DECISIONS = {
    "CONTROLLED_MICRO_SIZING_POLICY_READY_FOR_SHADOW_VALIDATION_NO_ACTIVATION",
    "PAPER_RUNTIME_SHADOW_VALIDATION_READY_FOR_REVIEW_NO_ACTIVATION",
    "PAPER_RUNTIME_SHADOW_VALIDATION_REPAIR_READY_FOR_REVIEW_NO_ACTIVATION",
    "SHADOW_VALIDATION_REPAIR_READY_FOR_REVIEW_NO_ACTIVATION",
    "LEGACY_R43_TEST_CONTRACT_REPAIR_READY_FOR_LOCAL_FULL_SUITE_STABILIZATION_NO_ACTIVATION",
    "LEGACY_R43_TEST_CONTRACT_REPAIR_FULL_SUITE_STABILIZED_READY_FOR_REVIEW_NO_ACTIVATION",
}


def _truthy(value):
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    if isinstance(value, str):
        return value.strip().lower() in {"true", "1", "yes", "y", "on"}
    return False


def assert_r43_step_compatible(step_id):
    value = str(step_id or "").strip()
    assert value in ACCEPTED_R43_STEP_IDS, (value, sorted(ACCEPTED_R43_STEP_IDS))


def assert_r43_decision_compatible(decision):
    value = str(decision or "").strip()
    assert value in ACCEPTED_R43_DECISIONS, (value, sorted(ACCEPTED_R43_DECISIONS))


def assert_r43_public_network_policy(report):
    blocking = [field for field in HARD_FALSE_SAFETY_FIELDS if _truthy(report.get(field, False))]
    assert not blocking, f"Private/auth/order/live flags must stay false: {blocking}"


def assert_r43_no_activation_policy(report):
    activation_fields = (
        "candidate_activated",
        "controlled_micro_sizing_activated",
        "paper_runtime_candidate_activated",
        "live_trading_enabled",
        "real_order_request_created",
        "real_order_submitted",
        "runtime_publish_allowed",
        "config_write_allowed",
    )
    active = [field for field in activation_fields if _truthy(report.get(field, False))]
    assert not active, f"No activation is allowed in r43 compatibility repair: {active}"
'''


def install_compatibility_helper(project_root: Path, overwrite: bool = False) -> Path:
    helper_path = project_root / "tests" / "r43_contract_compat.py"
    helper_path.parent.mkdir(parents=True, exist_ok=True)
    if helper_path.exists() and not overwrite:
        return helper_path
    helper_path.write_text(compatibility_helper_text(), encoding="utf-8")
    return helper_path


def scan_generated_files_for_forbidden_patterns(project_root: Path, files: Iterable[Path]) -> List[str]:
    violations: List[str] = []
    for path in files:
        if not path.exists() or path.suffix not in {".py", ".md", ".json", ".csv"}:
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        for pattern in FORBIDDEN_CODE_PATTERNS:
            if pattern in text:
                # Documentation can mention blocked endpoint names as explicit forbidden examples.
                if path.suffix == ".md" and pattern in {"/api/v3/order", "/sapi/", "/fapi/v1/order", "X-" + "MBX-" + "APIKEY"}:
                    continue
                violations.append(f"{path.relative_to(project_root)}::{pattern}")
    return violations


def run_default_legacy_r43_test_contract_repair_full_suite_stabilization(
    project_root: Optional[str] = None,
    output_dir: Optional[str] = None,
    overwrite: bool = False,
    install_helper: bool = True,
    progress: bool = False,
) -> Dict[str, Any]:
    root = project_root_from(Path(project_root).resolve() if project_root else None)
    out_dir = Path(output_dir).resolve() if output_dir else root / "memory" / OUTPUT_DIRNAME
    out_dir.mkdir(parents=True, exist_ok=True)

    findings = scan_legacy_contracts(root, include_dirs=("tests",))
    source_report_path, source_report = load_latest_source_report(root)
    source_report_count = len(discover_source_reports(root, max_reports=50))
    safety_evaluation = evaluate_safety_contract(source_report)

    helper_path: Optional[Path] = None
    if install_helper:
        helper_path = install_compatibility_helper(root, overwrite=overwrite)

    blocking_finding_count = sum(1 for item in findings if item.severity == "BLOCKING")
    safety_passed = safety_evaluation.passed and blocking_finding_count == 0
    decision = DECISION_READY_FOR_LOCAL_FULL_SUITE
    if not safety_passed:
        decision = DECISION_BLOCKED
    elif not findings:
        decision = DECISION_STABILIZED_READY_FOR_REVIEW

    findings_file = out_dir / "legacy_r43_contract_findings.csv"
    report_file = out_dir / "legacy_r43_contract_repair_report.json"
    manifest_file = out_dir / "legacy_r43_full_suite_stabilization_manifest.json"

    write_findings_csv(findings_file, findings)

    generated_paths = [report_file, findings_file, manifest_file]
    if helper_path is not None:
        generated_paths.append(helper_path)
    forbidden_pattern_violations = scan_generated_files_for_forbidden_patterns(root, generated_paths)
    if forbidden_pattern_violations:
        safety_passed = False
        decision = DECISION_BLOCKED

    manifest = StabilizationManifest(
        step_id=STEP_ID,
        version=VERSION,
        step_name=STEP_NAME,
        generated_at_utc=utc_now_iso(),
        project_root=str(root),
        output_dir=str(out_dir),
        report_file=str(report_file),
        findings_file=str(findings_file),
        compatibility_helper_installed=helper_path is not None and helper_path.exists(),
        test_file_count=count_test_files(root),
        source_report_count=source_report_count,
        legacy_contract_finding_count=len(findings),
        blocking_contract_finding_count=blocking_finding_count,
        safety_contract_passed=safety_passed,
        full_suite_run_required=True,
        activation_allowed=False,
    )

    report: Dict[str, Any] = {
        "step_id": STEP_ID,
        "version": VERSION,
        "step_name": STEP_NAME,
        "legacy_r43_contract_repair_status": STATUS_COMPLETED,
        "legacy_r43_contract_repair_decision": decision,
        "mega_step_status": STATUS_COMPLETED,
        "mega_step_decision": decision,
        "execution_mode": "PROJECT_LOCAL_TEST_CONTRACT_REPAIR_NO_ORDERS_NO_LIVE_TRADING",
        "paper_runtime_only": True,
        "public_live_data_evidence_allowed": True,
        "source_report_path": str(source_report_path) if source_report_path else None,
        "source_report_loaded": source_report is not None,
        "source_report_count": source_report_count,
        "test_file_count": manifest.test_file_count,
        "legacy_contract_finding_count": len(findings),
        "blocking_contract_finding_count": blocking_finding_count,
        "compatibility_helper_installed": manifest.compatibility_helper_installed,
        "compatibility_helper_path": str(helper_path) if helper_path else None,
        "safety_contract_passed": safety_passed,
        "safety_blocking_fields": list(safety_evaluation.blocking_fields),
        "public_network_policy_passed": safety_evaluation.public_network_policy_passed,
        "public_network_policy_note": safety_evaluation.public_network_policy_note,
        "forbidden_pattern_violations": forbidden_pattern_violations,
        "full_suite_run_required": True,
        "next_required_command": "python -m unittest discover -s tests",
        "candidate_activation_allowed": False,
        "controlled_micro_sizing_activation_allowed": False,
        "paper_runtime_candidate_activated": False,
        "real_credentials_used": False,
        "api_key_required": False,
        "api_key_input_allowed": False,
        "private_endpoint_used": False,
        "private_endpoint_execution_enabled": False,
        "signed_request_used": False,
        "account_endpoint_used": False,
        "order_endpoint_used": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading_enabled": False,
        "runtime_publish_allowed": False,
        "config_write_allowed": False,
        "risk_engine_final_authority": True,
        "activation_allowed": False,
        "blocker_summary": (
            list(safety_evaluation.blocking_fields)
            + (["BLOCKING_LEGACY_CONTRACT_FINDINGS"] if blocking_finding_count else [])
            + (["FORBIDDEN_PATTERN_VIOLATIONS"] if forbidden_pattern_violations else [])
        ),
        "artifacts": {
            "report_file": str(report_file),
            "findings_file": str(findings_file),
            "manifest_file": str(manifest_file),
        },
    }

    report_file.write_text(json.dumps(report, indent=2, sort_keys=True), encoding="utf-8")
    manifest_file.write_text(json.dumps(asdict(manifest), indent=2, sort_keys=True), encoding="utf-8")

    if progress:
        for key in (
            "legacy_r43_contract_repair_status",
            "legacy_r43_contract_repair_decision",
            "version",
            "source_report_loaded",
            "test_file_count",
            "legacy_contract_finding_count",
            "blocking_contract_finding_count",
            "compatibility_helper_installed",
            "safety_contract_passed",
            "public_network_policy_passed",
            "full_suite_run_required",
            "activation_allowed",
        ):
            print(f"{key}={report[key]}")
        print(f"report_file={report_file}")
        print(f"findings_file={findings_file}")
        print(f"manifest_file={manifest_file}")

    return report


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=f"{STEP_ID} — {STEP_NAME}")
    parser.add_argument("--project-root", default=None, help="Project root. Defaults to auto-detected current project.")
    parser.add_argument("--output-dir", default=None, help="Optional output directory. Defaults to memory/<step_dir>.")
    parser.add_argument("--overwrite", action="store_true", help="Overwrite generated helper/report files where applicable.")
    parser.add_argument("--no-helper", action="store_true", help="Do not install tests/r43_contract_compat.py.")
    parser.add_argument("--progress", action="store_true", help="Print key report fields.")
    args = parser.parse_args(argv)

    report = run_default_legacy_r43_test_contract_repair_full_suite_stabilization(
        project_root=args.project_root,
        output_dir=args.output_dir,
        overwrite=args.overwrite,
        install_helper=not args.no_helper,
        progress=args.progress,
    )
    return 0 if report.get("safety_contract_passed") else 2


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
