"""
test_sold_tracker.py

Unit tests for services/sold_tracker.py: title normalisation, every
classify_disappearance rule, relist detection, absent-row detection, sale-price
estimates, the weighted median, pick_price_basis, record syncing, and one
run_sold_tracker pass over a fake session (loaders monkeypatched — no DB).

Run from repo root:
    python3 -m pytest tests/unit/test_sold_tracker.py -v
"""
import os
import sys
from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../backend"))

from app.adapters.ebay.insights import ItemStatus, SoldObservation
from app.services import sold_tracker as st
from app.services.sold_tracker import (
    ListingHistory,
    asking_observation,
    classify_disappearance,
    detect_relists,
    estimate_sale_price,
    find_absent,
    normalise_title,
    pick_price_basis,
    sync_record,
    weighted_median,
)
from config import settings

NOW = datetime(2026, 12, 11, 12, 0, 0)


def hist(url="https://www.ebay.co.uk/itm/100000000001", title="2009 VW GOLF GT TDI 140 5DR",
         first_days_ago=20, last_days_ago=5, times_seen=3, first=400000, last=400000, mileage=98000, **kw):
    return ListingHistory(url=url, title=title, first_seen_at=NOW - timedelta(days=first_days_ago),
                          last_seen_at=NOW - timedelta(days=last_days_ago), times_seen=times_seen,
                          first_asking_pence=first, last_asking_pence=last, mileage=mileage,
                          make="Volkswagen", model="Golf", **kw)


# ── normalise_title ───────────────────────────────────────────────────────

def test_normalise_title_strips_noise_and_punctuation():
    assert normalise_title("2009 VW Golf GT TDI - REDUCED!! FSH, HPI CLEAR") == "2009 VW GOLF GT TDI"
    assert normalise_title("2009 vw golf gt tdi") == normalise_title("**2009 VW GOLF GT TDI** ULEZ")
    assert normalise_title("") == ""


def test_normalise_title_keeps_trim_words():
    assert normalise_title("Golf GTI") != normalise_title("Golf GTD")
    assert "GT" in normalise_title("Golf GT TDI").split()


# ── classify_disappearance ───────────────────────────────────────────────

def test_probably_sold_base_case():
    c = classify_disappearance(hist(), NOW, absent_days=3)
    assert c.end_reason == "ended_probably_sold"
    assert c.confidence == 0.6
    assert c.ended_at == NOW - timedelta(days=5)
    assert c.days_listed == 15


def test_not_absent_long_enough_is_none():
    assert classify_disappearance(hist(last_days_ago=1), NOW, absent_days=3) is None


def test_verified_live_is_none():
    assert classify_disappearance(hist(), NOW, absent_days=3, status=ItemStatus("live")) is None


def test_sold_confirmed_wins():
    c = classify_disappearance(hist(times_seen=1, last=200000), NOW, absent_days=3, sold_confirmed=True)
    assert c.end_reason == "sold" and c.confidence == 1.0


def test_relisted_beats_everything_but_sold():
    c = classify_disappearance(hist(), NOW, absent_days=3, relisted_as_url="https://www.ebay.co.uk/itm/2")
    assert c.end_reason == "relisted"
    assert c.relisted_as_url == "https://www.ebay.co.uk/itm/2"
    # relisted even if not absent long enough — the new listing proves it
    assert classify_disappearance(hist(last_days_ago=0), NOW, relisted_as_url="x").end_reason == "relisted"


def test_seen_once_is_unsold():
    c = classify_disappearance(hist(times_seen=1), NOW, absent_days=3)
    assert c.end_reason == "ended_unsold" and c.confidence == 0.3


def test_big_price_cut_is_unsold():
    c = classify_disappearance(hist(first=400000, last=330000), NOW, absent_days=3)   # 17.5% cut
    assert c.end_reason == "ended_unsold"


def test_cut_at_15_percent_still_probably_sold_with_lower_confidence():
    c = classify_disappearance(hist(first=400000, last=340000), NOW, absent_days=3)   # exactly 15%
    assert c.end_reason == "ended_probably_sold"
    assert c.confidence == 0.5


def test_price_rise_is_not_a_cut():
    c = classify_disappearance(hist(first=380000, last=400000), NOW, absent_days=3)
    assert c.end_reason == "ended_probably_sold" and c.confidence == 0.6


def test_ran_to_scheduled_end_is_unsold():
    h = hist(scheduled_end_at=NOW - timedelta(days=5, hours=6))
    assert classify_disappearance(h, NOW, absent_days=3).end_reason == "ended_unsold"
    early = hist(scheduled_end_at=NOW + timedelta(days=10))
    assert classify_disappearance(early, NOW, absent_days=3).end_reason == "ended_probably_sold"


def test_confidence_boosts_and_cap():
    c = classify_disappearance(hist(times_seen=6), NOW, absent_days=3,
                               status=ItemStatus("ended", NOW - timedelta(days=4)))
    assert c.end_reason == "ended_probably_sold"
    assert c.confidence == 0.8
    assert c.ended_at == NOW - timedelta(days=4)   # eBay's end date preferred
    assert c.days_listed == 16


def test_listed_under_a_day_lowers_confidence():
    h = hist(first_days_ago=5, last_days_ago=5)
    h.last_seen_at = h.first_seen_at + timedelta(hours=6)
    c = classify_disappearance(h, NOW, absent_days=3)
    assert c.end_reason == "ended_probably_sold" and c.confidence == 0.5


def test_confidence_floor():
    h = hist(first=400000, last=350000, first_days_ago=5, last_days_ago=5)   # 12.5% cut, <1 day
    h.last_seen_at = h.first_seen_at + timedelta(hours=1)
    c = classify_disappearance(h, NOW, absent_days=3)
    assert c.confidence == 0.4
    assert 0.3 <= c.confidence <= 0.85


def test_absent_days_default_from_settings(monkeypatch):
    monkeypatch.setattr(settings, "sold_tracker_absent_days", 10)
    assert classify_disappearance(hist(last_days_ago=5), NOW) is None


# ── detect_relists ───────────────────────────────────────────────────────

def _new(url="https://www.ebay.co.uk/itm/100000000002", title="2009 VW Golf GT TDI 140 5dr - REDUCED",
         first_days_ago=3, price=380000, mileage=98200):
    return hist(url=url, title=title, first_days_ago=first_days_ago, last_days_ago=0,
                first=price, last=price, mileage=mileage)


def test_relist_detected():
    old = hist()
    assert detect_relists([old], [old, _new()], relist_days=21) == {old.url: _new().url}


@pytest.mark.parametrize("kw", [
    {"title": "2009 VW GOLF GTI 5DR"},
    {"mileage": 99000},        # +1000 miles
    {"price": 350000},         # 12.5% cheaper
    {"first_days_ago": -30},   # appeared 25 days after old's last sighting
    {"first_days_ago": 25},    # appeared before the old listing did
    {"url": "https://www.ebay.co.uk/itm/100000000001"},   # same URL
])
def test_not_a_relist(kw):
    old = hist()
    assert detect_relists([old], [_new(**kw)], relist_days=21) == {}


def test_relist_mileage_unknown_on_one_side_is_not_a_relist():
    old = hist(mileage=None)
    assert detect_relists([old], [_new()], relist_days=21) == {}
    assert detect_relists([old], [_new(mileage=None)], relist_days=21) == {old.url: _new().url}


def test_relist_earliest_match_wins():
    old = hist()
    later = _new(url="https://www.ebay.co.uk/itm/3", first_days_ago=1)
    earlier = _new(url="https://www.ebay.co.uk/itm/4", first_days_ago=4)
    assert detect_relists([old], [later, earlier], relist_days=21)[old.url] == earlier.url


def test_relist_within_window_edge():
    old = hist(last_days_ago=25)
    edge = _new(first_days_ago=4)   # exactly 21 days after old's last sighting
    assert detect_relists([old], [edge], relist_days=21) == {old.url: edge.url}


# ── find_absent ──────────────────────────────────────────────────────────

def _row(url, make, model, days_ago):
    return SimpleNamespace(url=url, make=make, model=model, seen_at=NOW - timedelta(days=days_ago))


def test_find_absent():
    rows = [
        _row("a", "Volkswagen", "Golf", 6),     # absent: Golf seen since
        _row("b", "volkswagen", "GOLF", 0),     # fresh (case-insensitive group)
        _row("c", "Ford", "Focus", 6),          # Focus never searched since → can't tell
        _row("d", "Volkswagen", "Golf", 2),     # not absent long enough
        _row("e", None, "Golf", 10),            # no make
        _row("f", "Ford", "Focus", 5.5),        # same search as c (< 1 day later)
    ]
    assert [r.url for r in find_absent(rows, NOW, absent_days=3)] == ["a"]


def test_find_absent_empty():
    assert find_absent([], NOW, absent_days=3) == []


# ── estimate_sale_price ──────────────────────────────────────────────────

def _obs(reason, sold=None, asking=None):
    return SoldObservation(title="t", url="u", source="x", end_reason=reason,
                           sold_price_pence=sold, last_asking_pence=asking)


def test_estimate_sale_price_rules():
    assert estimate_sale_price(_obs("sold", sold=350000)) == 350000
    assert estimate_sale_price(_obs("ended_probably_sold", asking=400000), delisted_to_sale_factor=0.95) == 380000
    assert estimate_sale_price(_obs("asking", asking=400000), ask_to_sale_factor=0.90) == 360000
    assert estimate_sale_price(_obs("ended_unsold", asking=400000)) is None
    assert estimate_sale_price(_obs("relisted", asking=400000)) is None
    assert estimate_sale_price(_obs("sold")) is None
    assert estimate_sale_price(_obs("asking", asking=0)) is None


def test_estimate_sale_price_uses_settings_and_rounds(monkeypatch):
    monkeypatch.setattr(settings, "delisted_to_sale_factor", 0.95)
    monkeypatch.setattr(settings, "ask_to_sale_factor", 0.90)
    assert estimate_sale_price(_obs("ended_probably_sold", asking=333333)) == 316666
    assert estimate_sale_price(_obs("asking", asking=333335)) == 300002
    assert isinstance(estimate_sale_price(_obs("asking", asking=333335)), int)


def test_sold_price_never_read_from_asking():
    assert estimate_sale_price(_obs("sold", asking=400000)) is None


# ── weighted_median ──────────────────────────────────────────────────────

def test_weighted_median():
    assert weighted_median([]) is None
    assert weighted_median([(5, 1.0)]) == 5
    assert weighted_median([(1, 1), (2, 1), (3, 1)]) == 2
    assert weighted_median([(1, 1), (2, 1), (3, 1), (4, 1)]) == 2      # round(2.5) banker's → 2
    assert weighted_median([(100, 1), (200, 1)]) == 150
    assert weighted_median([(100, 0.4), (200, 0.4), (300, 1.0)]) == 300
    assert weighted_median([(100, 1.0), (200, 0.4), (300, 0.4)]) == 100   # 1.0 of 1.8 crosses half
    assert weighted_median([(100, 0)]) is None


# ── pick_price_basis ─────────────────────────────────────────────────────

def test_basis_sold_when_enough_sales():
    pool = [_obs("sold", sold=p) for p in (300000, 310000, 320000, 330000, 340000)]
    pool += [_obs("asking", asking=900000)] * 10
    b = pick_price_basis(pool, min_sold=5)
    assert b.basis == "sold"
    assert b.value_pence == 320000
    assert len(b.items) == 5 and all(i.weight == 1.0 for i in b.items)
    assert (b.sold_count, b.asking_count) == (5, 10)


def test_basis_mixed_weights():
    pool = [_obs("sold", sold=300000), _obs("ended_probably_sold", asking=400000),
            _obs("asking", asking=500000), _obs("ended_unsold", asking=900000)]
    b = pick_price_basis(pool, min_sold=5, ask_to_sale_factor=0.9, delisted_to_sale_factor=0.95)
    assert b.basis == "mixed"
    assert sorted((i.estimate_pence, i.weight) for i in b.items) == [(300000, 1.0), (380000, 0.7), (450000, 0.4)]
    assert b.value_pence == 380000   # total 2.1, half 1.05: 300000 (1.0) then 380000 crosses
    assert (b.sold_count, b.probably_sold_count, b.asking_count) == (1, 1, 1)


def test_basis_asking_only():
    pool = [asking_observation("t", p, f"u{p}", "ebay") for p in (400000, 420000, 440000)]
    b = pick_price_basis(pool, ask_to_sale_factor=0.9)
    assert b.basis == "asking"
    assert b.value_pence == 378000


def test_basis_none():
    b = pick_price_basis([_obs("ended_unsold", asking=1), _obs("relisted", asking=2)])
    assert b.basis == "none" and b.value_pence is None and b.items == []


def test_basis_four_sold_is_mixed():
    pool = [_obs("sold", sold=300000)] * 4 + [_obs("asking", asking=500000)]
    assert pick_price_basis(pool, min_sold=5).basis == "mixed"


def test_basis_min_sold_from_settings(monkeypatch):
    monkeypatch.setattr(settings, "sold_basis_min_sold", 2)
    pool = [_obs("sold", sold=300000)] * 2 + [_obs("asking", asking=500000)]
    assert pick_price_basis(pool).basis == "sold"


# ── sync_record ──────────────────────────────────────────────────────────

def _record(**kw):
    base = dict(url="https://www.ebay.co.uk/itm/100000000001", source="ebay", item_id="100000000001",
                title="2009 VW GOLF GT", make="Volkswagen", model="Golf", year=2009, mileage=None,
                engine_cc=None, fuel=None, transmission=None, variant=None, performance=None,
                first_asking_pence=400000, last_asking_pence=400000, sold_price_pence=None, times_seen=1,
                price_drops=0, first_seen_at=NOW - timedelta(days=10), last_seen_at=NOW - timedelta(days=5),
                ended_at=None, end_reason=None, relisted_as_url=None, days_listed=None, confidence=None,
                verified_at=None, updated_at=NOW - timedelta(days=5))
    base.update(kw)
    return SimpleNamespace(**base)


def _comp_row(days_ago=0, price=390000, **kw):
    base = dict(url="https://www.ebay.co.uk/itm/100000000001", source="ebay", title="2009 VW GOLF GT",
                price_pence=price, make="Volkswagen", model="Golf", year=2009, mileage=98000, engine_cc=1968,
                fuel="diesel", transmission="manual", variant="GT", performance=False,
                first_seen_at=NOW - timedelta(days=10), seen_at=NOW - timedelta(days=days_ago))
    base.update(kw)
    return SimpleNamespace(**base)


def test_sync_record_counts_sighting_and_drop():
    rec = _record()
    assert sync_record(rec, _comp_row(), NOW) is True
    assert rec.times_seen == 2 and rec.price_drops == 1
    assert rec.last_asking_pence == 390000 and rec.first_asking_pence == 400000
    assert rec.mileage == 98000 and rec.engine_cc == 1968   # spec filled
    assert rec.last_seen_at == NOW


def test_sync_record_ignores_old_sighting():
    rec = _record()
    assert sync_record(rec, _comp_row(days_ago=6), NOW) is False
    assert rec.times_seen == 1


def test_sync_record_reopens_wrongly_ended():
    rec = _record(end_reason="ended_probably_sold", ended_at=NOW - timedelta(days=5), confidence=0.6)
    sync_record(rec, _comp_row(price=400000), NOW)
    assert rec.end_reason is None and rec.ended_at is None and rec.price_drops == 0


def test_new_record_from_comparable():
    rec = st.new_record_from_comparable(_comp_row(days_ago=1), NOW)
    assert rec.times_seen == 2          # seen_at after first_seen_at
    assert rec.item_id == "100000000001"
    assert rec.first_asking_pence == rec.last_asking_pence == 390000
    assert rec.end_reason is None and rec.sold_price_pence is None
    once = st.new_record_from_comparable(_comp_row(days_ago=10), NOW)
    assert once.times_seen == 1


# ── run_sold_tracker over a fake session ─────────────────────────────────

class _FakeSession:
    def __init__(self):
        self.added, self.committed, self.rolled_back = [], 0, 0

    def add(self, obj):
        self.added.append(obj)

    async def commit(self):
        self.committed += 1

    async def rollback(self):
        self.rolled_back += 1


def _golf(n, days_ago, *, first_days_ago=20, price=400000, title=None, mileage=None):
    return _comp_row(url=f"https://www.ebay.co.uk/itm/10000000000{n}", days_ago=days_ago, price=price,
                     title=title or f"2009 VW GOLF GT CAR {n}", mileage=mileage or 90000 + n * 1000,
                     first_seen_at=NOW - timedelta(days=first_days_ago))


@pytest.mark.asyncio
async def test_run_sold_tracker_end_to_end(monkeypatch):
    monkeypatch.setattr(settings, "ebay_insights_enabled", False)
    monkeypatch.setattr(settings, "sold_tracker_verify_enabled", False)
    monkeypatch.setattr(settings, "sold_tracker_absent_days", 3)
    gone = _golf(1, 6)                                            # seen twice, vanished
    relisted_old = _golf(2, 8, title="2009 VW GOLF GT TDI BLUE", mileage=101000)
    relisted_new = _comp_row(url="https://www.ebay.co.uk/itm/200000000009", days_ago=0, price=395000,
                             title="2009 VW Golf GT TDI Blue REDUCED", mileage=101200,
                             first_seen_at=NOW - timedelta(days=4))
    once = _golf(3, 7, first_days_ago=7)                          # one sighting only
    fresh = _golf(4, 0)
    rows = [gone, relisted_old, relisted_new, once, fresh]

    async def load_rows(session, since):
        return rows

    async def load_records(session, urls):
        return {}

    monkeypatch.setattr(st, "_load_comparable_rows", load_rows)
    monkeypatch.setattr(st, "_load_records", load_records)
    session = _FakeSession()
    stats = await st.run_sold_tracker(session, now=NOW)

    by_url = {r.url: r for r in session.added}
    assert stats["new"] == 5 and stats["absent"] == 3
    assert by_url[gone.url].end_reason == "ended_probably_sold"
    assert by_url[relisted_old.url].end_reason == "relisted"
    assert by_url[relisted_old.url].relisted_as_url == relisted_new.url
    assert by_url[once.url].end_reason == "ended_unsold"
    assert by_url[fresh.url].end_reason is None
    assert by_url[relisted_new.url].end_reason is None
    assert session.committed == 1
    assert "error" not in stats


@pytest.mark.asyncio
async def test_run_sold_tracker_insights_and_verify_in_stub_mode(monkeypatch):
    monkeypatch.setattr(settings, "ebay_stub", True)
    monkeypatch.setattr(settings, "ebay_insights_enabled", True)
    monkeypatch.setattr(settings, "sold_tracker_verify_enabled", True)
    monkeypatch.setattr(settings, "sold_tracker_absent_days", 3)
    # stub getItem: even last digit → ended, odd → live
    ended = _golf(2, 6)
    live = _golf(3, 6)
    fresh = _golf(5, 0)
    sold_already = _comp_row(url="https://www.ebay.co.uk/itm/990000000001", days_ago=0, title="tracked then sold",
                             first_seen_at=NOW - timedelta(days=9))

    async def load_rows(session, since):
        return [ended, live, fresh, sold_already]

    async def load_records(session, urls):
        return {}

    monkeypatch.setattr(st, "_load_comparable_rows", load_rows)
    monkeypatch.setattr(st, "_load_records", load_records)
    session = _FakeSession()
    stats = await st.run_sold_tracker(session, now=NOW)
    by_url = {r.url: r for r in session.added}

    assert by_url[ended.url].end_reason == "ended_probably_sold"
    assert by_url[ended.url].confidence == 0.7            # +0.1 eBay confirms ended
    assert by_url[ended.url].verified_at == NOW
    assert by_url[live.url].end_reason is None             # still live on eBay
    assert stats["still_live"] == 1 and stats["verified"] == 2
    # stub Insights sale 990000000001 matches the tracked listing → sold at the sold price
    assert by_url[sold_already.url].end_reason == "sold"
    assert by_url[sold_already.url].sold_price_pence == 345000
    insights_rows = [r for r in session.added if r.source == "ebay_insights"]
    assert insights_rows and all(r.end_reason == "sold" and r.sold_price_pence > 0 for r in insights_rows)
    assert all(r.ended_at is not None for r in insights_rows)
    assert stats["insights_sales"] >= 7


@pytest.mark.asyncio
async def test_run_sold_tracker_never_raises(monkeypatch):
    async def boom(session, since):
        raise RuntimeError("db down")

    monkeypatch.setattr(st, "_load_comparable_rows", boom)
    session = _FakeSession()
    stats = await st.run_sold_tracker(session, now=NOW)
    assert stats["error"] == 1 and session.rolled_back == 1 and session.committed == 0


def test_observation_from_record_round_trip():
    rec = _record(end_reason="ended_probably_sold", last_asking_pence=400000, confidence=0.6,
                  ended_at=NOW - timedelta(days=2))
    obs = st.observation_from_record(rec)
    assert obs.end_reason == "ended_probably_sold" and obs.sold_at == NOW - timedelta(days=2)
    assert estimate_sale_price(obs, delisted_to_sale_factor=0.95) == 380000
    assert st.observation_from_record(_record()).end_reason == "asking"
