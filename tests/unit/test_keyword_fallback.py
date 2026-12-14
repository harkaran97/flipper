"""
test_keyword_fallback.py

Fault detection without the AI (Dec 2026: Anthropic credit ran out and every new
listing stalled), and the Haiku 5.5 response handling.

- keyword_detector reads faults from listing text: component + fault state,
  negation ("no rust"), completed work ("cambelt done"), symptoms ("mayo").
- problem_detector falls back to it when the AI is unavailable, marks the
  listing fault_detection="keyword" and the faults source="keyword"; with
  allow_keyword_fallback=False (re-detection) it changes nothing.
- ai_service reads the answer from the text block (Haiku 5.5 replies can open
  with thinking blocks) and treats a refusal / truncated reply as unavailable.

Run from the repo root:
    python -m pytest tests/unit/test_keyword_fallback.py -v
"""
import asyncio
import os
import sys
import types
import uuid

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../backend"))

from app.api import reprice_feed
from app.events.types import EventType
from app.models.exterior_condition import ExteriorCondition
from app.models.fault import DetectedFault
from app.models.listing import Listing
from app.models.vehicle import Vehicle
from app.services import ai_service, problem_detector
from app.services.ai_service import AIUnavailableError
from app.services.fault_taxonomy import CANONICAL_FAULT_TYPES
from app.services.keyword_detector import detect_faults, detect_problems_keywords, infer_mileage, infer_year


def _types(title, description, transmission=None):
    faults, _ = detect_faults(title, description, transmission)
    return {f["fault_type"] for f in faults}


def _all_types(title, description):
    return {f["fault_type"] for f in detect_problems_keywords(title, description)["mechanical_faults"]}


# ---------- keyword detector: what it finds ----------

@pytest.mark.parametrize("description,expected", [
    ("Clutch slipping, otherwise drives fine", "clutch_failure"),
    ("needs a new clutch", "clutch_failure"),
    ("Mayo under the oil cap", "head_gasket_failure"),
    ("head gasket has gone", "head_gasket_failure"),
    ("cambelt snapped", "timing_belt_failure"),
    ("cambelt is overdue", "timing_belt_failure"),
    ("timing chain rattle on start up", "timing_chain_failure"),
    ("Needs a new engine, seized", "engine_failure"),
    ("Non runner, won't start", "non_start_unknown"),
    ("turbo whistle and no boost", "turbo_failure"),
    ("DPF light on", "dpf_fault"),
    ("EGR valve stuck", "egr_fault"),
    ("front brakes need replacing", "brake_fault"),
    ("air con needs a regas", "ac_fault"),
    ("exhaust blowing", "exhaust_fault"),
    ("overheating in traffic", "overheating"),
    ("losing coolant", "coolant_leak"),
    ("alternator not charging", "alternator_failure"),
    ("broken coil spring front left", "suspension_failure"),
    ("airbag light on", "airbag_srs_fault"),
    ("cat has been stolen", "cat_fault"),
    ("Engine management light on", "other:engine_warning_light"),
    ("misfiring on cylinder 2", "other:misfire"),
])
def test_finds_stated_faults(description, expected):
    assert expected in _types("Ford Focus 2012", description)


def test_canonical_types_only_or_other():
    text = ("clutch slipping, cambelt overdue, mayo under the cap, dpf light on, turbo gone, "
            "exhaust blowing, abs light on, misfire")
    for t in _types("VW Golf 2010", text):
        assert t in CANONICAL_FAULT_TYPES or t.startswith("other:")


def test_gearbox_fault_on_an_automatic_is_auto_gearbox():
    assert "auto_gearbox_fault" in _types("Ford Mondeo automatic 2011", "gearbox jumps out of gear")
    assert "gearbox_failure" in _types("Ford Mondeo manual 2011", "gearbox jumps out of gear")
    assert "dsg_mechatronic_failure" in _types("Audi A3 DSG 2014", "gearbox flashing PRNDS")


@pytest.mark.parametrize("description", [
    "No rust anywhere, rust free underneath",
    "Never had any head gasket issues",
    "no warning lights on the dash",
    "No start issues, starts first time",
    "Cambelt and water pump done at 80k",
    "New clutch fitted last year",
    "Recently replaced turbo",
    "Cambelt due at 100k (currently 70k)",
    "A little white smoke on cold start that clears",
    "Headlining sagging slightly",
    "Comes with a chain and padlock for the steering wheel",
    "Drives perfectly, full service history, long MOT",
    "",
])
def test_no_fault_from_clean_or_completed_text(description):
    assert _all_types("Ford Fiesta 2010", description) == set()


def test_apart_from_ends_a_negation():
    assert "clutch_failure" in _types("Vauxhall Corsa 2015", "Nothing wrong with it apart from the clutch slipping")


def test_completed_work_goes_to_recent_work_not_faults():
    faults, recent = detect_faults("VW Golf 2009", "Cambelt and water pump done at 80k miles. New battery fitted.")
    assert faults == []
    assert any("cambelt" in r["description"] for r in recent)
    assert any("battery" in r["description"] for r in recent)


def test_needs_beats_new():
    faults, recent = detect_faults("VW Golf 2009", "Needs a new clutch")
    assert {f["fault_type"] for f in faults} == {"clutch_failure"}
    assert recent == []


def test_rust_severity_structural_vs_cosmetic():
    r = detect_problems_keywords("Honda Civic 2004", "Sills rotten, needs welding for MOT")
    assert r["exterior"]["rust_severity"] == "high"
    r = detect_problems_keywords("Honda Civic 2004", "A bit of surface rust on the rear arch")
    assert r["exterior"]["rust_severity"] == "low"
    r = detect_problems_keywords("Honda Civic 2004", "No rust")
    assert r["exterior"]["rust_severity"] == "none"


def test_ai_schema_and_markers():
    r = detect_problems_keywords("Ford Focus 1.6 2012 spares or repair", "Non runner. Sold as seen.")
    assert set(r) >= {"write_off_category", "mechanical_faults", "recent_work", "exterior", "driveable",
                      "vagueness_signals", "overall_confidence", "trim", "listing_type", "vehicle"}
    assert r["detection_method"] == "keyword"
    assert r["driveable"] is False
    assert "sold as seen" in r["vagueness_signals"] and "spares or repair" in r["vagueness_signals"]
    for f in r["mechanical_faults"]:
        # the scorer reads confidence < 0.5 as a vague signal, not a fault
        assert f["confidence"] >= 0.5
        assert f["evidence"] and f["explanation"] and f["severity"] in {"critical", "high", "medium", "low"}


def test_parts_only_title():
    assert detect_problems_keywords("Breaking Mini Cooper S R56 2008", "")["listing_type"] == "parts_only"
    assert detect_problems_keywords("Mini Cooper S R56 2008", "")["listing_type"] != "parts_only"


def test_vehicle_fields_only_when_missing():
    r = detect_problems_keywords("2011 Suzuki Jimny 1.3 SZ4 petrol 61k miles", "", missing_fields=["year", "mileage"])
    assert r["vehicle"]["year"] == 2011 and r["vehicle"]["mileage"] == 61000
    assert r["vehicle"]["fuel_type"] is None and r["vehicle"]["make"] is None
    assert r["trim"] == "SZ4"


@pytest.mark.parametrize("title,description,year", [
    ("Vauxhall Astra 1.6 SRi 2010", "", 2010),
    ("Vauxhall Astra 61 plate", "", 2011),
    ("Vauxhall Astra SRi", "15 reg, cambelt done 2019", 2015),
    ("Vauxhall Astra SRi", "cambelt done 2019", None),  # a service date is not the car's year
])
def test_infer_year(title, description, year):
    assert infer_year(title, description) == year


@pytest.mark.parametrize("title,description,miles", [
    ("Ford Focus 98k miles", "", 98000),
    ("Ford Focus 98,500 miles", "", 98500),
    ("Ford Focus", "Mileage: 145,000", 145000),
    ("Ford Focus", "cambelt done at 80k miles", None),  # a service interval is not the mileage
])
def test_infer_mileage(title, description, miles):
    assert infer_mileage(title, description) == miles


# ---------- problem_detector: fallback wiring ----------

class _Result:
    def __init__(self, rows):
        self._rows = rows

    def scalar_one_or_none(self):
        return self._rows[0] if self._rows else None

    def scalars(self):
        return self

    def all(self):
        return list(self._rows)


class _FakeSession:
    """Answers detect_problems' queries by entity; records adds, deletes, commits."""

    def __init__(self, listing, vehicle):
        self.listing, self.vehicle = listing, vehicle
        self.added, self.deleted = [], []
        self.commits = self.rollbacks = 0

    async def execute(self, stmt):
        if stmt.is_delete:
            self.deleted.append(stmt.table.name)
            return _Result([])
        entity = stmt.column_descriptions[0]["entity"]
        if entity is Listing:
            return _Result([self.listing])
        if entity is Vehicle:
            return _Result([self.vehicle])
        return _Result([])

    def add(self, obj):
        self.added.append(obj)

    async def flush(self):
        for obj in self.added:
            if getattr(obj, "id", None) is None and hasattr(obj, "id"):
                obj.id = uuid.uuid4()

    async def commit(self):
        self.commits += 1

    async def rollback(self):
        self.rollbacks += 1


class _FakeBus:
    def __init__(self):
        self.events = []

    async def emit(self, event):
        self.events.append(event)


def _listing_and_vehicle(description):
    listing = Listing(id=uuid.uuid4(), source="ebay", external_id="1", title="VW Golf GT TDI 2009",
                      description=description, price_pence=150000, url="https://example.invalid/1",
                      processed=False)
    vehicle = Vehicle(listing_id=listing.id, make="Volkswagen", model="Golf", year=2009,
                      fuel_type="Diesel", transmission="Manual", mileage=120000, body_type="Hatchback",
                      engine_cc=1968)
    return listing, vehicle


def _ai_down(monkeypatch):
    async def _raise(**kwargs):
        raise AIUnavailableError("credit balance is too low")
    monkeypatch.setattr(problem_detector, "detect_problems_ai", _raise)


def test_ai_unavailable_falls_back_to_keywords(monkeypatch):
    _ai_down(monkeypatch)
    listing, vehicle = _listing_and_vehicle("Clutch slipping. Cambelt done at 80k.")
    session, bus = _FakeSession(listing, vehicle), _FakeBus()

    outcome = asyncio.run(problem_detector.detect_problems(session, listing.id, bus))

    assert outcome == problem_detector.DETECTED_KEYWORD
    faults = [o for o in session.added if isinstance(o, DetectedFault)]
    assert [f.issue for f in faults] == ["clutch_failure"]
    assert all(f.source == "keyword" for f in faults)
    assert any(isinstance(o, ExteriorCondition) for o in session.added)
    assert listing.processed is True and listing.fault_detection == "keyword"
    assert listing.recent_work_json and "cambelt" in listing.recent_work_json[0]["description"]
    assert [e.type for e in bus.events] == [EventType.PROBLEMS_DETECTED]
    # never the stub's made-up fault
    assert all(f.issue != "timing_chain_failure" for f in faults)


def test_redetect_without_ai_changes_nothing(monkeypatch):
    _ai_down(monkeypatch)
    listing, vehicle = _listing_and_vehicle("Clutch slipping")
    listing.processed, listing.fault_detection = True, "keyword"
    session, bus = _FakeSession(listing, vehicle), _FakeBus()

    outcome = asyncio.run(problem_detector.detect_problems(
        session, listing.id, bus, allow_keyword_fallback=False, replace_existing=True))

    assert outcome == problem_detector.AI_UNAVAILABLE
    assert session.added == [] and session.deleted == [] and session.commits == 0
    assert session.rollbacks == 1 and bus.events == []
    assert listing.fault_detection == "keyword"


def test_ai_redetect_replaces_keyword_faults(monkeypatch):
    async def _ai(**kwargs):
        return {
            "write_off_category": "clean",
            "mechanical_faults": [{"fault_type": "clutch_failure", "severity": "medium",
                                   "evidence": "clutch slipping", "explanation": "x", "confidence": 0.9}],
            "recent_work": [], "exterior": {}, "driveable": True, "vagueness_signals": [],
            "overall_confidence": 0.8, "trim": "GT", "listing_type": "whole_vehicle", "vehicle": {},
        }
    monkeypatch.setattr(problem_detector, "detect_problems_ai", _ai)
    listing, vehicle = _listing_and_vehicle("Clutch slipping")
    listing.processed, listing.fault_detection = True, "keyword"
    listing.skip_reason = "excluded:unpriced_repair"
    session, bus = _FakeSession(listing, vehicle), _FakeBus()

    outcome = asyncio.run(problem_detector.detect_problems(
        session, listing.id, bus, allow_keyword_fallback=False, replace_existing=True))

    assert outcome == problem_detector.DETECTED_AI
    assert set(session.deleted) == {"detected_faults", "exterior_conditions", "listing_fault_outcomes"}
    assert [f.source for f in session.added if isinstance(f, DetectedFault)] == ["ai"]
    assert listing.fault_detection == "ai" and listing.skip_reason is None
    assert len(bus.events) == 1


def test_redetect_run_stops_when_ai_stays_down(monkeypatch):
    calls = []

    async def _not_redetected(bus, listing_id, redetect=False):
        calls.append(listing_id)
        return "worth_buying", "worth_buying", "not_redetected:ai_unavailable"

    monkeypatch.setattr(reprice_feed, "reprice_listing", _not_redetected)
    ids = [uuid.uuid4() for _ in range(10)]
    summary = asyncio.run(reprice_feed.reprice_listings(_FakeBus(), ids, redetect=True))
    assert len(calls) == reprice_feed._MAX_AI_MISSES_IN_A_ROW
    assert summary["not_redetected"] == 3 and summary["repriced"] == 0


# ---------- ai_service: Haiku 5.5 replies ----------

def _fake_anthropic(monkeypatch, message, seen):
    class _Client:
        def __init__(self, *a, **k):
            self.messages = self

        async def create(self, **kwargs):
            seen.update(kwargs)
            return message

    monkeypatch.setattr(ai_service.settings, "anthropic_api_key", "sk-ant-test-key-123")
    monkeypatch.setitem(sys.modules, "anthropic", types.SimpleNamespace(AsyncAnthropic=_Client))


def _message(content, stop_reason="end_turn"):
    return types.SimpleNamespace(
        content=content, stop_reason=stop_reason,
        usage=types.SimpleNamespace(input_tokens=100, output_tokens=50),
    )


def _call():
    return asyncio.run(ai_service.detect_problems_ai(
        make="Vauxhall", model="Corsa", year=2016, fuel_type="Petrol", engine_code=None,
        title="Vauxhall Corsa 1.4 SRi", description="clutch slipping",
    ))


def test_reply_opening_with_thinking_block_is_parsed(monkeypatch):
    seen = {}
    _fake_anthropic(monkeypatch, _message([
        types.SimpleNamespace(type="thinking", thinking="", signature="sig"),
        types.SimpleNamespace(type="text", text='{"mechanical_faults": [], "recent_work": []}'),
    ]), seen)
    assert _call() == {"mechanical_faults": [], "recent_work": []}
    assert seen["model"] == "claude-haiku-5-5"
    assert seen["output_config"] == {"effort": ai_service.AI_EFFORT}
    assert seen["max_tokens"] >= 8000  # room for thinking before the JSON
    assert "temperature" not in seen


@pytest.mark.parametrize("stop_reason", ["refusal", "max_tokens"])
def test_refusal_or_truncated_reply_is_unavailable(monkeypatch, stop_reason):
    _fake_anthropic(monkeypatch, _message([types.SimpleNamespace(type="text", text="{")], stop_reason), {})
    with pytest.raises(AIUnavailableError):
        _call()
