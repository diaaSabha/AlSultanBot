"""
AlSultanBot r58.1-r3 Supervised Public-Paper Dashboard
Reads the live latest directory written directly by r58.1-r3.
No network calls, no runtime/trading changes, no order creation.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Dict, List

LATEST_DIR = Path("memory/auto_edge_discovery_engine_r56/r58_1_dashboard_latest")
STATUS_PATH = LATEST_DIR / "dashboard_compatibility_status.json"
RUNTIME_PATH = LATEST_DIR / "latest_runtime_status.json"
HEARTBEAT_PATH = LATEST_DIR / "latest_supervised_heartbeat.json"
PNL_PATH = LATEST_DIR / "latest_portfolio_pnl_timeseries.csv"
OPEN_PATH = LATEST_DIR / "latest_open_paper_positions.csv"
CLOSED_PATH = LATEST_DIR / "latest_closed_paper_positions.csv"
HEARTBEAT_HISTORY_PATH = LATEST_DIR / "latest_heartbeat_history.csv"


def read_json(path: Path) -> Dict[str, object]:
    if not path.exists():
        return {}
    payload = json.loads(path.read_text(encoding="utf-8"))
    return payload if isinstance(payload, dict) else {}


def read_csv(path: Path) -> List[Dict[str, str]]:
    if not path.exists():
        return []
    with path.open("r", newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def main() -> None:
    try:
        import pandas as pd  # type: ignore
        import streamlit as st  # type: ignore
    except Exception as exc:
        print("Streamlit dashboard requires streamlit and pandas in the project environment.")
        print("Fallback: open memory/auto_edge_discovery_engine_r56/r58_1_dashboard_latest/dashboard_snapshot.html")
        print(f"Import error: {exc}")
        return

    st.set_page_config(page_title="AlSultanBot r58.1-r3 Heartbeat", layout="wide")
    st.title("AlSultanBot r58.1-r3 Supervised Public-Paper Dashboard")

    status = read_json(STATUS_PATH)
    runtime = read_json(RUNTIME_PATH)
    heartbeat = read_json(HEARTBEAT_PATH)
    pnl_rows = read_csv(PNL_PATH)
    open_rows = read_csv(OPEN_PATH)
    closed_rows = read_csv(CLOSED_PATH)
    heartbeat_rows = read_csv(HEARTBEAT_HISTORY_PATH)
    final = pnl_rows[-1] if pnl_rows else {}

    col1, col2, col3, col4, col5, col6 = st.columns(6)
    col1.metric("Runner", status.get("runner_status", runtime.get("r58_1_r3_runtime_status", "UNKNOWN")))
    col2.metric("Heartbeat", heartbeat.get("heartbeat_state", "UNKNOWN"))
    col3.metric("HB Cycle", heartbeat.get("cycle_id", 0))
    col4.metric("Total PnL USD", final.get("total_public_price_pnl_usd", status.get("dashboard_total_public_price_pnl_usd", 0)))
    col5.metric("Return %", final.get("return_on_allocated_percent", status.get("dashboard_return_on_allocated_percent", 0)))
    col6.metric("Open / Closed", f"{len(open_rows)} / {len(closed_rows)}")

    st.subheader("Safety / Runtime Flags")
    safety_keys = [
        "paper_only", "public_data_only", "live_public_market_data_used", "supervised_heartbeat_active",
        "private_endpoint_used", "signed_request_used", "order_endpoint_used", "real_order_submitted", "live_trading",
        "source_r58_1_r3_passed", "source_approval_ready", "blocker_summary",
    ]
    st.json({key: status.get(key, runtime.get(key)) for key in safety_keys})

    st.subheader("Latest Heartbeat")
    st.json(heartbeat)

    st.subheader("PnL Timeseries")
    if pnl_rows:
        pnl_df = pd.DataFrame(pnl_rows)
        st.dataframe(pnl_df, use_container_width=True)
        chart_col = "total_public_price_pnl_usd"
        if chart_col in pnl_df.columns:
            st.line_chart(pd.to_numeric(pnl_df[chart_col], errors="coerce"))
    else:
        st.warning("No PnL rows found. Run r58.1-r3 first.")

    st.subheader("Heartbeat History")
    st.dataframe(pd.DataFrame(heartbeat_rows), use_container_width=True)

    st.subheader("Open Positions")
    st.dataframe(pd.DataFrame(open_rows), use_container_width=True)

    st.subheader("Closed Positions")
    st.dataframe(pd.DataFrame(closed_rows), use_container_width=True)


if __name__ == "__main__":
    main()
