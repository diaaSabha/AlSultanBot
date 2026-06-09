"""Local audit for Mega Step r43.0-r1-r1 patch1.

This audit is intentionally local-only. It checks that the compatibility repair
module exists, imports, preserves the legacy ready/offline contract, and keeps
private/auth/signed/order/live surfaces locked.
"""

from __future__ import annotations

import importlib
import json
import tempfile
from pathlib import Path

REQUIRED_FILES = (
    "research/paper_runtime_shadow_validation_controlled_micro_sizing_candidate.py",
    "tests/test_paper_runtime_shadow_validation_controlled_micro_sizing_candidate_r1_r1_patch.py",
    "docs/R43_0_R1_R1_PATCH1_LEGACY_TEST_CONTRACT_REPAIR.md",
    "tools/audit_r43_0_r1_r1_patch1.py",
)


def _write_source(root: Path, **overrides):
    out = root / "memory" / "r42_controlled_micro_sizing_policy_review"
    out.mkdir(parents=True, exist_ok=True)
    report = {
        "step_id": "r42.0",
        "controlled_micro_sizing_policy_review_passed": True,
        "review_decision": "CONTROLLED_MICRO_SIZING_POLICY_READY_FOR_SHADOW_VALIDATION_NO_ACTIVATION",
        "blocker_summary": [],
        "api_key_required": False,
        "private_endpoint_used": False,
        "signed_request_used": False,
        "order_endpoint_used": False,
        "real_order_request_created": False,
        "real_order_submitted": False,
        "live_trading_enabled": False,
    }
    report.update(overrides)
    path = out / "controlled_micro_sizing_policy_review_report.json"
    path.write_text(json.dumps(report), encoding="utf-8")
    return path


def main() -> int:
    project_root = Path.cwd()
    failures = []
    passes = []

    for rel in REQUIRED_FILES:
        if (project_root / rel).exists():
            passes.append(f"FILE_PRESENT:{rel}")
        else:
            failures.append(f"FILE_MISSING:{rel}")

    try:
        mod = importlib.import_module("research.paper_runtime_shadow_validation_controlled_micro_sizing_candidate")
        passes.append("IMPORT_OK:paper_runtime_shadow_validation_controlled_micro_sizing_candidate")
    except Exception as exc:
        failures.append(f"IMPORT_FAILED:{exc}")
        mod = None

    if mod is not None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_source(root)
            ready = mod.run_default_paper_runtime_shadow_validation_controlled_micro_sizing_candidate(
                project_root=root,
                output_dir=root / "out_ready",
                overwrite=True,
            )
            if ready.get("network_used") is True and ready.get("r43_passed") is True:
                passes.append("LEGACY_READY_CONTRACT_OK")
            else:
                failures.append("LEGACY_READY_CONTRACT_FAILED")

            offline = mod.run_default_paper_runtime_shadow_validation_controlled_micro_sizing_candidate(
                project_root=root,
                output_dir=root / "out_offline",
                overwrite=True,
                offline=True,
            )
            if offline.get("network_used") is False and offline.get("r43_passed") is False:
                passes.append("LEGACY_OFFLINE_CONTRACT_OK")
            else:
                failures.append("LEGACY_OFFLINE_CONTRACT_FAILED")

            blocked_root = root / "blocked"
            _write_source(blocked_root, signed_request_used=True)
            blocked = mod.run_default_paper_runtime_shadow_validation_controlled_micro_sizing_candidate(
                project_root=blocked_root,
                output_dir=root / "out_blocked",
                overwrite=True,
            )
            if blocked.get("r43_passed") is False and blocked.get("signed_request_used") is False:
                passes.append("SAFETY_LOCK_BLOCKS_SIGNED_REQUEST_SOURCE")
            else:
                failures.append("SAFETY_LOCK_SIGNED_REQUEST_FAILED")

    print(f"audit_status={'PASS' if not failures else 'FAIL'}")
    print(f"pass_count={len(passes)}")
    print(f"fail_count={len(failures)}")
    for item in failures:
        print(f"FAIL:{item}")
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
