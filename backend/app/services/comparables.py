"""
comparables.py

Turns raw comparable listings (eBay Browse results, LinkUp search results) into
one honest market value. Every computation lives here, as pure functions: the
external APIs only supply raw listings.

Pipeline:  raw results → Comparable → clean_comparables() → combine_valuation()

These are ASKING prices of cars currently for sale, not sold prices. The valuation
converts them to an expected sale price with settings.ask_to_sale_factor.
"""
import re
from dataclasses import asdict, dataclass
from statistics import median
from urllib.parse import urlparse

# Titles that mean the comparable is not a roadworthy car (whole-word, lowercased)
NOT_ROADWORTHY = [
    "spares", "repair", "repairs", "non runner", "non-runner", "not running", "project",
    "breaking", "salvage", "cat s", "cat n", "cat c", "cat d", "cat b", "write off",
    "written off", "engine fault", "gearbox fault", "needs work", "no mot", "damaged",
    "flood", "fire",
]
_NOT_ROADWORTHY_RE = re.compile(r"\b(" + "|".join(re.escape(t) for t in NOT_ROADWORTHY) + r")\b")

OUTLIER_LOW = 0.4
OUTLIER_HIGH = 2.5
MILEAGE_TOLERANCE = 0.4
DISAGREEMENT = 0.30

SOURCE_LABELS = {
    "ebay.co.uk": "eBay", "ebay.com": "eBay", "autotrader.co.uk": "AutoTrader",
    "gumtree.com": "Gumtree", "motors.co.uk": "Motors.co.uk", "cargurus.co.uk": "CarGurus",
    "pistonheads.com": "PistonHeads", "carwow.co.uk": "Carwow",
}

IGNORED_LABELS = {
    "self": "was this car",
    "not_roadworthy": "spares, repair or damaged",
    "mismatch": "a different year or mileage",
    "outlier": "an unusual price",
    "duplicate": "listed twice",
}

_PRICE_RE = re.compile(r"£\s?(\d{1,3}(?:,\d{3})+|\d{3,6})(?!\d)")
_MILEAGE_RE = re.compile(r"(\d{1,3}(?:,\d{3})+|\d{4,6})\s?(?:miles|mi)\b", re.IGNORECASE)
_YEAR_RE = re.compile(r"\b(19[89]\d|20\d{2})\b")


@dataclass
class Comparable:
    """One comparable car for sale."""
    title: str
    price_pence: int
    url: str
    source: str            # domain, e.g. "autotrader.co.uk"
    year: int | None = None
    mileage: int | None = None

    def as_dict(self) -> dict:
        d = asdict(self)
        d["source_label"] = source_label(self.source)
        return d


def is_roadworthy_title(title: str) -> bool:
    return not _NOT_ROADWORTHY_RE.search((title or "").lower())


def domain_of(url: str) -> str:
    host = (urlparse(url).hostname or "").lower()
    return host[4:] if host.startswith("www.") else host


def source_label(domain: str) -> str:
    for known, label in SOURCE_LABELS.items():
        if domain == known or domain.endswith("." + known):
            return label
    return domain or "web"


def item_number(external_id: str | None) -> str | None:
    """eBay ids look like 'v1|336925176163|0'; the middle part appears in item URLs."""
    if not external_id:
        return None
    parts = external_id.split("|")
    return parts[1] if len(parts) >= 2 else external_id


def parse_linkup_results(results: list[dict], model: str) -> list[Comparable]:
    """
    One Comparable per raw LinkUp search result, only when it names the model and
    carries exactly one price. Results with no price or several distinct prices
    (list pages, finance quotes) are skipped. Year and mileage read when present.
    """
    model_l = (model or "").lower().split()[0] if model else ""
    out: list[Comparable] = []
    for r in results:
        name = (r.get("name") or r.get("title") or "").strip()
        text = f"{name} {r.get('content') or ''}"
        url = r.get("url") or ""
        if not url or (model_l and model_l not in text.lower()):
            continue
        prices = {int(p.replace(",", "")) for p in _PRICE_RE.findall(text)}
        prices = {p for p in prices if 300 <= p <= 100_000}
        if len(prices) != 1:
            continue
        year_m = _YEAR_RE.search(text)
        miles = [int(m.replace(",", "")) for m in _MILEAGE_RE.findall(text)]
        miles = [m for m in miles if 0 < m < 500_000]
        out.append(Comparable(
            title=name[:200] or url,
            price_pence=prices.pop() * 100,
            url=url,
            source=domain_of(url),
            year=int(year_m.group(1)) if year_m else None,
            mileage=miles[0] if len(miles) == 1 else None,
        ))
    return out


def clean_comparables(
    comps: list[Comparable],
    *,
    self_item_number: str | None,
    self_url: str | None,
    year: int | None,
    mileage: int | None,
) -> tuple[list[Comparable], dict[str, int]]:
    """
    Keep only roadworthy, comparable cars. Returns (used, ignored counts by reason).
    Order: self → not roadworthy → year/mileage mismatch → duplicate URL → price outlier.
    """
    ignored = {k: 0 for k in IGNORED_LABELS}
    kept: list[Comparable] = []
    seen: set[str] = set()
    for c in comps:
        if (self_url and c.url.split("?")[0] == self_url.split("?")[0]) or \
                (self_item_number and self_item_number in c.url):
            ignored["self"] += 1
            continue
        if _NOT_ROADWORTHY_RE.search(c.title.lower()):
            ignored["not_roadworthy"] += 1
            continue
        if year and c.year and abs(c.year - year) > 1:
            ignored["mismatch"] += 1
            continue
        if mileage and c.mileage and abs(c.mileage - mileage) > MILEAGE_TOLERANCE * mileage:
            ignored["mismatch"] += 1
            continue
        key = c.url.split("?")[0]
        if key in seen:
            ignored["duplicate"] += 1
            continue
        seen.add(key)
        kept.append(c)

    if kept:
        mid = median(c.price_pence for c in kept)
        used = [c for c in kept if OUTLIER_LOW * mid <= c.price_pence <= OUTLIER_HIGH * mid]
        ignored["outlier"] = len(kept) - len(used)
    else:
        used = []
    return used, {k: v for k, v in ignored.items() if v}


def _confidence(n: int) -> str:
    return "high" if n >= 8 else "medium" if n >= 3 else "low"


def _downgrade(conf: str) -> str:
    return {"high": "medium", "medium": "low"}.get(conf, "low")


def combine_valuation(
    ebay: list[Comparable],
    linkup: list[Comparable],
    ignored: dict[str, int],
    factor: float,
) -> dict:
    """
    One market value from cleaned comparables of both sources.
    Median asking price of the pool × factor = expected sale price.
    Confidence from pool size, one level lower when eBay and LinkUp (each ≥ 3)
    disagree by more than 30%. Returns the value fields plus the evidence snapshot.
    """
    pool: list[Comparable] = []
    seen: set[str] = set()
    for c in ebay + linkup:
        key = c.url.split("?")[0]
        if key not in seen:
            seen.add(key)
            pool.append(c)

    if not pool:
        return {
            "median_value_pence": 0, "low_value_pence": 0, "high_value_pence": 0,
            "confidence": "low", "comp_count": 0, "source": "none", "disagree": False,
            "evidence": {"used": [], "ignored": _ignored_text(ignored), "median_asking_pence": 0,
                         "factor": factor, "disagree": False},
        }

    prices = [c.price_pence for c in pool]
    median_ask = int(median(prices))
    confidence = _confidence(len(pool))
    disagree = False
    if len(ebay) >= 3 and len(linkup) >= 3:
        e_med, l_med = median(c.price_pence for c in ebay), median(c.price_pence for c in linkup)
        if abs(e_med - l_med) / max(e_med, l_med) > DISAGREEMENT:
            disagree = True
            confidence = _downgrade(confidence)

    source = "combined" if ebay and linkup else "ebay_asking" if ebay else "linkup_asking"
    used = sorted(pool, key=lambda c: c.price_pence)
    return {
        "median_value_pence": int(round(median_ask * factor)),
        "low_value_pence": int(round(min(prices) * factor)),
        "high_value_pence": int(round(max(prices) * factor)),
        "confidence": confidence,
        "comp_count": len(pool),
        "source": source,
        "disagree": disagree,
        "evidence": {
            "used": [c.as_dict() for c in used],
            "ignored": _ignored_text(ignored),
            "median_asking_pence": median_ask,
            "factor": factor,
            "disagree": disagree,
        },
    }


def _ignored_text(ignored: dict[str, int]) -> dict[str, int]:
    """Reason keys → plain-English labels, for the app."""
    return {IGNORED_LABELS.get(k, k): v for k, v in ignored.items() if v}
