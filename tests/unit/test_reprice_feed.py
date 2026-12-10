"""
test_reprice_feed.py

Unit tests for /reprice-feed's pure fault-renaming helper (TASK_042):
stored free-form fault names are mapped onto the canonical taxonomy, duplicates
merge like canonicalise_faults, non_start_unknown goes when a cause is present,
and a second pass changes nothing.

Run from backend/ directory:
    python -m pytest ../tests/unit/test_reprice_feed.py -v
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../backend"))

from app.api.reprice_feed import plan_fault_renames


def _fault(fid, issue, confidence=0.8, evidence="", explanation=""):
    return {"id": fid, "issue": issue, "confidence": confidence,
            "evidence": evidence, "explanation": explanation}


def _apply(faults, renames, delete_ids):
    out = []
    for f in faults:
        if f["id"] in delete_ids:
            continue
        out.append({**f, "issue": renames.get(f["id"], f["issue"])})
    return out


def test_f_pace_engine_faults_become_engine_failure_and_non_start_dropped():
    faults = [
        _fault("a", "engine_not_running", 0.9, evidence="engine has seized, needs a new engine"),
        _fault("b", "unknown_engine_fault", 0.6, evidence="won't start, cause unknown"),
    ]
    renames, delete_ids = plan_fault_renames(faults)
    result = _apply(faults, renames, delete_ids)
    assert [f["issue"] for f in result] == ["engine_failure"]
    assert renames == {"a": "engine_failure"}
    assert delete_ids == ["b"]


def test_duplicates_merge_keeping_highest_confidence():
    faults = [
        _fault("1", "clutch_slipping", 0.5),
        _fault("2", "clutch", 0.9),
        _fault("3", "clutch_failure", 0.7),
    ]
    renames, delete_ids = plan_fault_renames(faults)
    assert renames == {"2": "clutch_failure"}
    assert sorted(delete_ids) == ["1", "3"]


def test_tie_keeps_first_by_id():
    faults = [_fault("b", "dpf", 0.8), _fault("a", "dpf_fault", 0.8)]
    renames, delete_ids = plan_fault_renames(faults)
    assert renames == {}
    assert delete_ids == ["b"]


def test_non_start_unknown_kept_without_a_cause():
    faults = [_fault("x", "non_runner", 0.7, evidence="non runner, don't know why"),
              _fault("y", "dent_on_door", 0.6)]
    renames, delete_ids = plan_fault_renames(faults)
    assert renames == {"x": "non_start_unknown", "y": "panel_damage"}
    assert delete_ids == []


def test_unknown_name_becomes_other_and_stays_stable():
    faults = [_fault("z", "squeaky_glovebox", 0.5)]
    renames, delete_ids = plan_fault_renames(faults)
    assert renames == {"z": "other:squeaky_glovebox"}
    again = _apply(faults, renames, delete_ids)
    assert plan_fault_renames(again) == ({}, [])


def test_already_canonical_is_untouched_and_idempotent():
    faults = [_fault("1", "engine_failure", 0.9), _fault("2", "battery_failure", 0.4)]
    assert plan_fault_renames(faults) == ({}, [])
    old = [_fault("1", "engine_not_running", 0.9, evidence="needs new engine"),
           _fault("2", "head_gasket_blown", 0.8), _fault("3", "flat_battery", 0.5)]
    first = _apply(old, *plan_fault_renames(old))
    assert plan_fault_renames(first) == ({}, [])
    assert {f["issue"] for f in first} == {"engine_failure", "head_gasket_failure", "battery_failure"}


def test_empty_input():
    assert plan_fault_renames([]) == ({}, [])
