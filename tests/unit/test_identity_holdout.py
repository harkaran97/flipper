"""
test_identity_holdout.py

Runs the vehicle-identity decoder over the independent HOLDOUT corpus
(tests/corpus/holdout.jsonl): 600 UK listing titles written and labelled
without looking at the tuning corpus (titles.jsonl) or the decoder output.
It measures whether the decoder generalises beyond the rows it was tuned on.

Reuses the evaluation helpers from tests/corpus/eval_identity.py (critical
accuracy = make + model + perf_badge + generation when known; a dangerous
error is a perf_badge mismatch where the gold or decoded car is hot/super).
Failures are printed so the run doubles as a report.

Run from the repo root:
    python3 -m pytest tests/unit/test_identity_holdout.py -q -s
"""
import json
import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "../../backend"))
sys.path.insert(0, os.path.join(HERE, "../corpus"))

import eval_identity  # noqa: E402

HOLDOUT = os.path.join(HERE, "..", "corpus", "holdout.jsonl")
CRITICAL_MIN = 0.90
SLUG_FIELDS = ("make", "model", "generation", "trim", "perf_badge", "variant")


def _rows():
    return eval_identity.load_corpus(HOLDOUT)


def test_holdout_is_well_formed():
    rows = _rows()
    assert len(rows) >= 600
    titles = set()
    for row in rows:
        gold = row["gold"]
        assert row["title"].lower() not in titles, row["title"]
        titles.add(row["title"].lower())
        assert gold["make"] and gold["model"], row
        for field in SLUG_FIELDS:
            value = gold.get(field)
            if value is not None:
                assert value == value.lower() and " " not in value, (field, value)
        if gold["perf_badge"] is not None:
            assert gold["performance"] in ("warm", "hot", "super"), row
            assert gold["perf_badge"] == gold["trim"], row


@pytest.fixture(scope="module")
def results():
    try:
        decode = eval_identity.load_decoder()
    except eval_identity.DecoderMissing as exc:
        pytest.skip(str(exc))
    return eval_identity.evaluate(_rows(), decode)


def _print_failure(res):
    bad = {f: {"gold": res["gold"].get(f), "got": res["got"].get(f)} for f, ok in res["checks"].items() if not ok}
    print(json.dumps({"title": res["title"], "dangerous": res["dangerous"], "wrong": bad}, default=str))


def test_holdout_critical_accuracy(results):
    summary = eval_identity.summarise(results)
    print(f"\nholdout critical accuracy {summary['critical_accuracy']:.3f} over {summary['rows']} rows")
    for field, v in summary["per_field"].items():
        print(f"  {field:<13} {v['acc']:.3f} ({v['ok']}/{v['n']})")
    print("per-make critical accuracy (weakest first):")
    for make, v in sorted(summary["per_make"].items(), key=lambda kv: kv[1]["acc"])[:15]:
        print(f"  {make:<15} {v['acc']:.3f} ({v['ok']}/{v['n']})")
    print("critical failures:")
    for res in results:
        if not res["critical"]:
            _print_failure(res)
    assert summary["critical_accuracy"] >= CRITICAL_MIN


def test_holdout_no_dangerous_perf_badge_errors(results):
    dangerous = [r for r in results if r["dangerous"]]
    print(f"\nholdout dangerous perf-badge errors: {len(dangerous)}")
    for res in dangerous:
        _print_failure(res)
    assert not dangerous, f"{len(dangerous)} dangerous perf-badge errors (see output above)"
