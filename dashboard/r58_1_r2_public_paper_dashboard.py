"""
AlSultanBot r58.1-r2 Public-Paper Dashboard
Reads the compatibility latest directory created by r58.1-r2b.
Optional Streamlit app; does not perform network calls and does not change runtime/trading logic.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Dict, List

LATEST_DIR = Path("memory/auto_edge_discovery_engine_r56/r58_1_dashboard_latest")
STATUS_PATH = LATEST_DIR / "dashboard_compatibility_status.json"
PNL_PATH = LATEST_DIR / "latest_portfolio_pnl_timeseries.csv"
OPEN_PATH = LATEST_DIR / "latest_open_paper_positions.csv"
CLOSED_PATH = LATEST_DIR / "latest_closed_paper_positions.csv"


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
        import streamlit as st  # type: ignore
        import pandas as pd  # type: ignore
    except Exception as exc:
        print("Streamlit dashboard requires streamlit and pandas in the project environment.")
        print("Fallback: open memory/auto_edge_discovery_engine_r56/r58_1_dashboard_latest/dashboard_snapshot.html")
        print(f"Import error: {exc}")
        return

    st.set_page_config(page_title="AlSultanBot r58.1 Public-Paper", layout="wide")
    st.title("AlSultanBot r58.1-r2 Public-Paper Dashboard")

    status = read_json(STATUS_PATH)
    pnl_rows = read_csv(PNL_PATH)
    open_rows = read_csv(OPEN_PATH)
    closed_rows = read_csv(CLOSED_PATH)
    final = pnl_rows[-1] if pnl_rows else {}

    col1, col2, col3, col4, col5 = st.columns(5)
    col1.metric("Total PnL USD", final.get("total_public_price_pnl_usd", status.get("dashboard_total_public_price_pnl_usd", 0)))
    col2.metric("Return %", final.get("return_on_allocated_percent", status.get("dashboard_return_on_allocated_percent", 0)))
    col3.metric("Open", len(open_rows))
    col4.metric("Closed", len(closed_rows))
    col5.metric("Accounting", str(status.get("dashboard_accounting_invariant_passed", False)))

    st.subheader("Safety / Runtime Flags")
    safety_keys = [
        "paper_only", "public_data_only", "no_runner_logic_change", "network_used_by_hotfix",
        "private_endpoint_used", "signed_request_used", "order_endpoint_used", "real_order_submitted", "live_trading",
        "source_r58_1_r2_passed", "source_approval_ready", "blocker_summary",
    ]
    st.json({key: status.get(key) for key in safety_keys})

    st.subheader("PnL Timeseries")
    if pnl_rows:
        pnl_df = pd.DataFrame(pnl_rows)
        st.dataframe(pnl_df, use_container_width=True)
        chart_col = "total_public_price_pnl_usd"
        if chart_col in pnl_df.columns:
            numeric = pd.to_numeric(pnl_df[chart_col], errors="coerce")
            st.line_chart(numeric)
    else:
        st.warning("No PnL rows found. Run r58.1-r2 first, then run the dashboard hotfix.")

    st.subheader("Open Positions")
    st.dataframe(pd.DataFrame(open_rows), use_container_width=True)

    st.subheader("Closed Positions")
    st.dataframe(pd.DataFrame(closed_rows), use_container_width=True)


if __name__ == "__main__":
    main()
