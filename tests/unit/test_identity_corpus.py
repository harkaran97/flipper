"""
test_identity_corpus.py

Runs the vehicle-identity decoder over the gold corpus (tests/corpus/titles.jsonl)
with the same evaluation as tests/corpus/eval_identity.py. Skipped until
app.services.vehicle_identity.decoder exists.

- critical accuracy (make + model + perf_badge + generation when known) must reach
  CRITICAL_MIN; the coordinator raises CRITICAL_MIN as the decoder improves.
- there must be ZERO dangerous errors: a perf_badge mismatch where the gold or the
  decoded car is a hot/super performance model. The failing rows are printed.

Run from the repo root:
    python3 -m pytest tests/unit/test_identity_corpus.py -q -s
"""
import json
import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "../../backend"))
sys.path.insert(0, os.path.join(HERE, "../corpus"))

import eval_identity  # noqa: E402

# Raised by the coordinator as the decoder improves.
CRITICAL_MIN = 0.96

SLUG_FIELDS = ("make", "model", "generation", "trim", "perf_badge", "variant")


def _rows():
    return eval_identity.load_corpus()


def test_corpus_is_well_formed():
    rows = _rows()
    assert len(rows) >= 1500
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
    adversarial = sum("adversarial" in r.get("tags", []) for r in rows)
    assert adversarial >= 400


@pytest.fixture(scope="module")
def results():
    try:
        decode = eval_identity.load_decoder()
    except eval_identity.DecoderMissing as exc:
        pytest.skip(str(exc))
    return eval_identity.evaluate(_rows(), decode)


def test_critical_accuracy(results):
    summary = eval_identity.summarise(results)
    print(f"\ncritical accuracy {summary['critical_accuracy']:.3f} over {summary['rows']} rows")
    for field, v in summary["per_field"].items():
        print(f"  {field:<13} {v['acc']:.3f} ({v['ok']}/{v['n']})")
    assert summary["critical_accuracy"] >= CRITICAL_MIN


def test_no_dangerous_perf_badge_errors(results):
    dangerous = [r for r in results if r["dangerous"]]
    print(f"\ndangerous perf-badge errors: {len(dangerous)}")
    for r in dangerous:
        print(json.dumps({"title": r["title"], "gold": r["gold"].get("perf_badge"), "got": r["got"].get("perf_badge"),
                          "gold_perf": r["gold"].get("performance"), "got_perf": r["got"].get("performance")}))
    assert not dangerous, f"{len(dangerous)} dangerous perf-badge errors (see output above)"
