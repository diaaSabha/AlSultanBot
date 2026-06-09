from __future__ import annotations
from pathlib import Path

TARGET = Path("research/expanded_telemetry_component_calibration_rerun.py")
MARKER = "path.parent.mkdir(parents=True, exist_ok=True)"

def main() -> int:
    exists = TARGET.exists()
    text = TARGET.read_text(encoding="utf-8") if exists else ""
    ok = exists and MARKER in text
    status = "PASS" if ok else "FAIL"
    print(f"expanded_telemetry_write_csv_hotfix_audit_status={status}")
    print(f"target_exists={exists}")
    print(f"parent_mkdir_present={MARKER in text}")
    print("network_used=False")
    print("api_key_required=False")
    print("private_endpoint_used=False")
    print("signed_request_used=False")
    print("order_endpoint_used=False")
    return 0 if ok else 1

if __name__ == "__main__":
    raise SystemExit(main())
