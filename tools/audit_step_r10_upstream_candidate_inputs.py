from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Dict

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from research.smart_growth_orchestrator_virtual_trader_review import DEFAULT_INPUT_DIRS, load_candidate_records


def run_audit() -> Dict[str, object]:
    existing_dirs = [p for p in DEFAULT_INPUT_DIRS if p.exists() and p.is_dir()]
    candidates = load_candidate_records(DEFAULT_INPUT_DIRS, max_records=5000)
    failures = []
    if not existing_dirs:
        failures.append("NO_DEFAULT_INPUT_DIRS_EXIST")
    if not candidates:
        failures.append("NO_UPSTREAM_CANDIDATE_RECORDS_FOUND")
    return {
        "audit_name": "audit_step_r10_upstream_candidate_inputs",
        "overall_status": "PASS" if not failures else "FAIL",
        "input_dirs_checked": [str(p) for p in DEFAULT_INPUT_DIRS],
        "existing_input_dirs": [str(p) for p in existing_dirs],
        "input_candidate_count": len(candidates),
        "upstream_candidates_found": bool(candidates),
        "failures": failures,
    }


if __name__ == "__main__":
    print(json.dumps(run_audit(), indent=2, ensure_ascii=False))
