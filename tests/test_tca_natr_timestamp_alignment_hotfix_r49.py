import csv
import tempfile
import unittest
from pathlib import Path

from research.tca_natr_timestamp_alignment_hotfix_r49 import run_alignment_hotfix


def write_csv(path: Path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    fields = []
    seen = set()
    for row in rows:
        for k in row:
            if k not in seen:
                fields.append(k); seen.add(k)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader(); writer.writerows(rows)


def read_rows(path: Path):
    with path.open("r", newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


class TcaNatrTimestampAlignmentTests(unittest.TestCase):
    def make_sources(self, root: Path, *, l2_proxy="False", tca_proxy="False", missing_l2=False, missing_rows=False, no_match=False):
        tca = root / "tca.csv"
        l2 = root / "l2.csv"
        candidate = root / "candidate.csv"
        geometry = root / "geometry_rows.csv"
        write_csv(tca, [
            {"symbol":"ADAUSDT", "bar_type":"dollar_imbalance", "expected_slippage_bps":"2.8", "proxy_used":tca_proxy, "calibration_y":"1.0"},
            {"symbol":"LINKUSDT", "bar_type":"volume_imbalance", "expected_slippage_bps":"3.0", "proxy_used":tca_proxy, "calibration_y":"1.0"},
        ])
        if not missing_l2:
            write_csv(l2, [
                {"symbol":"ADAUSDT", "event_time_ms":"100000", "proxy_used":l2_proxy, "public_data_only":"True", "websocket_delta_used":"True", "rest_snapshot_used_for_initialization":"True"},
                {"symbol":"ADAUSDT", "event_time_ms":"100005", "proxy_used":l2_proxy, "public_data_only":"True", "websocket_delta_used":"True", "rest_snapshot_used_for_initialization":"True"},
                {"symbol":"LINKUSDT", "event_time_ms":"100010", "proxy_used":l2_proxy, "public_data_only":"True", "websocket_delta_used":"True", "rest_snapshot_used_for_initialization":"True"},
            ])
        write_csv(candidate, [
            {"symbol":"ADAUSDT", "bar_type":"dollar_imbalance", "median_natr_adaptive_percent":"0.5", "information_bar_geometry_candidate_passed":"True", "median_cost_r":"0.4"},
            {"symbol":"LINKUSDT", "bar_type":"volume_imbalance", "median_natr_adaptive_percent":"0.4", "information_bar_geometry_candidate_passed":"True", "median_cost_r":"0.48"},
        ])
        if not missing_rows:
            write_csv(geometry, [
                {"symbol":"ADAUSDT", "bar_type":"dollar_imbalance", "end_time_ms":"99990", "warmup_complete":"True", "natr_adaptive_percent":"0.50", "cost_r":"0.4"},
                {"symbol":"ADAUSDT", "bar_type":"dollar_imbalance", "end_time_ms":"99995", "warmup_complete":"True", "natr_adaptive_percent":"0.51", "cost_r":"0.4"},
                {"symbol":"LINKUSDT", "bar_type":"volume_imbalance" if not no_match else "dollar_imbalance", "end_time_ms":"100000", "warmup_complete":"True", "natr_adaptive_percent":"0.40", "cost_r":"0.48"},
            ])
        return tca, l2, candidate, geometry

    def test_aligns_tca_and_natr_timestamps_in_place_without_proxy(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            tca, l2, candidate, geometry = self.make_sources(root)
            rep = run_alignment_hotfix(tca_input=tca, l2_input=l2, candidate_input=candidate, geometry_rows_input=geometry, output_dir=root/"out", overwrite=True)
            self.assertTrue(rep["r49_3_r2_passed"])
            tca_rows = read_rows(tca)
            cand_rows = read_rows(candidate)
            self.assertEqual(tca_rows[0]["tca_event_time_ms"], "100005")
            self.assertEqual(tca_rows[1]["tca_event_time_ms"], "100010")
            self.assertEqual(cand_rows[0]["natr_source_event_time_ms"], "99995")
            self.assertEqual(cand_rows[1]["natr_source_event_time_ms"], "100000")
            self.assertEqual(tca_rows[0]["expected_slippage_bps"], "2.8")
            self.assertEqual(cand_rows[0]["median_cost_r"], "0.4")

    def test_blocks_missing_l2_artifact(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            tca, l2, candidate, geometry = self.make_sources(root, missing_l2=True)
            rep = run_alignment_hotfix(tca_input=tca, l2_input=l2, candidate_input=candidate, geometry_rows_input=geometry, output_dir=root/"out", overwrite=True)
            self.assertFalse(rep["r49_3_r2_passed"])
            self.assertIn("REQUIRED_ARTIFACT_MISSING:l2_ofi_liquidity_snapshot", ";".join(rep["source_blockers"]))

    def test_blocks_missing_geometry_rows_artifact(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            tca, l2, candidate, geometry = self.make_sources(root, missing_rows=True)
            rep = run_alignment_hotfix(tca_input=tca, l2_input=l2, candidate_input=candidate, geometry_rows_input=geometry, output_dir=root/"out", overwrite=True)
            self.assertFalse(rep["r49_3_r2_passed"])
            self.assertIn("REQUIRED_ARTIFACT_MISSING:r9_information_bar_geometry_rows", ";".join(rep["source_blockers"]))

    def test_blocks_proxy_l2_rows(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            tca, l2, candidate, geometry = self.make_sources(root, l2_proxy="True")
            rep = run_alignment_hotfix(tca_input=tca, l2_input=l2, candidate_input=candidate, geometry_rows_input=geometry, output_dir=root/"out", overwrite=True)
            self.assertFalse(rep["r49_3_r2_passed"])
            self.assertIn("PROXY_L2_ROW_USED", ";".join(rep["source_blockers"]))

    def test_blocks_proxy_tca_rows(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            tca, l2, candidate, geometry = self.make_sources(root, tca_proxy="True")
            rep = run_alignment_hotfix(tca_input=tca, l2_input=l2, candidate_input=candidate, geometry_rows_input=geometry, output_dir=root/"out", overwrite=True)
            self.assertFalse(rep["r49_3_r2_passed"])
            self.assertIn("TCA_ROW_PROXY_USED", ";".join(rep["source_blockers"]))

    def test_blocks_missing_symbol_bar_geometry_match(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            tca, l2, candidate, geometry = self.make_sources(root, no_match=True)
            rep = run_alignment_hotfix(tca_input=tca, l2_input=l2, candidate_input=candidate, geometry_rows_input=geometry, output_dir=root/"out", overwrite=True)
            self.assertFalse(rep["r49_3_r2_passed"])
            self.assertIn("NATR_TIMESTAMP_SOURCE_MISSING_GEOMETRY_ROW:LINKUSDT:volume_imbalance", ";".join(rep["source_blockers"]))

    def test_does_not_write_canonical_files_when_not_overwrite(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            tca, l2, candidate, geometry = self.make_sources(root)
            rep = run_alignment_hotfix(tca_input=tca, l2_input=l2, candidate_input=candidate, geometry_rows_input=geometry, output_dir=root/"out", overwrite=False)
            self.assertTrue(rep["r49_3_r2_passed"])
            self.assertNotIn("tca_event_time_ms", read_rows(tca)[0])
            self.assertTrue((root/"out"/"r49_3_r2_aligned_r49_tca_cost_model.csv").exists())

    def test_no_runtime_orders_or_sizing(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            tca, l2, candidate, geometry = self.make_sources(root)
            rep = run_alignment_hotfix(tca_input=tca, l2_input=l2, candidate_input=candidate, geometry_rows_input=geometry, output_dir=root/"out", overwrite=True)
            self.assertFalse(rep["runtime_parameters_published"])
            self.assertFalse(rep["paper_order_created"])
            self.assertFalse(rep["real_order_created"])
            self.assertFalse(rep["dynamic_sizing_calculated"])
            self.assertFalse(rep["private_endpoint_used"])

if __name__ == "__main__":
    unittest.main()
