"""
eBay stub adapter: canned listings, comparables, parts, Marketplace Insights sales
and getItem statuses, so the whole pipeline runs with no eBay credentials (EBAY_STUB=true).
"""
from datetime import datetime, timedelta

from app.adapters.base import (
    BaseListingsAdapter,
    BasePartsAdapter,
    BaseSoldAdapter,
    PartListing,
    RawListing,
    SoldListing,
)
from app.adapters.ebay.insights import ItemStatus, SoldObservation, legacy_item_id


class EbayStubAdapter(BaseListingsAdapter, BaseSoldAdapter, BasePartsAdapter):
    # Vehicle data keyed by external_id, parsed from stub listing titles/descriptions.
    # Used by the ingestion worker to seed Vehicle rows so the estimation pipeline
    # can proceed without a real enrichment step.
    STUB_VEHICLE_DATA: dict[str, dict] = {
        "ebay_stub_001": {
            "make": "BMW",
            "model": "320d",
            "year": 2015,
            "mileage": 95000,
            "engine_cc": 1995,
            "fuel_type": "diesel",
            "transmission": "manual",
            "trim": "d",
        },
        "ebay_stub_002": {
            "make": "Ford",
            "model": "Focus",
            "year": 2018,
            "mileage": 62000,
            "engine_cc": 999,
            "fuel_type": "petrol",
            "transmission": "manual",
            "trim": "EcoBoost",
        },
        "ebay_stub_003": {
            "make": "Volkswagen",
            "model": "Golf",
            "year": 2016,
            "mileage": 78000,
            "engine_cc": 1598,
            "fuel_type": "diesel",
            "transmission": "manual",
            "trim": "TDI",
        },
    }

    def __init__(self) -> None:
        self._call_count = 0

    @property
    def call_count(self) -> int:
        """Number of times search_listings has been called. Used in smoke tests."""
        return self._call_count

    async def search_listings(self, query: str, filters: dict) -> list[RawListing]:
        self._call_count += 1
        return [
            RawListing(
                external_id="ebay_stub_001",
                source="ebay",
                title="BMW 320d 2015 Spares or Repair - Timing Chain Failure",
                description=(
                    "2015 BMW 320d F30, 95k miles. Car has timing chain failure, "
                    "engine knocking on startup. Was running fine until last week. "
                    "Selling as spares or repair. No MOT. Cat N previously repaired. "
                    "Good tyres, full leather interior."
                ),
                price_pence=275000,
                postcode="B15 2TT",
                url="https://www.ebay.co.uk/itm/stub001",
                raw_json={
                    "stub": True,
                    "item_id": "ebay_stub_001",
                    "image": {"imageUrl": "https://i.ebayimg.com/images/g/stub001/s-l225.jpg"},
                    "additionalImages": [
                        {"imageUrl": "https://i.ebayimg.com/images/g/stub0011/s-l225.jpg"},
                    ],
                    "itemLocation": {"city": "Birmingham", "postalCode": "B15****", "country": "GB"},
                    "itemCreationDate": "2026-10-09T07:12:00.000Z",
                    "localizedAspects": [
                        {"name": "Year", "value": "2015"},
                        {"name": "Mileage", "value": "95000"},
                    ],
                },
            ),
            RawListing(
                external_id="ebay_stub_002",
                source="ebay",
                title="Ford Focus 2018 1.0 EcoBoost Non Runner - Clutch Gone",
                description=(
                    "2018 Ford Focus 1.0 EcoBoost, 62k miles. Clutch has gone, "
                    "not driveable. Otherwise in great condition, full service history. "
                    "Needs new clutch and possibly flywheel. Selling as non-runner."
                ),
                price_pence=185000,
                postcode="NG1 5FS",
                url="https://www.ebay.co.uk/itm/stub002",
                raw_json={
                    "stub": True,
                    "item_id": "ebay_stub_002",
                    "image": {"imageUrl": "https://i.ebayimg.com/images/g/stub002/s-l225.jpg"},
                    "additionalImages": [
                        {"imageUrl": "https://i.ebayimg.com/images/g/stub0021/s-l225.jpg"},
                    ],
                    "itemLocation": {"city": "Nottingham", "postalCode": "NG1****", "country": "GB"},
                    "itemCreationDate": "2026-10-08T18:40:00.000Z",
                    "localizedAspects": [
                        {"name": "Year", "value": "2018"},
                        {"name": "Mileage", "value": "62000"},
                    ],
                },
            ),
            # Leeds, ~80 miles from LE4 — dropped as out_of_area before storing.
            RawListing(
                external_id="ebay_stub_003",
                source="ebay",
                title="VW Golf 2016 1.6 TDI Spares Repair - Gearbox Fault",
                description=(
                    "2016 Volkswagen Golf 1.6 TDI, 78k miles. Gearbox fault, "
                    "grinding noise when selecting 3rd and 5th gear. Drives but "
                    "needs gearbox rebuild or replacement. MOT until June. "
                    "Damage to rear bumper from parking."
                ),
                price_pence=320000,
                postcode="LS1 4AP",
                url="https://www.ebay.co.uk/itm/stub003",
                raw_json={
                    "stub": True,
                    "item_id": "ebay_stub_003",
                    "image": {"imageUrl": "https://i.ebayimg.com/images/g/stub003/s-l225.jpg"},
                    "additionalImages": [
                        {"imageUrl": "https://i.ebayimg.com/images/g/stub0031/s-l225.jpg"},
                    ],
                    "itemLocation": {"city": "Leeds", "postalCode": "LS1****", "country": "GB"},
                    "itemCreationDate": "2026-10-09T05:55:00.000Z",
                    "localizedAspects": [
                        {"name": "Year", "value": "2016"},
                        {"name": "Mileage", "value": "78000"},
                    ],
                },
            ),
            # Parts listing, priced below the band — dropped before storing.
            RawListing(
                external_id="ebay_stub_004",
                source="ebay",
                title="vw golf r mk7.5 wing",
                description="Genuine nearside front wing off a 2018 Golf R. Small dent, needs paint.",
                price_pence=15000,
                postcode="LE1****",
                url="https://www.ebay.co.uk/itm/stub004",
                raw_json={"stub": True, "item_id": "ebay_stub_004", "localizedAspects": []},
            ),
            # Parts listing inside the band, no year or mileage specifics —
            # skipped with skip_reason='not_whole_vehicle'.
            RawListing(
                external_id="ebay_stub_005",
                source="ebay",
                title="BMW 320d F30 complete front end bonnet bumper headlights rad pack",
                description="Complete front end off a 2014 F30. Bonnet, bumper, both headlights, radiator pack.",
                price_pence=120000,
                postcode="CV1****",
                url="https://www.ebay.co.uk/itm/stub005",
                raw_json={
                    "stub": True,
                    "item_id": "ebay_stub_005",
                    "image": {"imageUrl": "https://i.ebayimg.com/images/g/stub005/s-l225.jpg"},
                    "itemLocation": {"city": "Coventry", "postalCode": "CV1****", "country": "GB"},
                    "itemCreationDate": "2026-10-09T08:01:00.000Z",
                    "localizedAspects": [{"name": "Brand", "value": "BMW"}],
                },
            ),
        ]

    # A performance version of each stub make, offered as a comparable: the spec
    # matching (TASK_042) must exclude it for the ordinary subject car.
    STUB_PERFORMANCE_COMPS: dict[str, dict] = {
        "bmw": {"title": "BMW 1M Coupe", "model": "1 Series", "engine_cc": 2979,
                "fuel_type": "Petrol", "transmission": "Manual", "price": 1950000},
        "ford": {"title": "Ford Focus ST-3", "model": "Focus", "engine_cc": 2261,
                 "fuel_type": "Petrol", "transmission": "Manual", "price": 1150000},
        "volkswagen": {"title": "Volkswagen Golf GTI", "model": "Golf", "engine_cc": 1984,
                       "fuel_type": "Petrol", "transmission": "Manual", "price": 1300000},
    }

    # Item specifics of the comparables returned by search_sold, keyed by item id.
    # Class-level: the valuator builds a new adapter for searching and for details.
    _comp_details: dict[str, dict] = {}

    async def search_sold(self, make: str, model: str, year: int) -> list[SoldListing]:
        # Comparable cars for sale (asking prices). Five clean ones plus ones the
        # cleaning must drop: the Focus stub listing itself, two spares titles, a
        # price outlier, a bigger engine and a performance version of the car.
        slug = f"{make}_{model}".lower().replace(" ", "_")
        base = next((v for v in self.STUB_VEHICLE_DATA.values()
                     if v["make"].lower() == (make or "").lower() and v["model"].lower() == (model or "").lower()),
                    {})

        def comp(title: str, price: int, n: int, **spec) -> SoldListing:
            ref = f"comp_stub_{slug}_{n:03d}"
            self._comp_details[ref] = {
                "year": 2015 + (n % 4), "mileage": 55000 + (n % 5) * 5000, "make": make,
                "model": spec.get("model", model), "engine_cc": spec.get("engine_cc", base.get("engine_cc")),
                "fuel_type": spec.get("fuel_type", base.get("fuel_type")),
                "transmission": spec.get("transmission", base.get("transmission")), "title": title,
            }
            return SoldListing(title=title, sold_price_pence=price, year=0, make=make,
                               model=model, url=f"https://www.ebay.co.uk/itm/{ref}", item_id=ref)
        comps = [
            comp(f"{year} {make} {model} full service history", 360000, 1),
            comp(f"{year} {make} {model} 12 months MOT", 380000, 2),
            comp(f"{make} {model} {year} low miles", 395000, 3),
            comp(f"{year} {make} {model} one owner", 410000, 4),
            comp(f"{year} {make} {model} px welcome", 370000, 5),
            comp(f"{make} {model} {year} spares or repair", 150000, 6),
            comp(f"{make} {model} non runner", 120000, 7),
            comp(f"{year} {make} {model} cherished plate", 1450000, 8),
        ]
        if base.get("engine_cc"):
            comps.append(comp(f"{year} {make} {model} bigger engine", 450000, 10,
                              engine_cc=int(base["engine_cc"] * 1.6)))
        perf = self.STUB_PERFORMANCE_COMPS.get((make or "").lower())
        if perf:
            comps.append(comp(f"{year} {perf['title']}", perf["price"], 9, model=perf["model"],
                              engine_cc=perf["engine_cc"], fuel_type=perf["fuel_type"],
                              transmission=perf["transmission"]))
        comps.append(SoldListing(title="2018 Ford Focus 1.0 EcoBoost Titanium", sold_price_pence=390000, year=0,
                                 make=make, model=model, url="https://www.ebay.co.uk/itm/ebay_stub_002",
                                 item_id="ebay_stub_002"))
        return comps

    async def fetch_comparable_details(self, item_id: str) -> dict | None:
        """Stub item specifics: comp_stub_…_00N → year 2015–2018, mileage 55–75k, spec as searched."""
        if item_id in self._comp_details:
            return dict(self._comp_details[item_id])
        n = int(item_id[-1]) if item_id[-1:].isdigit() else 0
        return {"year": 2015 + (n % 4), "mileage": 55000 + (n % 5) * 5000, "make": None, "model": None,
                "engine_cc": None, "fuel_type": None, "transmission": None, "title": ""}

    async def fetch_vehicle_details(self, item_id: str) -> tuple[int | None, int | None]:
        """(year, mileage) — see fetch_comparable_details."""
        d = await self.fetch_comparable_details(item_id)
        return d["year"], d["mileage"]

    # Stub Marketplace Insights sales: (title suffix, sold price pence, days ago, year offset, mileage).
    # Seven ordinary sales plus a spares car and a cherished-plate outlier, so callers still clean.
    STUB_SALES: list[tuple[str, int, int, int, int]] = [
        ("full service history", 345000, 4, 0, 72000),
        ("12 months MOT", 362000, 9, 0, 65000),
        ("one owner", 371000, 15, 1, 58000),
        ("cambelt done", 338000, 22, -1, 81000),
        ("px to clear", 329000, 31, 0, 88000),
        ("low miles", 399000, 44, 1, 49000),
        ("2 keys", 355000, 60, 0, 70000),
        ("spares or repair", 140000, 12, 0, 120000),
        ("cherished plate", 1350000, 27, 0, 60000),
    ]

    async def search_sold_items(self, make: str, model: str, lookback_days: int | None = None,
                                now: datetime | None = None) -> list[SoldObservation]:
        """Stub eBay Marketplace Insights: realistic UK sales of make/model in the lookback window."""
        if not make or not model or make.lower() == "unknown" or model.lower() == "unknown":
            return []
        now = now or datetime.utcnow()
        days = lookback_days or 90
        base = next((v for v in self.STUB_VEHICLE_DATA.values()
                     if v["make"].lower() == make.lower() and v["model"].lower() == model.lower()), {})
        base_year = base.get("year", 2015)
        slug = f"{make}_{model}".lower().replace(" ", "_")
        sales = []
        for n, (suffix, price, ago, year_offset, mileage) in enumerate(self.STUB_SALES, start=1):
            if ago > days:
                continue
            year = base_year + year_offset
            title = f"{year} {make} {model} {mileage // 1000}k miles {suffix}"
            legacy = f"{990000000000 + n}"
            sales.append(SoldObservation(
                title=title, url=f"https://www.ebay.co.uk/itm/{legacy}", source="ebay_insights",
                end_reason="sold", sold_price_pence=price, sold_at=now - timedelta(days=ago),
                item_id=f"v1|{legacy}|0", make=make, model=model, year=year, mileage=mileage,
                engine_cc=base.get("engine_cc"), fuel=base.get("fuel_type"),
                transmission=base.get("transmission"), confidence=1.0,
                extra={"total_sold_quantity": 1, "stub_ref": f"sold_stub_{slug}_{n:03d}"},
            ))
        return sales

    async def fetch_item_status(self, item_id: str, now: datetime | None = None) -> ItemStatus:
        """Stub Browse getItem: ids ending in an even digit have ended (yesterday), odd ones are live."""
        now = now or datetime.utcnow()
        last = legacy_item_id(item_id)[-1:]
        if last.isdigit() and int(last) % 2 == 0:
            return ItemStatus("ended", now - timedelta(days=1))
        if last.isdigit():
            return ItemStatus("live", None)
        return ItemStatus("unknown", None)

    async def search_parts(self, part_name: str, vehicle: str) -> list[PartListing]:
        return [
            PartListing(
                title=f"{part_name} for {vehicle} - OEM Quality",
                price_pence=8500,
                url="https://www.ebay.co.uk/itm/stub_part_001",
            ),
            PartListing(
                title=f"{part_name} for {vehicle} - Genuine Part",
                price_pence=12000,
                url="https://www.ebay.co.uk/itm/stub_part_002",
            ),
            PartListing(
                title=f"{part_name} for {vehicle} - Aftermarket",
                price_pence=5500,
                url="https://www.ebay.co.uk/itm/stub_part_003",
            ),
        ]
