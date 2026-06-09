r57.2 — LONG Counter-Edge Data Enrichment Research

Purpose:
- Consume r57.1-r1 result.
- Enrich local derivatives dataset with current/prior-only LONG shock features.
- Repeat train-only selection and holdout validation.
- No orders, no live trading, no runtime activation.

Run from project root:
python tools/audit_r57_2_long_counter_edge_data_enrichment.py
python -m unittest tests.test_autoedge_long_counter_edge_data_enrichment_r57_2
python -u -m data.autoedge_long_counter_edge_data_enrichment_r57_2 --overwrite --progress
python -m unittest discover -s tests

Key output:
memory\auto_edge_discovery_engine_r56\r57_2_long_counter_edge_data_enrichment_report.json
