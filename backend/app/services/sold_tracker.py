"""
sold_tracker.py — Flipper's sold-price index.

Every comparable Flipper sees is a live ASKING price (eBay Browse, LinkUp). This
module turns them, plus eBay Marketplace Insights sales, into SOLD evidence:

1. Real sales — adapters/ebay/insights.py (gated by settings.ebay_insights_enabled):
   end_reason "sold", the sold price is the price.
2. Delisting tracker — comparable_listings rows are synced into sold_observations
   (first/last asking price, sightings, price drops). A row unseen for
   settings.sold_tracker_absent_days while its make+model was searched since has
   ended; classify_disappearance() decides whether it probably sold.
3. Sale-price estimates — estimate_sale_price() and pick_price_basis() turn a pool
   of observations into one price basis (sold > probably sold > asking).

Pure functions (no DB, unit-tested): normalise_title, classify_disappearance,
detect_relists, find_absent, estimate_sale_price, weighted_median, pick_price_basis.
Async entry points: run_sold_tracker(session) (scheduled job) and
load_observations(session, make, model) (read the index for a valuation).

Disappearance heuristics (classify_disappearance), first match wins:
- eBay says it sold (Insights item id match)               → "sold"            (1.0)
- the same car reappeared under a new URL (detect_relists) → "relisted"        (0.9)
- getItem says it is still live                            → not ended (None)
- unseen for less than absent_days                         → not ended (None)
- it ran to its scheduled end (when known)                 → "ended_unsold"    (0.6)
- seen fewer than 2 times (one sighting proves nothing)    → "ended_unsold"    (0.3)
- asking price cut more than 15% from its first price      → "ended_unsold"    (0.5)
- otherwise                                                → "ended_probably_sold"
  confidence 0.6, +0.1 seen ≥ 4 times, +0.1 eBay confirms it ended, −0.1 any price
  cut over 5%, −0.1 listed under a day; clamped to 0.3–0.85.
"ended_unsold" and "relisted" are never used as sale prices.
"""

import logging
import re
import uuid
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from app.adapters.ebay.insights import (
    ItemStatus,
    SoldObservation,
    fetch_item_status,
    fetch_sold_observations,
    item_id_from_url,
    legacy_item_id,
)
from config import settings

logger = logging.getLogger(__name__)

END_SOLD = "sold"
END_PROBABLY_SOLD = "ended_probably_sold"
END_UNSOLD = "ended_unsold"
END_RELISTED = "relisted"
ASKING = "asking"          # a live listing: an asking price, nothing ended

SOURCE_INSIGHTS = "ebay_insights"

MIN_TIMES_SEEN = 2            # one sighting can't tell a sale from a mistake
MAX_PRICE_CUT = 0.15          # cut deeper than this → seller was struggling, final price unreliable
SMALL_PRICE_CUT = 0.05        # a cut above this lowers confidence
RELIST_MILEAGE_TOLERANCE = 500
RELIST_PRICE_TOLERANCE = 0.10
TERM_END_SLACK = timedelta(hours=12)

BASIS_WEIGHTS = {END_SOLD: 1.0, END_PROBABLY_SOLD: 0.7, ASKING: 0.4}

# Words sellers add or drop when relisting the same car — ignored when comparing titles.
_TITLE_NOISE = [
    "REDUCED", "PRICE REDUCED", "NEW PRICE", "PRICE DROP", "QUICK SALE", "MUST GO", "BARGAIN",
    "NO RESERVE", "RELISTED", "RE LISTED", "ULEZ", "ULEZ COMPLIANT", "ULEZ FREE", "FSH", "FULL SERVICE HISTORY",
    "HPI CLEAR", "HPI", "LONG MOT", "MOT", "PX", "PX WELCOME", "SWAP", "SWAPS", "OFFERS", "OVNO", "ONO",
    "SPARES OR REPAIR", "SPARES REPAIR", "SPARES", "REPAIR", "NON RUNNER", "WOW", "LOOK",
]
_NOISE_RE = re.compile(r"\b(" + "|".join(sorted((re.escape(w) for w in _TITLE_NOISE), key=len, reverse=True))
                       + r")\b")
_NON_ALNUM_RE = re.compile(r"[^A-Z0-9]+")
_SPACES_RE = re.compile(r"\s+")


def normalise_title(title: str) -> str:
    """Upper-case, punctuation → spaces, relisting noise words removed, spaces collapsed."""
    text = _NON_ALNUM_RE.sub(" ", (title or "").upper())
    text = _NOISE_RE.sub(" ", text)
    return _SPACES_RE.sub(" ", text).strip()


@dataclass
class ListingHistory:
    """What Flipper knows about one tracked listing, for classification and relist detection."""
    url: str
    title: str
    first_seen_at: datetime
    last_seen_at: datetime
    times_seen: int = 1
    first_asking_pence: int | None = None
    last_asking_pence: int | None = None
    price_drops: int = 0
    mileage: int | None = None
    make: str | None = None
    model: str | None = None
    scheduled_end_at: datetime | None = None


@dataclass
class Classification:
    """classify_disappearance() result."""
    end_reason: str
    confidence: float
    ended_at: datetime
    days_listed: int
    relisted_as_url: str | None = None


def _price_cut(history: ListingHistory) -> float:
    """Fractional cut from first to last asking price (0 when unknown or raised)."""
    first, last = history.first_asking_pence, history.last_asking_pence
    if not first or not last or last >= first:
        return 0.0
    return (first - last) / first


def classify_disappearance(
    history: ListingHistory,
    now: datetime,
    *,
    absent_days: int | None = None,
    relisted_as_url: str | None = None,
    sold_confirmed: bool = False,
    status: ItemStatus | None = None,
) -> Classification | None:
    """
    Why a tracked listing is no longer seen (see the module docstring for the rules).
    None when it has not ended (still live per eBay, or not absent long enough).
    ended_at is eBay's end date when known, else the last sighting (the true end lies
    between the last sighting and the first search that missed it).
    """
    absent_days = settings.sold_tracker_absent_days if absent_days is None else absent_days
    ended_at = (status.ended_at if status and status.ended_at else None) or history.last_seen_at
    days_listed = max(0, (ended_at - history.first_seen_at).days)

    def result(reason: str, confidence: float) -> Classification:
        return Classification(reason, round(confidence, 2), ended_at, days_listed,
                              relisted_as_url if reason == END_RELISTED else None)

    if sold_confirmed:
        return result(END_SOLD, 1.0)
    if relisted_as_url:
        return result(END_RELISTED, 0.9)
    if status is not None and status.state == "live":
        return None
    if now - history.last_seen_at < timedelta(days=absent_days):
        return None
    if history.scheduled_end_at is not None and ended_at >= history.scheduled_end_at - TERM_END_SLACK:
        return result(END_UNSOLD, 0.6)
    if history.times_seen < MIN_TIMES_SEEN:
        return result(END_UNSOLD, 0.3)
    cut = _price_cut(history)
    if cut > MAX_PRICE_CUT:
        return result(END_UNSOLD, 0.5)

    confidence = 0.6
    if history.times_seen >= 4:
        confidence += 0.1
    if status is not None and status.state == "ended":
        confidence += 0.1
    if cut > SMALL_PRICE_CUT:
        confidence -= 0.1
    if history.last_seen_at - history.first_seen_at < timedelta(days=1):
        confidence -= 0.1
    return result(END_PROBABLY_SOLD, min(0.85, max(0.3, confidence)))


def _is_relist_of(old: ListingHistory, new: ListingHistory, relist_days: int) -> bool:
    """new is old put back up: same normalised title, mileage ±500, price ±10%, within relist_days."""
    if new.url == old.url:
        return False
    if normalise_title(old.title) != normalise_title(new.title) or not normalise_title(old.title):
        return False
    if (old.mileage is None) != (new.mileage is None):
        return False
    if old.mileage is not None and abs(old.mileage - new.mileage) > RELIST_MILEAGE_TOLERANCE:
        return False
    old_price, new_price = old.last_asking_pence, new.first_asking_pence or new.last_asking_pence
    if not old_price or not new_price or abs(new_price - old_price) > RELIST_PRICE_TOLERANCE * old_price:
        return False
    return old.first_seen_at < new.first_seen_at <= old.last_seen_at + timedelta(days=relist_days)


def detect_relists(
    disappeared: list[ListingHistory],
    others: list[ListingHistory],
    relist_days: int | None = None,
) -> dict[str, str]:
    """
    {disappeared url → new url} for each disappeared listing that came back under a
    new URL (_is_relist_of). The earliest-appearing match wins. A relisted car did
    not sell — its new listing carries on being tracked.
    """
    relist_days = settings.sold_tracker_relist_days if relist_days is None else relist_days
    relists: dict[str, str] = {}
    for old in disappeared:
        matches = [new for new in others if _is_relist_of(old, new, relist_days)]
        if matches:
            relists[old.url] = min(matches, key=lambda h: h.first_seen_at).url
    return relists


def find_absent(rows: list, now: datetime, absent_days: int | None = None) -> list:
    """
    Rows (anything with make, model, seen_at) that have probably left the market:
    unseen for absent_days AND their make+model (case-insensitive) was seen at least a
    day after their last sighting — i.e. a later search for the model would have
    returned them. Rows with no make or model are never absent (we can't tell).
    """
    absent_days = settings.sold_tracker_absent_days if absent_days is None else absent_days
    latest: dict[tuple[str, str], datetime] = {}
    for r in rows:
        if not r.make or not r.model:
            continue
        key = (r.make.lower(), r.model.lower())
        if key not in latest or r.seen_at > latest[key]:
            latest[key] = r.seen_at
    cutoff = now - timedelta(days=absent_days)
    absent = []
    for r in rows:
        if not r.make or not r.model or r.seen_at > cutoff:
            continue
        if latest[(r.make.lower(), r.model.lower())] - r.seen_at >= timedelta(days=1):
            absent.append(r)
    return absent


def estimate_sale_price(
    observation: SoldObservation,
    *,
    ask_to_sale_factor: float | None = None,
    delisted_to_sale_factor: float | None = None,
) -> int | None:
    """
    Expected sale price in pence: sold → the sold price; ended_probably_sold → last
    asking × delisted_to_sale_factor (0.95); asking → asking × ask_to_sale_factor
    (0.90). None for ended_unsold / relisted / missing prices (never a sale price).
    """
    ask = settings.ask_to_sale_factor if ask_to_sale_factor is None else ask_to_sale_factor
    delisted = settings.delisted_to_sale_factor if delisted_to_sale_factor is None else delisted_to_sale_factor
    reason = observation.end_reason
    if reason == END_SOLD:
        return observation.sold_price_pence if observation.sold_price_pence and observation.sold_price_pence > 0 else None
    price = observation.last_asking_pence
    if not price or price <= 0:
        return None
    if reason == END_PROBABLY_SOLD:
        return round(price * delisted)
    if reason == ASKING:
        return round(price * ask)
    return None


def weighted_median(values: list[tuple[int, float]]) -> int | None:
    """Weighted median of (value, weight) pairs; equal weights give the ordinary median. Pence, rounded."""
    pairs = sorted((v, w) for v, w in values if w > 0)
    if not pairs:
        return None
    half = sum(w for _, w in pairs) / 2
    cumulative = 0.0
    for i, (value, weight) in enumerate(pairs):
        cumulative += weight
        if abs(cumulative - half) < 1e-9 and i + 1 < len(pairs):
            return round((value + pairs[i + 1][0]) / 2)
        if cumulative > half:
            return value
    return pairs[-1][0]


@dataclass
class WeightedPrice:
    observation: SoldObservation
    estimate_pence: int
    weight: float


@dataclass
class PriceBasis:
    """
    The price basis for a pool of (already matched, cleaned) observations.
    basis: "sold" (≥ min_sold real sales — only those used), "mixed" (sold and/or
    probably-sold with asking, weighted), "asking" (asking prices only) or "none".
    """
    basis: str
    value_pence: int | None
    items: list[WeightedPrice] = field(default_factory=list)
    sold_count: int = 0
    probably_sold_count: int = 0
    asking_count: int = 0


def pick_price_basis(
    observations: list[SoldObservation],
    *,
    min_sold: int | None = None,
    ask_to_sale_factor: float | None = None,
    delisted_to_sale_factor: float | None = None,
) -> PriceBasis:
    """
    Which prices value this pool: with ≥ min_sold (5) real sales, the sales alone;
    otherwise every usable observation weighted sold 1.0, probably sold 0.7, asking
    0.4. value_pence is the weighted median of the sale-price estimates.
    """
    min_sold = settings.sold_basis_min_sold if min_sold is None else min_sold
    usable: list[WeightedPrice] = []
    for obs in observations:
        estimate = estimate_sale_price(obs, ask_to_sale_factor=ask_to_sale_factor,
                                       delisted_to_sale_factor=delisted_to_sale_factor)
        if estimate is None or obs.end_reason not in BASIS_WEIGHTS:
            continue
        usable.append(WeightedPrice(obs, estimate, BASIS_WEIGHTS[obs.end_reason]))
    counts = {reason: sum(1 for u in usable if u.observation.end_reason == reason) for reason in BASIS_WEIGHTS}
    kw = dict(sold_count=counts[END_SOLD], probably_sold_count=counts[END_PROBABLY_SOLD],
              asking_count=counts[ASKING])
    if not usable:
        return PriceBasis("none", None, [], **kw)
    if counts[END_SOLD] >= min_sold:
        items = [u for u in usable if u.observation.end_reason == END_SOLD]
        basis = "sold"
    else:
        items = usable
        basis = "mixed" if counts[END_SOLD] or counts[END_PROBABLY_SOLD] else "asking"
    return PriceBasis(basis, weighted_median([(u.estimate_pence, u.weight) for u in items]), items, **kw)


def asking_observation(title: str, price_pence: int, url: str, source: str, **spec) -> SoldObservation:
    """A live comparable (asking price) as a SoldObservation, to pool with sold evidence."""
    return SoldObservation(title=title, url=url, source=source, end_reason=ASKING,
                           last_asking_pence=price_pence, confidence=0.4, **spec)


def observation_from_record(record) -> SoldObservation:
    """A sold_observations row → SoldObservation."""
    return SoldObservation(
        title=record.title, url=record.url, source=record.source, end_reason=record.end_reason or ASKING,
        sold_price_pence=record.sold_price_pence, last_asking_pence=record.last_asking_pence,
        sold_at=record.ended_at, item_id=record.item_id or "", make=record.make, model=record.model,
        year=record.year, mileage=record.mileage, engine_cc=record.engine_cc, fuel=record.fuel,
        transmission=record.transmission, variant=record.variant, performance=record.performance,
        confidence=record.confidence if record.confidence is not None else 1.0,
    )


def history_from_record(record) -> ListingHistory:
    """A sold_observations row → ListingHistory."""
    return ListingHistory(
        url=record.url, title=record.title, first_seen_at=record.first_seen_at,
        last_seen_at=record.last_seen_at, times_seen=record.times_seen or 1,
        first_asking_pence=record.first_asking_pence, last_asking_pence=record.last_asking_pence,
        price_drops=record.price_drops or 0, mileage=record.mileage, make=record.make, model=record.model,
    )


_SPEC_FIELDS = ("year", "mileage", "make", "model", "engine_cc", "fuel", "transmission", "variant", "performance")


def new_record_from_comparable(row, now: datetime):
    """A sold_observations row for a comparable_listings row seen for the first time by the tracker."""
    from app.models.sold_observation import SoldObservationRecord
    seen_twice = row.seen_at - row.first_seen_at >= timedelta(minutes=1)
    return SoldObservationRecord(
        id=uuid.uuid4(), url=row.url, source=row.source, item_id=item_id_from_url(row.url), title=row.title,
        **{f: getattr(row, f, None) for f in _SPEC_FIELDS},
        first_asking_pence=row.price_pence, last_asking_pence=row.price_pence, sold_price_pence=None,
        times_seen=2 if seen_twice else 1, price_drops=0, first_seen_at=row.first_seen_at,
        last_seen_at=row.seen_at, ended_at=None, end_reason=None, relisted_as_url=None, days_listed=None,
        confidence=None, verified_at=None, updated_at=now,
    )


def sync_record(record, row, now: datetime) -> bool:
    """
    Fold a newer comparable_listings sighting into an existing record: one more
    sighting, a price drop counted, spec filled where missing; a record that had
    "ended" but was seen again under the same URL is reopened. True if changed.
    """
    if row.seen_at <= record.last_seen_at:
        return False
    if record.end_reason in (END_PROBABLY_SOLD, END_UNSOLD, END_RELISTED) and record.source != SOURCE_INSIGHTS:
        record.end_reason = None
        record.ended_at = None
        record.days_listed = None
        record.confidence = None
        record.relisted_as_url = None
    record.times_seen = (record.times_seen or 1) + 1
    if record.last_asking_pence and row.price_pence < record.last_asking_pence:
        record.price_drops = (record.price_drops or 0) + 1
    record.last_asking_pence = row.price_pence
    if record.first_asking_pence is None:
        record.first_asking_pence = row.price_pence
    record.last_seen_at = row.seen_at
    record.title = row.title
    for f in _SPEC_FIELDS:
        if getattr(record, f, None) is None and getattr(row, f, None) is not None:
            setattr(record, f, getattr(row, f))
    record.updated_at = now
    return True


def _apply(record, c: Classification, now: datetime) -> None:
    record.end_reason = c.end_reason
    record.ended_at = c.ended_at
    record.days_listed = c.days_listed
    record.confidence = c.confidence
    record.relisted_as_url = c.relisted_as_url
    record.updated_at = now


async def _load_comparable_rows(session, since: datetime) -> list:
    """comparable_listings rows seen since `since`."""
    from sqlalchemy import select
    from app.models.comparable_listing import ComparableListing
    return list((await session.execute(
        select(ComparableListing).where(ComparableListing.seen_at >= since)
    )).scalars().all())


async def _load_records(session, urls: list[str]) -> dict:
    """sold_observations rows by URL."""
    from sqlalchemy import select
    from app.models.sold_observation import SoldObservationRecord
    records: dict = {}
    for i in range(0, len(urls), 500):
        chunk = urls[i:i + 500]
        for rec in (await session.execute(
            select(SoldObservationRecord).where(SoldObservationRecord.url.in_(chunk))
        )).scalars().all():
            records[rec.url] = rec
    return records


def _new_insights_record(obs: SoldObservation, now: datetime):
    from app.models.sold_observation import SoldObservationRecord
    when = obs.sold_at or now
    return SoldObservationRecord(
        id=uuid.uuid4(), url=obs.url, source=SOURCE_INSIGHTS, item_id=obs.item_id or None, title=obs.title,
        **{f: getattr(obs, f) for f in _SPEC_FIELDS},
        first_asking_pence=None, last_asking_pence=None, sold_price_pence=obs.sold_price_pence,
        times_seen=1, price_drops=0, first_seen_at=when, last_seen_at=when, ended_at=when,
        end_reason=END_SOLD, relisted_as_url=None, days_listed=None, confidence=1.0,
        verified_at=None, updated_at=now,
    )


async def run_sold_tracker(session, now: datetime | None = None) -> dict:
    """
    One sold-tracker pass (schedule daily). Never raises; returns counts.

    1. Sync comparable_listings (seen within sold_tracker_lookback_days) into
       sold_observations.
    2. If ebay_insights_enabled: real sales for recently searched make/models
       (≤ ebay_insights_max_models_per_run calls) are upserted as "sold"; a tracked
       listing whose eBay item id sold is marked "sold" at its sold price.
    3. Open listings absent per find_absent() are checked for relists, optionally
       verified with getItem (sold_tracker_verify_enabled, ≤ sold_tracker_verify_max),
       classified and stored. Commits once at the end.
    """
    now = now or datetime.utcnow()
    stats = defaultdict(int)
    try:
        rows = await _load_comparable_rows(session, now - timedelta(days=settings.sold_tracker_lookback_days))
        records = await _load_records(session, [r.url for r in rows])

        for row in rows:
            rec = records.get(row.url)
            if rec is None:
                rec = new_record_from_comparable(row, now)
                session.add(rec)
                records[row.url] = rec
                stats["new"] += 1
            elif sync_record(rec, row, now):
                stats["synced"] += 1

        sold_by_item: dict[str, SoldObservation] = {}
        if settings.ebay_insights_enabled:
            await _record_insights(session, rows, records, sold_by_item, now, stats)

        absent = [r for r in find_absent(rows, now)
                  if records[r.url].end_reason is None and records[r.url].source != SOURCE_INSIGHTS]
        stats["absent"] = len(absent)
        histories = {url: history_from_record(rec) for url, rec in records.items()
                     if rec.source != SOURCE_INSIGHTS}
        by_model: dict[tuple, list[ListingHistory]] = defaultdict(list)
        for h in histories.values():
            by_model[((h.make or "").lower(), (h.model or "").lower())].append(h)
        disappeared = [histories[r.url] for r in absent]
        relists: dict[str, str] = {}
        for h in disappeared:
            relists.update(detect_relists([h], by_model[((h.make or "").lower(), (h.model or "").lower())]))

        verified = 0
        for row in absent:
            rec = records[row.url]
            item_id = legacy_item_id(rec.item_id or "") or None
            sold = sold_by_item.get(item_id) if item_id else None
            status = None
            if (sold is None and row.url not in relists and item_id and settings.sold_tracker_verify_enabled
                    and verified < settings.sold_tracker_verify_max
                    and (rec.verified_at is None
                         or now - rec.verified_at >= timedelta(days=settings.sold_tracker_absent_days))):
                status = await fetch_item_status(item_id, now)
                rec.verified_at = now
                verified += 1
            c = classify_disappearance(histories[row.url], now, relisted_as_url=relists.get(row.url),
                                       sold_confirmed=sold is not None, status=status)
            if c is None:
                stats["still_live"] += 1
                continue
            if sold is not None:
                rec.sold_price_pence = sold.sold_price_pence
                c.ended_at = sold.sold_at or c.ended_at
            _apply(rec, c, now)
            stats[c.end_reason] += 1
        stats["verified"] = verified

        await session.commit()
        logger.info("[SOLD TRACKER] %s", dict(stats))
        return dict(stats)
    except Exception:
        logger.error("[SOLD TRACKER] run failed", exc_info=True)
        try:
            await session.rollback()
        except Exception:
            logger.error("[SOLD TRACKER] rollback failed", exc_info=True)
        stats["error"] = 1
        return dict(stats)


async def _record_insights(session, rows: list, records: dict, sold_by_item: dict,
                           now: datetime, stats: dict) -> None:
    """Fetch Insights sales for recently searched make/models and upsert them into records."""
    recent: dict[tuple[str, str], tuple[str, str]] = {}
    cutoff = now - timedelta(days=settings.sold_tracker_absent_days)
    for r in sorted(rows, key=lambda r: r.seen_at, reverse=True):
        if r.make and r.model and r.seen_at >= cutoff:
            recent.setdefault((r.make.lower(), r.model.lower()), (r.make, r.model))
    sales: list[SoldObservation] = []
    for make, model in list(recent.values())[:settings.ebay_insights_max_models_per_run]:
        sales.extend(await fetch_sold_observations(make, model))
    missing = [s.url for s in sales if s.url not in records]
    records.update(await _load_records(session, missing) if missing else {})
    for sale in sales:
        legacy = legacy_item_id(sale.item_id) or item_id_from_url(sale.url)
        if legacy:
            sold_by_item[legacy] = sale
        rec = records.get(sale.url)
        if rec is None:
            rec = _new_insights_record(sale, now)
            session.add(rec)
            records[sale.url] = rec
            stats["insights_new"] += 1
        elif rec.end_reason != END_SOLD:
            rec.end_reason = END_SOLD
            rec.sold_price_pence = sale.sold_price_pence
            rec.ended_at = sale.sold_at or rec.ended_at
            rec.confidence = 1.0
            rec.updated_at = now
    # A tracked listing that sold may not be absent yet (searched before it sold): mark it now.
    for rec in records.values():
        if rec.source == SOURCE_INSIGHTS or rec.end_reason == END_SOLD:
            continue
        sale = sold_by_item.get(legacy_item_id(rec.item_id or ""))
        if sale is not None:
            rec.end_reason = END_SOLD
            rec.sold_price_pence = sale.sold_price_pence
            rec.ended_at = sale.sold_at or rec.last_seen_at
            rec.days_listed = max(0, (rec.ended_at - rec.first_seen_at).days)
            rec.confidence = 1.0
            rec.updated_at = now
            stats["sold"] += 1
    stats["insights_sales"] += len(sales)


async def load_observations(session, make: str, model: str, since_days: int = 180) -> list[SoldObservation]:
    """
    Sold evidence for make/model (case-insensitive) that ended within since_days:
    "sold" and "ended_probably_sold" rows as SoldObservations. [] on failure.
    Callers still match spec/year/mileage (services/comparables.py, vehicle identity)
    before pick_price_basis().
    """
    from sqlalchemy import func, select
    from app.models.sold_observation import SoldObservationRecord
    since = datetime.utcnow() - timedelta(days=since_days)
    try:
        async with session.begin_nested():
            rows = (await session.execute(
                select(SoldObservationRecord).where(
                    func.lower(SoldObservationRecord.make) == (make or "").lower(),
                    func.lower(SoldObservationRecord.model) == (model or "").lower(),
                    SoldObservationRecord.end_reason.in_([END_SOLD, END_PROBABLY_SOLD]),
                    SoldObservationRecord.ended_at >= since,
                )
            )).scalars().all()
    except Exception:
        logger.error("[SOLD TRACKER] load_observations failed for %s %s", make, model, exc_info=True)
        return []
    return [observation_from_record(r) for r in rows]
