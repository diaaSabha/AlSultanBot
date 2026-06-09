from __future__ import annotations

import ast
from pathlib import Path

VERSION = "0.45.7.57-r57.23-audit"
MODULE = Path("data/controlled_live_public_price_refreshed_paper_observation_replay_r57_23.py")
TEST = Path("tests/test_controlled_live_public_price_refreshed_paper_observation_replay_r57_23.py")

REQUIRED_TOKENS = [
    "SOURCE_R57_22_REPORT",
    "SOURCE_R57_22_POSITION_ATTRIBUTION",
    "REFRESHED_PRICE_SNAPSHOT_CSV",
    "REFRESHED_POSITION_PNL_CSV",
    "FLAT_VS_REFRESHED_ATTRIBUTION_CSV",
    "HWM_REVIEW_CSV",
    "CIRCUIT_BREAKER_REVIEW_CSV",
    "SAFETY_BOUNDARY_REVIEW_CSV",
    "allow_public_network",
    "public_network_permission_recorded",
    "BINANCE_PUBLIC_PRICE_URL",
    "/api/v3/ticker/price",
    "budget_expansion_allowed_now",
    "paper_order_request_created",
    "real_order_request_created",
    "private_endpoint_used",
    "signed_request_used",
    "order_endpoint_used",
    "live_trading",
    "r57_23_passed",
]

BANNED_TOKENS = [
    "api_key",
    "api_secret",
    "SIGNED_ENDPOINT",
    "PRIVATE_ENDPOINT",
    "requests.post",
    "requests.delete",
    "create_order",
    "submit_order",
    "order_endpoint_used = True",
    "real_order_submitted = True",
]


def _syntax_ok(path: Path) -> tuple[bool, str]:
    try:
        ast.parse(path.read_text(encoding="utf-8"))
        return True, "syntax ok"
    except SyntaxError as exc:
        return False, f"syntax error: {exc}"


def run_audit() -> dict:
    findings = []
    for path in (MODULE, TEST):
        findings.append({"check": f"{path}_exists", "passed": path.exists(), "detail": str(path)})
        if path.exists():
            ok, detail = _syntax_ok(path)
            findings.append({"check": f"{path}_syntax", "passed": ok, "detail": detail})

    text = MODULE.read_text(encoding="utf-8") if MODULE.exists() else ""
    for token in REQUIRED_TOKENS:
        findings.append({"check": f"required_token_{token}", "passed": token in text, "detail": token})
    for token in BANNED_TOKENS:
        findings.append({"check": f"banned_token_absent_{token}", "passed": token not in text, "detail": token})

    findings.append({"check": "public_network_requires_explicit_flag", "passed": "--allow-public-network" in text and "allow_public_network" in text, "detail": "public network is explicit opt-in"})
    findings.append({"check": "public_market_data_only", "passed": "ticker/price" in text and "urlopen" in text, "detail": "public price route only"})
    findings.append({"check": "budget_expansion_blocked", "passed": "budget_expansion_allowed_now" in text and "False" in text, "detail": "no budget expansion in r57.23"})
    findings.append({"check": "no_production_asserts", "passed": "assert " not in text, "detail": "production module must not use assert"})

    failures = [item for item in findings if not item["passed"]]
    return {
        "r57_23_controlled_live_public_price_refreshed_paper_observation_replay_audit_status": "PASS" if not failures else "FAIL",
        "overall_status": "PASS" if not failures else "FAIL",
        "version": VERSION,
        "finding_count": len(findings),
        "pass_count": len(findings) - len(failures),
        "fail_count": len(failures),
        "failures": failures,
    }


def main() -> None:
    report = run_audit()
    print(f"r57_23_controlled_live_public_price_refreshed_paper_observation_replay_audit_status={report['r57_23_controlled_live_public_price_refreshed_paper_observation_replay_audit_status']}")
    print(f"overall_status={report['overall_status']}")
    print(f"version={report['version']}")
    print(f"finding_count={report['finding_count']}")
    print(f"pass_count={report['pass_count']}")
    print(f"fail_count={report['fail_count']}")
    print(f"failures={report['failures']}")


if __name__ == "__main__":
    main()
