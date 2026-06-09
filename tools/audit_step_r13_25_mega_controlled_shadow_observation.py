from __future__ import annotations
import ast
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Dict, List

@dataclass(frozen=True)
class AuditFinding:
    status: str
    code: str
    detail: str

REQUIRED_FILES = [
    Path("research/controlled_paperbroker_shadow_observation_mega.py"),
    Path("tools/audit_step_r13_25_mega_controlled_shadow_observation.py"),
    Path("tests/test_controlled_paperbroker_shadow_observation_mega.py"),
    Path("docs/CONTROLLED_PAPERBROKER_SHADOW_OBSERVATION_MEGA.md"),
    Path("STEP_R13_25_MEGA_INSTALL_AND_RUN.md"),
]
RESEARCH_FILE = Path("research/controlled_paperbroker_shadow_observation_mega.py")
TEST_FILE = Path("tests/test_controlled_paperbroker_shadow_observation_mega.py")
REQUIRED_TOKENS = [
    "CONTROLLED_PAPERBROKER_SHADOW_OBSERVATION_MEGA_COMPLETED",
    "CONTROLLED_PAPERBROKER_SHADOW_OBSERVATION_MEGA_READY_FOR_PAPERBROKER_CONTROLLED_PAPER_ORDER_CONTRACT_REVIEW",
    "controlled_shadow_observation_records.csv",
    "controlled_shadow_observation_readback.csv",
    "controlled_shadow_observation_distribution.csv",
    "controlled_shadow_observation_safety_reconciliation.csv",
    "controlled_paperbroker_shadow_observation_mega_report.json",
    "shadow_observation_only",
    "shadow_records_only",
    "paperbroker_controlled_paper_order_enabled",
    "paper_order_request_created",
    "paper_order_fill_created",
    "real_order_request_created",
    "next_paperbroker_controlled_paper_order_contract_review_allowed",
    "next_paperbroker_controlled_paper_order_execution_allowed",
    "next_paper_order_allowed",
    "next_real_order_allowed",
    "runtime_publish_allowed",
    "config_write_allowed",
    "risk_final_authority",
]
FORBIDDEN_TOKENS = [
    "requests" + ".", "httpx" + ".", "Client" + "(", "AsyncClient" + "(",
    "futures" + "_create", "margin" + "_create", "new" + "_order", "submit" + "_order",
    "send" + "_order", "place" + "_order", "paper_order_request_created=True",
    "paper_order_fill_created=True", "market_close_order_created=True",
    "real_order_request_created=True", "real_order_submitted=True", "live_trading_enabled=True",
    "runtime_publish_allowed=True", "config_write_allowed=True",
    "paperbroker_shadow_execution_enabled=True", "paperbroker_controlled_paper_order_enabled=True",
]
TEST_TOKENS = [
    "test_observation_passes_with_shadow_records",
    "test_holds_when_source_missing",
    "test_no_order_flags_preserved",
    "test_audit_passes",
    "run_default_controlled_paperbroker_shadow_observation_mega",
]
def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="ignore")
def _ast_parse(path: Path) -> bool:
    try:
        ast.parse(_read(path)); return True
    except SyntaxError:
        return False
def run_audit() -> Dict[str, object]:
    findings: List[AuditFinding] = []
    for fp in REQUIRED_FILES:
        exists=fp.exists()
        findings.append(AuditFinding("PASS" if exists else "FAIL", "FILE_EXISTS", str(fp)))
        if exists and fp.suffix == ".py":
            findings.append(AuditFinding("PASS" if _ast_parse(fp) else "FAIL", "AST_PARSE", str(fp)))
    rt=_read(RESEARCH_FILE) if RESEARCH_FILE.exists() else ""
    tt=_read(TEST_FILE) if TEST_FILE.exists() else ""
    for tok in REQUIRED_TOKENS:
        findings.append(AuditFinding("PASS" if tok in rt else "FAIL", f"REQUIRED_TOKEN::{tok}", str(RESEARCH_FILE)))
    for tok in FORBIDDEN_TOKENS:
        findings.append(AuditFinding("FAIL" if tok in rt else "PASS", f"FORBIDDEN_TOKEN::{tok}", str(RESEARCH_FILE)))
    for tok in TEST_TOKENS:
        findings.append(AuditFinding("PASS" if tok in tt else "FAIL", f"TEST_TOKEN::{tok}", str(TEST_FILE)))
    fail=sum(1 for x in findings if x.status=="FAIL")
    return {
        "audit_status": "STEP_R13_25_MEGA_CONTROLLED_SHADOW_OBSERVATION_AUDIT_COMPLETED",
        "audit_decision": "STEP_R13_25_MEGA_AUDIT_PASS" if fail == 0 else "STEP_R13_25_MEGA_AUDIT_FAIL",
        "overall_status": "PASS" if fail == 0 else "FAIL",
        "finding_count": len(findings), "pass_count": len(findings)-fail, "fail_count": fail,
        "findings_as_dicts": [asdict(x) for x in findings],
        "real_data_only": True, "virtual_trader_only": True, "shadow_records_only": True,
        "paper_execution_enabled": False, "paperbroker_shadow_execution_enabled": False,
        "paperbroker_controlled_paper_order_enabled": False, "paper_order_request_created": False,
        "paper_order_fill_created": False, "real_order_request_created": False, "real_order_submitted": False,
        "live_trading_enabled": False, "runtime_publish_allowed": False, "config_write_allowed": False,
        "blocker_summary": sorted({x.code for x in findings if x.status=="FAIL"}),
    }
def main():
    r=run_audit()
    for k in ["audit_status","audit_decision","overall_status","finding_count","pass_count","fail_count","real_data_only","virtual_trader_only","shadow_records_only","paper_execution_enabled","paperbroker_shadow_execution_enabled","paperbroker_controlled_paper_order_enabled","paper_order_request_created","paper_order_fill_created","real_order_request_created","real_order_submitted","live_trading_enabled","runtime_publish_allowed","config_write_allowed","blocker_summary"]:
        print(f"{k}={r[k]}")
if __name__ == "__main__":
    main()
