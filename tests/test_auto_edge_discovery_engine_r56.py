import json
import tempfile
import unittest
from pathlib import Path

from data.auto_edge_discovery_engine_r56 import build_arg_parser
from research.auto_edge_discovery_engine_r56 import (
    VERSION,
    _combination_slot_count,
    allowed_feature_names,
    anti_overfit_controls,
    design_contract,
    economic_mechanisms,
    edge_ttl_requirement_contract,
    feature_buckets,
    gate_definitions,
    pipeline_stages,
    run_auto_edge_design_contract,
    search_space_freeze,
    source_dependency_contract,
    tca_model_dependency_contract,
    validate_design_contract_payload,
)


class AutoEdgeDiscoveryR56DesignContractTests(unittest.TestCase):
    def test_version_is_r56_0(self):
        self.assertEqual(VERSION, "0.45.7.56-r56.0")

    def test_run_creates_design_contract_artifacts(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = run_auto_edge_design_contract(Path(tmp), overwrite=True)
            self.assertTrue(report["r56_0_passed"])
            self.assertTrue((Path(tmp) / "r56_0_design_contract.json").exists())
            self.assertTrue((Path(tmp) / "r56_0_search_space_freeze.json").exists())
            self.assertTrue((Path(tmp) / "r56_0_anti_overfit_controls.json").exists())
            self.assertTrue((Path(tmp) / "r56_0_report.json").exists())
            self.assertFalse(report["network_used"])
            self.assertFalse(report["paper_start_allowed"])
            self.assertFalse(report["real_order_created"])
            self.assertFalse(report["live_trading"])
            self.assertTrue(report["source_r55_1_dependency_check_created"])
            self.assertTrue(report["tca_model_dependency_created"])
            self.assertTrue(report["edge_ttl_requirement_created"])

    def test_existing_outputs_hold_without_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            first = run_auto_edge_design_contract(Path(tmp), overwrite=True)
            self.assertTrue(first["r56_0_passed"])
            second = run_auto_edge_design_contract(Path(tmp), overwrite=False)
            self.assertFalse(second["r56_0_passed"])
            self.assertIn("EXISTING_OUTPUTS_PRESENT", second["blocker_summary"])

    def test_search_space_max_complexity_is_frozen_to_three(self):
        freeze = search_space_freeze()
        self.assertEqual(freeze["generation_policy"]["max_condition_feature_count"], 3)
        self.assertFalse(freeze["generation_policy"]["or_conditions_allowed"])
        self.assertFalse(freeze["generation_policy"]["not_conditions_allowed"])
        self.assertFalse(freeze["generation_policy"]["post_oos_threshold_edit_allowed"])

    def test_holdout_firewall_is_absolute_until_candidate_lock(self):
        contract = design_contract()
        freeze = search_space_freeze()
        controls = anti_overfit_controls()
        validation = validate_design_contract_payload(contract, freeze, controls)
        self.assertTrue(validation["validation_passed"])
        self.assertFalse(freeze["chronological_split_policy"]["holdout_may_be_read_before_candidate_lock"])
        self.assertFalse(controls["selection_firewalls"]["holdout_used_for_selection"])
        self.assertFalse(controls["selection_firewalls"]["holdout_used_for_threshold_edit"])

    def test_validate_catches_holdout_breach(self):
        freeze = search_space_freeze()
        freeze["chronological_split_policy"]["holdout_may_be_read_before_candidate_lock"] = True
        result = validate_design_contract_payload(design_contract(), freeze, anti_overfit_controls())
        self.assertFalse(result["validation_passed"])
        self.assertIn("HOLDOUT_READ_ALLOWED_BEFORE_LOCK", result["failures"])

    def test_validate_catches_missing_tca_dependency(self):
        contract = design_contract()
        contract["tca_model_dependency"]["stage_4_train_candidate_builder_must_use_tca"] = False
        result = validate_design_contract_payload(contract, search_space_freeze(), anti_overfit_controls())
        self.assertFalse(result["validation_passed"])
        self.assertIn("STAGE4_TCA_MODEL_DEPENDENCY_MISSING", result["failures"])

    def test_validate_catches_missing_ttl_requirement(self):
        contract = design_contract()
        contract["edge_ttl_requirement"]["portfolio_assembly_allowed_without_ttl_enrollment"] = True
        result = validate_design_contract_payload(contract, search_space_freeze(), anti_overfit_controls())
        self.assertFalse(result["validation_passed"])
        self.assertIn("PORTFOLIO_ASSEMBLY_ALLOWED_WITHOUT_EDGE_TTL", result["failures"])

    def test_no_activation_safety_boundaries(self):
        contract = design_contract()
        safety = {item["key"]: item["required_value"] for item in contract["safety_boundaries"]}
        self.assertFalse(safety["network_used"])
        self.assertFalse(safety["public_network_requests_executed"])
        self.assertFalse(safety["api_key_required"])
        self.assertFalse(safety["private_endpoint_used"])
        self.assertFalse(safety["signed_request_used"])
        self.assertFalse(safety["order_endpoint_used"])
        self.assertFalse(safety["paper_order_created"])
        self.assertFalse(safety["real_order_created"])
        self.assertFalse(safety["paper_start_allowed"])
        self.assertFalse(safety["live_trading"])
        self.assertFalse(safety["activation_created"])
        self.assertFalse(safety["xgb_retrained"])
        self.assertFalse(safety["sizing_modified"])

    def test_every_bucket_has_economic_mechanism_and_direction(self):
        buckets = feature_buckets()
        self.assertGreaterEqual(len(buckets), 25)
        for bucket in buckets:
            self.assertTrue(bucket.mechanism_hint)
            self.assertTrue(bucket.economic_role)
            self.assertGreaterEqual(len(bucket.allowed_directions), 1)
            self.assertLessEqual(len(bucket.allowed_directions), 2)

    def test_search_space_hash_is_deterministic(self):
        freeze_one = search_space_freeze()
        freeze_two = search_space_freeze()
        self.assertEqual(freeze_one["search_space_hash"], freeze_two["search_space_hash"])
        self.assertTrue(freeze_one["search_space_hash"].startswith("sha256:"))

    def test_candidate_lock_protocol_requires_rule_hash(self):
        controls = anti_overfit_controls()
        lock = controls["candidate_lock_protocol"]
        self.assertTrue(lock["locked_json_required"])
        self.assertTrue(lock["sha256_rule_hash_required"])
        self.assertTrue(lock["locked_before_oos_required"])
        self.assertTrue(lock["modification_after_oos_requires_discarding_holdout"])

    def test_gate_definitions_completeness(self):
        gates = gate_definitions()
        gate_ids = {gate.gate_id for gate in gates}
        required = {
            "TRAIN_WIN_RATE",
            "TRAIN_NET_R",
            "OOS_WIN_RATE",
            "NO_OOS_TUNING",
            "FDR_CONTROL",
            "ECONOMIC_RATIONALE",
        }
        self.assertTrue(required.issubset(gate_ids))
        self.assertGreaterEqual(len(gates), 12)
        for gate in gates:
            self.assertIn(gate.hardness, {"HARD", "ABSOLUTE"})
            self.assertTrue(gate.partition)
            self.assertTrue(gate.threshold)

    def test_pipeline_stage_sequence_is_frozen(self):
        stages = pipeline_stages()
        self.assertEqual([stage.stage_id for stage in stages], ["S1", "S2", "S3", "S4", "S5"])
        self.assertFalse(any(stage.activation_allowed for stage in stages))
        self.assertFalse(any(stage.may_tune_parameters for stage in stages))
        self.assertFalse(any(stage.may_touch_holdout for stage in stages[:4]))
        self.assertTrue(stages[-1].may_touch_holdout)

    def test_economic_mechanisms_are_complete_and_unique(self):
        mechanisms = economic_mechanisms()
        ids = [mechanism.mechanism_id for mechanism in mechanisms]
        required = {
            "FUNDING_RATE_REVERSION",
            "LIQUIDATION_CASCADE",
            "CROWDING_REVERSAL",
            "OI_DIVERGENCE",
            "VOLATILITY_REGIME_TRANSITION",
            "BASIS_OR_FLOW_DISLOCATION",
        }
        self.assertTrue(required.issubset(set(ids)))
        self.assertEqual(len(ids), len(set(ids)))
        for mechanism in mechanisms:
            self.assertTrue(mechanism.one_sentence_rationale_template)
            self.assertGreaterEqual(len(mechanism.required_feature_families), 1)

    def test_allowed_feature_names_are_unique_and_match_buckets(self):
        names = allowed_feature_names()
        self.assertEqual(len(names), len(set(names)))
        self.assertEqual(set(names), {bucket.feature for bucket in feature_buckets()})
        self.assertIn("bybit_funding_z", names)
        self.assertIn("bybit_oi_change_pct_1h", names)
        self.assertIn("bybit_ls_ratio", names)

    def test_combination_slot_count_matches_expected(self):
        self.assertEqual(_combination_slot_count(3), 10076)

    def test_source_tca_and_ttl_contracts_are_present(self):
        source = source_dependency_contract()
        self.assertEqual(source["required_source"], "r55_1_report.json")
        self.assertEqual(source["required_key"], "dataset_contract_passed")
        self.assertTrue(source["required_value"])

        tca = tca_model_dependency_contract()
        self.assertTrue(tca["stage_4_train_candidate_builder_must_use_tca"])
        self.assertTrue(tca["stage_5_oos_validator_must_use_tca"])
        self.assertFalse(tca["gross_r_allowed_for_gate"])

        ttl = edge_ttl_requirement_contract()
        self.assertEqual(ttl["ttl_days"], 30)
        self.assertTrue(ttl["rolling_review_required"])
        self.assertFalse(ttl["portfolio_assembly_allowed_without_ttl_enrollment"])

    def test_data_module_owns_argparse_help(self):
        parser = build_arg_parser()
        help_text = parser.format_help()
        self.assertIn("--overwrite-output", help_text)
        self.assertIn("--progress", help_text)
        self.assertIn("--module-level", help_text)
        self.assertIn("No discovery", help_text)

    def test_report_artifact_hashes_match_written_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = run_auto_edge_design_contract(Path(tmp), overwrite=True)
            contract = json.loads((Path(tmp) / "r56_0_design_contract.json").read_text(encoding="utf-8"))
            freeze = json.loads((Path(tmp) / "r56_0_search_space_freeze.json").read_text(encoding="utf-8"))
            controls = json.loads((Path(tmp) / "r56_0_anti_overfit_controls.json").read_text(encoding="utf-8"))
            self.assertEqual(report["contract_hash"], contract["contract_hash"])
            self.assertEqual(report["search_space_hash"], freeze["search_space_hash"])
            self.assertEqual(report["anti_overfit_controls_hash"], controls["controls_hash"])


if __name__ == "__main__":
    unittest.main()
