"""
test_fault_taxonomy.py

Unit tests for TASK_042 W2 — canonical fault taxonomy, AI prompt, synonym
mapping, no placeholder costs, unknown-cause non-runner expected cost, and
unpriced faults never being STRONG.

Run from backend/ directory:
    python -m pytest ../tests/unit/test_fault_taxonomy.py -v
"""
import inspect
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../backend"))

from app.core import seed_data
from app.models.enums import OpportunityClass
from app.services import problem_detector, repair_estimator
from app.services.ai_service import PROBLEM_DETECTION_PROMPT, build_problem_detection_prompt
from app.services.fault_taxonomy import (
    CANONICAL_FAULT_TYPES,
    canonicalise_fault_type,
    canonicalise_faults,
    expected_non_start_cost,
)
from app.services.opportunity_scorer import classify_opportunity_with_reason


# ---------------------------------------------------------------------------
# Seed taxonomy
# ---------------------------------------------------------------------------

SPEC_FAULTS = [
    "engine_failure", "non_start_unknown", "head_gasket_failure", "timing_chain_failure",
    "timing_belt_failure", "clutch_failure", "dmf_failure", "gearbox_failure",
    "auto_gearbox_fault", "dsg_mechatronic_failure", "turbo_failure", "dpf_fault",
    "egr_fault", "injector_failure", "fuel_pump_failure", "alternator_failure",
    "starter_motor_failure", "battery_failure", "coolant_leak", "water_pump_failure",
    "radiator_failure", "abs_fault", "suspension_failure", "brake_fault", "exhaust_fault",
    "ecu_failure", "wiring_fault", "ac_fault", "airbag_srs_fault", "mot_failure",
    "panel_damage", "rust",
]


def test_spec_faults_are_canonical():
    missing = [f for f in SPEC_FAULTS if f not in CANONICAL_FAULT_TYPES]
    assert missing == []


def test_every_canonical_fault_has_labour_days():
    assert set(seed_data.LABOUR_DAYS_DEFAULTS) >= CANONICAL_FAULT_TYPES


def test_every_canonical_fault_has_parts_except_priors_and_flood():
    with_parts = {p["fault_type"] for p in seed_data.FAULT_PARTS_SEED}
    without = CANONICAL_FAULT_TYPES - with_parts
    assert without == {"non_start_unknown", "flood_damage"}


def test_fault_parts_reference_canonical_types_and_are_unique():
    keys = [(p["fault_type"], p["part_name"]) for p in seed_data.FAULT_PARTS_SEED]
    assert len(keys) == len(set(keys)), "seeding is keyed on fault_type + part_name"
    assert {k[0] for k in keys} <= CANONICAL_FAULT_TYPES


def test_engine_failure_is_recon_engine_and_six_days():
    parts = [p["part_name"] for p in seed_data.FAULT_PARTS_SEED if p["fault_type"] == "engine_failure"]
    assert "Reconditioned engine" in parts
    assert seed_data.LABOUR_DAYS_DEFAULTS["engine_failure"] == 6.0


def test_non_start_priors_sum_to_one_and_are_canonical_and_labelled():
    priors = seed_data.NON_START_PRIORS
    assert sum(priors.values()) == pytest.approx(1.0)
    assert set(priors) <= CANONICAL_FAULT_TYPES
    assert "non_start_unknown" not in priors
    assert set(priors) == set(seed_data.NON_START_CAUSE_LABELS)


# ---------------------------------------------------------------------------
# Prompt construction
# ---------------------------------------------------------------------------

def _prompt():
    return build_problem_detection_prompt(
        make="Jaguar", model="F-Pace", year=2018, fuel_type="diesel", engine_code="1999",
        title="Jaguar F-Pace non runner", description="Not worth me paying to have a new engine fitted",
        mileage=90000, price_pence=650000, missing_fields=["body_type"],
    )


def test_prompt_lists_every_canonical_fault_type():
    prompt = _prompt()
    for fault_type in CANONICAL_FAULT_TYPES:
        assert f"- {fault_type}:" in prompt


def test_prompt_has_other_rule_and_non_runner_guidance():
    prompt = _prompt()
    assert "other:<short_snake_case>" in prompt
    assert "non_start_unknown" in prompt
    assert "engine_failure" in prompt
    assert "Not worth me paying to have a new engine fitted" in prompt


def test_prompt_template_has_no_free_form_fault_type_instruction():
    assert "<normalised_fault_type>" not in PROBLEM_DETECTION_PROMPT
    assert "{canonical_fault_types}" in PROBLEM_DETECTION_PROMPT


# ---------------------------------------------------------------------------
# Synonym mapping
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("raw,evidence,expected", [
    ("engine_failure", "", "engine_failure"),
    ("unknown_engine_fault", "not worth me paying to have a new engine fitted", "engine_failure"),
    ("engine_not_running", "engine seized", "engine_failure"),
    ("engine_seized", "", "engine_failure"),
    ("needs_new_engine", "", "engine_failure"),
    ("engine_blown", "", "engine_failure"),
    ("other:engine_blown", "", "engine_failure"),
    ("engine_not_running", "non runner", "non_start_unknown"),
    ("wont_start", "won't start, don't know why", "non_start_unknown"),
    ("non_starter", "", "non_start_unknown"),
    ("battery_flat", "flat battery, won't start", "battery_failure"),
    ("starter_motor_jammed", "", "starter_motor_failure"),
    ("head_gasket", "mayo under cap", "head_gasket_failure"),
    ("cambelt_snapped", "", "timing_belt_failure"),
    ("clutch_slipping", "", "clutch_failure"),
    ("dsg_mechatronic", "", "dsg_mechatronic_failure"),
    ("failed_mot", "", "mot_failure"),
    ("Head Gasket Failure", "", "head_gasket_failure"),
    ("sunroof_leak", "sunroof leaks when it rains", "other:sunroof_leak"),
    ("other:sunroof_leak", "", "other:sunroof_leak"),
    ("unknown_engine_fault", "engine light on", "other:unknown_engine_fault"),
])
def test_canonicalise_fault_type(raw, evidence, expected):
    assert canonicalise_fault_type(raw, evidence) == expected


def test_engine_done_miles_is_not_engine_failure():
    assert canonicalise_fault_type("gearbox_noise", "engine done 60k, gearbox whines") == "gearbox_failure"


def test_fpace_faults_collapse_to_engine_failure():
    """Production F-Pace: two invented fault types → one engine_failure."""
    faults = canonicalise_faults([
        {"fault_type": "engine_not_running", "evidence": "non runner", "confidence": 0.9},
        {"fault_type": "unknown_engine_fault",
         "evidence": "not worth me paying to have a new engine fitted", "confidence": 0.8},
    ])
    assert [f["fault_type"] for f in faults] == ["engine_failure"]
    assert faults[0]["raw_fault_type"] == "unknown_engine_fault"


def test_duplicates_keep_highest_confidence():
    faults = canonicalise_faults([
        {"fault_type": "clutch", "confidence": 0.4},
        {"fault_type": "clutch_failure", "confidence": 0.9},
    ])
    assert len(faults) == 1 and faults[0]["confidence"] == 0.9


def test_non_start_kept_when_no_cause_listed():
    faults = canonicalise_faults([
        {"fault_type": "non_start_unknown", "confidence": 0.9},
        {"fault_type": "panel_damage", "confidence": 0.7},
    ])
    assert {f["fault_type"] for f in faults} == {"non_start_unknown", "panel_damage"}


def test_non_start_dropped_when_cause_listed():
    faults = canonicalise_faults([
        {"fault_type": "non_start_unknown", "confidence": 0.9},
        {"fault_type": "battery_failure", "confidence": 0.7},
    ])
    assert [f["fault_type"] for f in faults] == ["battery_failure"]


# ---------------------------------------------------------------------------
# Placeholder removed
# ---------------------------------------------------------------------------

def test_no_placeholder_costs_in_pipeline_modules():
    for module in (problem_detector, repair_estimator):
        source = inspect.getsource(module)
        assert "30000" not in source and "80000" not in source, module.__name__
    assert not hasattr(problem_detector, "enrich_novel_fault")


def test_no_silent_one_day_labour_default():
    source = inspect.getsource(repair_estimator.get_labour_days)
    assert "return 1.0" not in source
    assert "return None" in source


# ---------------------------------------------------------------------------
# Unknown-cause non-runner expected cost
# ---------------------------------------------------------------------------

PRIORS = {"battery_failure": 0.5, "starter_motor_failure": 0.3, "engine_failure": 0.2}
LABOUR = {"battery_failure": 0.25, "starter_motor_failure": 0.5, "engine_failure": 6.0}
LABELS = {"battery_failure": "battery", "starter_motor_failure": "starter motor",
          "engine_failure": "replacement engine"}
COSTS = {"battery_failure": (8000, 12000), "starter_motor_failure": (10000, 20000),
         "engine_failure": (200000, 300000)}


def test_expected_non_start_cost_weights_causes():
    est = expected_non_start_cost(COSTS, PRIORS, LABOUR, diagnosis_days=0.5, labels=LABELS)
    assert est.parts_min_pence == round(0.5 * 8000 + 0.3 * 10000 + 0.2 * 200000)   # 47000
    assert est.parts_max_pence == round(0.5 * 12000 + 0.3 * 20000 + 0.2 * 300000)  # 72000
    assert est.man_days == pytest.approx(0.5 + 0.5 * 0.25 + 0.3 * 0.5 + 0.2 * 6.0, abs=0.01)
    assert isinstance(est.parts_min_pence, int) and isinstance(est.parts_max_pence, int)


def test_expected_non_start_explanation_states_basis():
    est = expected_non_start_cost(COSTS, PRIORS, LABOUR, diagnosis_days=0.5, labels=LABELS)
    assert "battery or starter motor" in est.explanation
    assert "£595" in est.explanation  # mid of £470–£720
    assert "20% chance it needs a replacement engine" in est.explanation


def test_expected_non_start_cost_normalises_priors():
    doubled = {k: v * 2 for k, v in PRIORS.items()}
    a = expected_non_start_cost(COSTS, PRIORS, LABOUR, labels=LABELS)
    b = expected_non_start_cost(COSTS, doubled, LABOUR, labels=LABELS)
    assert (a.parts_min_pence, a.parts_max_pence, a.man_days) == (b.parts_min_pence, b.parts_max_pence, b.man_days)


def test_expected_non_start_cost_unpriced_when_a_cause_has_no_cost():
    costs = {**COSTS, "engine_failure": None}
    assert expected_non_start_cost(costs, PRIORS, LABOUR, labels=LABELS) is None
    assert expected_non_start_cost({**COSTS}, PRIORS, {**LABOUR, "engine_failure": None}, labels=LABELS) is None


def test_expected_non_start_cost_with_seed_priors():
    costs = {c: (10000, 20000) for c in seed_data.NON_START_PRIORS}
    est = expected_non_start_cost(costs)
    assert (est.parts_min_pence, est.parts_max_pence) == (10000, 20000)
    assert est.man_days == seed_data.LABOUR_DAYS_DEFAULTS["non_start_unknown"]
    assert "battery or starter motor" in est.explanation


# ---------------------------------------------------------------------------
# Unpriced fault blocks STRONG
# ---------------------------------------------------------------------------

def _case(**overrides):
    kwargs = dict(
        true_margin_pct=55.0, true_profit_pence=692700, market_value_confidence="high",
        has_unpriced_faults=False, write_off_category="clean", vagueness_signals=[],
        listing_price_pence=450000, market_value_pence=1260000, comp_count=12,
        year=2018, fault_count=1,
    )
    kwargs.update(overrides)
    return kwargs


def test_priced_case_is_strong():
    assert classify_opportunity_with_reason(**_case())[0] == OpportunityClass.STRONG


def test_unpriced_fault_is_excluded():
    cls, reason = classify_opportunity_with_reason(**_case(has_unpriced_faults=True))
    assert cls == OpportunityClass.EXCLUDE
    assert reason == "unpriced_repair"


def test_evidence_mentioning_old_engine_swap_keeps_the_named_fault():
    from app.services.fault_taxonomy import canonicalise_fault_type
    got = canonicalise_fault_type("clutch_slip", evidence="Recon engine fitted 20k ago, clutch now slipping")
    assert got != "engine_failure"
