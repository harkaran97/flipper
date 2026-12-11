"""
german_premium.py

UK vehicle catalogue data for the German premium makes outside the VW group: BMW,
Alpina (its own make), Mini, Mercedes-Benz (cars, AMG, EQ and vans) and Smart.

Pure data built with small helpers (see ../schema.py for the shapes and naming rules):
- BMW and Mercedes model codes ("320d", "xDrive30d", "C220 CDI", "E350d") are ENGINES of
  their model, listed per generation (chassis code), so "320d M Sport" decodes as a
  3 Series with the 320d engine and the M Sport trim.
- BMW M cars (M3, M4, M5, X5 M…), M Performance cars (M135i, M340i, X3 M40d…) and
  Mercedes-AMG cars (A45, C43, C63…) are perf_badge trims of their model; special
  editions (M3 CS/CSL/GTS/Competition, C63 Black Series, A45 S, C63 S) are their own
  perf trims so they never mix with the base performance car.
- Badge-borrowing appearance trims (M Sport, AMG Line, AMG Sport, Brabus Line, JCW
  styling packs) are std trims and are listed so they win over the badge they contain.
- Mini: Cooper S is "hot", John Cooper Works and GP are "super" (relative to Mini);
  Cooper SD (diesel) and Cooper SE (electric) are std trims.
Engine aliases that two engines of one generation would share (a bare "c220" for both a
petrol and a diesel) are dropped by _gen() so engine phrases stay unambiguous.
"""
import re

from app.services.vehicle_identity.schema import Engine, Generation, Make, Model, Trim


# ── Helpers ───────────────────────────────────────────────────────────────────

def _uniq(items) -> tuple[str, ...]:
    return tuple(dict.fromkeys(i for i in items if i))


def _codes(*codes: str) -> tuple[str, ...]:
    """Chassis codes → aliases: 'e90' and 'e 90'; 'e36/7' kept as written."""
    out = []
    for c in codes:
        c = c.lower()
        out.append(c)
        m = re.fullmatch(r"([a-z]+)(\d+[a-z]?)", c)
        if m:
            out.append(f"{m.group(1)} {m.group(2)}")
    return _uniq(out)


def _dedupe_engines(engines) -> tuple[Engine, ...]:
    """Drop aliases shared by two different engines of one generation."""
    engines = tuple(engines)
    count: dict[str, int] = {}
    for e in engines:
        for a in set(e.aliases):
            count[a] = count.get(a, 0) + 1
    out = []
    for e in engines:
        keep = tuple(a for a in e.aliases if count[a] == 1)
        out.append(e if keep == e.aliases else Engine(e.label, e.cc, e.fuel, e.power_ps, keep, e.years))
    return tuple(out)


def _gen(slug, name, years, codes=(), extra=(), facelift=None, engines=()) -> Generation:
    return Generation(slug, name, years, aliases=_uniq(_codes(*codes) + tuple(extra)),
                      facelift_year=facelift, engines=_dedupe_engines(engines))


def _e(label, cc, fuel, ps, years=None, aliases=()) -> Engine:
    return Engine(label, cc, fuel, ps, aliases=_uniq(aliases), years=years)


def _ev(label, ps, years=None, aliases=()) -> Engine:
    return Engine(label, None, "electric", ps, aliases=_uniq((label.lower(),) + tuple(aliases)), years=years)


_BMW_FUEL = {"d": "diesel", "td": "diesel", "tds": "diesel", "sd": "diesel", "cd": "diesel",
             "i": "petrol", "is": "petrol", "ti": "petrol", "ci": "petrol", "si": "petrol",
             "csi": "petrol", "e": "plugin-hybrid", "xe": "plugin-hybrid"}


def _b(code, cc, ps, years=None, extra=(), ci=False, lwb=False) -> Engine:
    """BMW numeric model code engine: '320d' → aliases '320d', '320 d', '320xd', '320dx'…"""
    num, suf = re.fullmatch(r"(\d{3})([a-z]+)", code).groups()
    al = [code, f"{num} {suf}"]
    if suf in ("d", "i"):
        al += [f"{num}x{suf}", f"{num}{suf}x", f"{num}{suf} xdrive", f"{num}{suf} sdrive"]
    if ci and suf in ("d", "i"):
        al += [f"{num}c{suf}", f"{num} c{suf}"]
    if lwb and suf in ("d", "i", "e"):
        al += [f"{num}l{suf}", f"{num} l{suf}"]
    return Engine(code, cc, _BMW_FUEL[suf], ps, aliases=_uniq(al + list(extra)), years=years)


def _bx(code, cc, ps, years=None, drives="x", extra=()) -> Engine:
    """BMW sDrive / xDrive engine: '30d' → 'xDrive30d' with 'xdrive30d', 'xdrive 30d', '30d'."""
    suf = re.fullmatch(r"(\d{2})([a-z]+)", code).group(2)
    al = []
    for d in drives:
        al += [f"{d}drive{code}", f"{d}drive {code}", f"{d} drive {code}"]
    al.append(code)
    return Engine(f"{drives[0]}Drive{code}", cc, _BMW_FUEL[suf], ps, aliases=_uniq(al + list(extra)), years=years)


_MB_FUEL = {"": "petrol", "kompressor": "petrol", "cgi": "petrol", "turbo": "petrol",
            "d": "diesel", "cdi": "diesel", "bluetec": "diesel", "td": "diesel", "diesel": "diesel",
            "e": "plugin-hybrid", "de": "plugin-hybrid", "h": "hybrid"}
_MB_ALT = {"kompressor": ("k", "kompresser", "komp"), "bluetec": ("cdi",)}


def _mb(code, cc, ps, years=None, alt=(), extra=()) -> Engine:
    """Mercedes model code engine: 'C220 CDI' → 'c220 cdi', 'c 220 cdi', 'c220cdi', 'c220'…"""
    p, num, suf = re.fullmatch(r"([A-Z]+)\s?(\d{2,3})\s?([A-Za-z ]*)", code).groups()
    p, suf = p.lower(), suf.lower().strip()
    fuel = "hybrid" if "hybrid" in suf else _MB_FUEL[suf]
    bases = [f"{p}{num}", f"{p} {num}"]
    al = []
    for s in (suf,) + tuple(_MB_ALT.get(suf, ())) + tuple(alt):
        if s:
            for b in bases:
                al += [f"{b}{s}", f"{b} {s}"]
    al += bases
    # "c 200k" would read as a mileage ("200k") once normalised; keep only "c200k" / "c200 k"
    al = [a for a in al if not re.fullmatch(r"[a-z]+ \d+ ?k", a)]
    return Engine(code, cc, fuel, ps, aliases=_uniq(al + list(extra)), years=years)


def _van(prefix, code, cc, ps, years=None, fuel="diesel", suffix="cdi") -> Engine:
    """Mercedes van engine: '313' → '313 CDI' with '313 cdi', '313cdi', 'sprinter 313'."""
    al = [f"{code} {suffix}", f"{code}{suffix}", f"{prefix} {code}", f"{code} d", f"{code}d"]
    if suffix == "cdi":
        al += [f"{code} bluetec", f"{code} bluetec"]
    return Engine(f"{code} {suffix.upper()}", cc, fuel, ps, aliases=_uniq(al), years=years)


def _std(name, slug, aliases=(), tier=2, performance="std", generations=(), excludes=(), years=None) -> Trim:
    return Trim(name, slug, _uniq(aliases), tier=tier, performance=performance, years=years,
                generations=tuple(generations), excludes=_uniq(excludes))


def _perf(name, slug, aliases, performance, engines, generations=(), excludes=(), years=None) -> Trim:
    return Trim(name, slug, _uniq(aliases), tier=5, performance=performance, perf_badge=True,
                years=years, generations=tuple(generations), engines=tuple(engines),
                excludes=_uniq(excludes))


# ═════════════════════════════════════════════════════════════════════════════
# BMW
# ═════════════════════════════════════════════════════════════════════════════

_M_SPORT_WORDS = ("m sport", "msport", "m-sport", "m sports")

_BMW_STD_TRIMS = (
    _std("ES", "es", ("es",), tier=1),
    _std("SE", "se", ("se", "se business", "se edition"), tier=2),
    _std("Efficient Dynamics", "efficient-dynamics",
         ("efficient dynamics", "efficientdynamics", "efficient dynamics plus", "ed plus", "ed edition",
          "320d ed", "320 d ed", "116d ed", "116 d ed", "520d ed", "520 d ed"), tier=2),
    _std("Sport", "sport", ("sport", "sport edition"), tier=2,
         excludes=_M_SPORT_WORDS + ("sport line", "sport plus", "amg sport")),
    _std("Sport Line", "sport-line", ("sport line", "sportline"), tier=2),
    _std("Sport Plus", "sport-plus", ("sport plus", "sport plus edition"), tier=3),
    _std("Urban", "urban", ("urban", "urban line"), tier=2),
    _std("Lifestyle", "lifestyle", ("lifestyle",), tier=2),
    _std("Modern", "modern", ("modern", "modern line"), tier=3),
    _std("Luxury", "luxury", ("luxury", "luxury line"), tier=3),
    _std("Exclusive", "exclusive", ("exclusive",), tier=3),
    _std("Executive", "executive", ("executive",), tier=3),
    _std("M Sport", "m-sport", _M_SPORT_WORDS + ("m sport edition",), tier=4,
         excludes=("m sport plus", "m sport pro", "shadow edition", "m sport x")),
    _std("M Sport Plus", "m-sport-plus", ("m sport plus", "msport plus", "m sport plus edition"), tier=4),
    _std("M Sport Pro", "m-sport-pro", ("m sport pro", "msport pro", "m sport pro edition"), tier=4),
    _std("M Sport Shadow Edition", "m-sport-shadow-edition",
         ("m sport shadow edition", "m sport shadow", "msport shadow", "shadow edition"), tier=4),
)

_BMW_X_TRIMS = (
    _std("xLine", "xline", ("xline", "x line", "x-line"), tier=3),
    _std("M Sport X", "m-sport-x", ("m sport x", "msport x"), tier=4),
)

# phrases that veto an "X5 M"-style trim (the M Sport trim or an M Performance code)
_XM_EXCL = _M_SPORT_WORDS + ("m40d", "m40i", "m50d", "m50i", "m60i", "m50", "m40", "m60")


def _bmw_model(name, slug, aliases, generations, trims, body, segment, excludes=(), x=False) -> Model:
    std = _BMW_STD_TRIMS + (_BMW_X_TRIMS if x else ())
    return Model(name=name, slug=slug, aliases=_uniq(aliases), generations=tuple(generations),
                 trims=tuple(trims) + std, body_types=tuple(body), segment=segment,
                 excludes=_uniq(excludes))


def _series_aliases(n: str) -> tuple[str, ...]:
    return (f"{n} series", f"{n}-series", f"{n}series", f"{n} serie", f"{n}er", f"{n} ser")


# ── 1 Series ──────────────────────────────────────────────────────────────────

ONE_SERIES = _bmw_model(
    "1 Series", "1-series", _series_aliases("1"),
    (
        _gen("e87", "E87", (2004, 2011), ("e87", "e81", "e82", "e88"),
             ("1st gen", "mk1"), facelift=2007, engines=(
                 _b("116i", 1599, 122, (2004, 2011)), _b("118i", 1995, 143, (2004, 2011)),
                 _b("120i", 1995, 170, (2004, 2011)), _b("116d", 1995, 116, (2009, 2011)),
                 _b("118d", 1995, 143, (2004, 2011)), _b("120d", 1995, 177, (2004, 2011)),
                 _b("123d", 1995, 204, (2007, 2011)), _b("125i", 2996, 218, (2008, 2011)),
                 _b("130i", 2996, 265, (2005, 2011)), _b("135i", 2979, 306, (2007, 2011)))),
        _gen("f20", "F20", (2011, 2019), ("f20", "f21"), ("2nd gen", "mk2"), facelift=2015, engines=(
            _b("114i", 1598, 102, (2012, 2015)), _b("116i", 1598, 136, (2011, 2019)),
            _b("118i", 1499, 136, (2011, 2019)), _b("120i", 1998, 184, (2012, 2019)),
            _b("125i", 1997, 224, (2012, 2019)), _b("114d", 1598, 95, (2012, 2015)),
            _b("116d", 1496, 116, (2011, 2019)), _b("118d", 1995, 150, (2011, 2019)),
            _b("120d", 1995, 190, (2011, 2019)), _b("125d", 1995, 224, (2012, 2019)))),
        _gen("f40", "F40", (2019, 2024), ("f40",), ("3rd gen", "mk3"), engines=(
            _b("116d", 1496, 116, (2019, 2024)), _b("118i", 1499, 140, (2019, 2024)),
            _b("118d", 1995, 150, (2019, 2024)), _b("120d", 1995, 190, (2019, 2024)),
            _b("120i", 1998, 178, (2021, 2024)))),
        _gen("f70", "F70", (2024, 2027), ("f70",), ("4th gen", "mk4"), engines=(
            _e("120", 1499, "hybrid", 170, (2024, 2027), ("120 sport", "120 m sport")),
            _e("120d", 1995, "diesel", 163, (2024, 2027), ("120d", "120 d")))),
    ),
    (
        _perf("1M Coupe", "1m", ("1m", "1m coupe", "1 m coupe", "1 series m", "1 series m coupe", "1 m"),
              "super", (_e("1M 3.0 N54", 2979, "petrol", 340, (2011, 2012), ("n54",)),),
              generations=("e87",)),
        _perf("130i", "130i", ("130i", "130 i"), "hot",
              (_e("130i 3.0 N52", 2996, "petrol", 265, (2005, 2011), ("n52",)),), generations=("e87",)),
        _perf("M135i", "m135i", ("m135i", "m135 i", "m135", "m 135i", "m135i xdrive"), "hot", (
            _e("M135i 3.0 N55", 2979, "petrol", 320, (2012, 2016), ("n55",)),
            _e("M135i 2.0", 1998, "petrol", 306, (2019, 2024)),
            _e("M135 2.0", 1998, "petrol", 300, (2024, 2027))), generations=("f20", "f40", "f70")),
        _perf("M140i", "m140i", ("m140i", "m140 i", "m140", "m 140i"), "hot",
              (_e("M140i 3.0 B58", 2998, "petrol", 340, (2016, 2019), ("b58",)),), generations=("f20",)),
        _perf("128ti", "128ti", ("128ti", "128 ti"), "hot",
              (_e("128ti 2.0", 1998, "petrol", 265, (2020, 2024)),), generations=("f40",)),
    ),
    ("hatchback", "coupe", "convertible"), "small-family",
)

# ── 2 Series family ───────────────────────────────────────────────────────────

TWO_SERIES = _bmw_model(
    "2 Series", "2-series", _series_aliases("2") + ("2 series coupe", "2 series convertible"),
    (
        _gen("f22", "F22", (2014, 2021), ("f22", "f23", "f87"), facelift=2017, engines=(
            _b("218i", 1499, 136, (2015, 2021)), _b("220i", 1998, 184, (2014, 2021)),
            _b("228i", 1997, 245, (2014, 2016)), _b("230i", 1998, 252, (2016, 2021)),
            _b("218d", 1995, 150, (2014, 2021)), _b("220d", 1995, 190, (2014, 2021)),
            _b("225d", 1995, 224, (2014, 2019)))),
        _gen("g42", "G42", (2022, 2027), ("g42", "g87"), engines=(
            _b("220i", 1998, 184, (2022, 2027)), _b("230i", 1998, 245, (2022, 2025)),
            _b("220d", 1995, 190, (2022, 2025)))),
    ),
    (
        _perf("M235i", "m235i", ("m235i", "m235 i", "m 235i"), "hot",
              (_e("M235i 3.0 N55", 2979, "petrol", 326, (2014, 2016), ("n55",)),), generations=("f22",)),
        _perf("M240i", "m240i", ("m240i", "m240 i", "m 240i", "m240i xdrive"), "hot", (
            _e("M240i 3.0 B58", 2998, "petrol", 340, (2016, 2021), ("b58",)),
            _e("M240i xDrive 3.0", 2998, "petrol", 374, (2022, 2027))), generations=("f22", "g42")),
        _perf("M2", "m2", ("m2", "m2 coupe", "bmw m2"), "super", (
            _e("M2 3.0 N55", 2979, "petrol", 370, (2016, 2018), ("n55",)),
            _e("M2 3.0 S58", 2993, "petrol", 460, (2023, 2027), ("s58",))),
              generations=("f22", "g42"), excludes=("competition", "comp", "m2 cs", "m2c")),
        _perf("M2 Competition", "m2-competition", ("m2 competition", "m2 comp", "m2c"), "super",
              (_e("M2 Competition 3.0 S55", 2979, "petrol", 410, (2018, 2021), ("s55",)),),
              generations=("f22",)),
        _perf("M2 CS", "m2-cs", ("m2 cs",), "super",
              (_e("M2 CS 3.0 S55", 2979, "petrol", 450, (2020, 2021)),), generations=("f22",)),
    ),
    ("coupe", "convertible"), "small-family",
    excludes=("active tourer", "gran tourer", "gran coupe", "activetourer", "grantourer"),
)

TWO_SERIES_ACTIVE_TOURER = _bmw_model(
    "2 Series Active Tourer", "2-series-active-tourer",
    ("2 series active tourer", "active tourer", "activetourer", "2 active tourer"),
    (
        _gen("f45", "F45", (2014, 2021), ("f45",), facelift=2018, engines=(
            _b("216i", 1499, 109, (2015, 2021)), _b("218i", 1499, 136, (2014, 2021)),
            _b("220i", 1998, 192, (2015, 2021)), _b("225i", 1998, 231, (2015, 2021)),
            _b("225xe", 1499, 224, (2016, 2021)), _b("214d", 1496, 95, (2015, 2018)),
            _b("216d", 1496, 116, (2014, 2021)), _b("218d", 1995, 150, (2014, 2021)),
            _b("220d", 1995, 190, (2014, 2021)))),
        _gen("u06", "U06", (2022, 2027), ("u06",), engines=(
            _b("218i", 1499, 136, (2022, 2027)), _b("220i", 1499, 170, (2022, 2027)),
            _b("223i", 1998, 218, (2022, 2025)), _b("218d", 1995, 150, (2022, 2027)),
            _b("225e", 1499, 245, (2022, 2027)), _b("230e", 1499, 326, (2022, 2027)))),
    ),
    (), ("mpv",), "mpv",
)

TWO_SERIES_GRAN_TOURER = _bmw_model(
    "2 Series Gran Tourer", "2-series-gran-tourer",
    ("2 series gran tourer", "gran tourer", "grantourer", "2 gran tourer"),
    (_gen("f46", "F46", (2015, 2022), ("f46",), facelift=2018, engines=(
        _b("216i", 1499, 109, (2015, 2022)), _b("218i", 1499, 136, (2015, 2022)),
        _b("220i", 1998, 192, (2015, 2022)), _b("216d", 1496, 116, (2015, 2022)),
        _b("218d", 1995, 150, (2015, 2022)), _b("220d", 1995, 190, (2015, 2022)))),),
    (), ("mpv",), "mpv",
)

TWO_SERIES_GRAN_COUPE = _bmw_model(
    "2 Series Gran Coupe", "2-series-gran-coupe",
    ("2 series gran coupe", "2 gran coupe", "218i gran coupe", "220d gran coupe"),
    (
        _gen("f44", "F44", (2020, 2024), ("f44",), engines=(
            _b("218i", 1499, 140, (2020, 2024)), _b("220i", 1998, 178, (2021, 2024)),
            _b("218d", 1995, 150, (2020, 2024)), _b("220d", 1995, 190, (2020, 2024)))),
        _gen("f74", "F74", (2024, 2027), ("f74",), engines=(
            _e("220", 1499, "hybrid", 170, (2024, 2027), ("220 m sport", "220 sport")),)),
    ),
    (
        _perf("M235i", "m235i", ("m235i", "m235 i", "m 235i", "m235i xdrive", "m235", "m235 xdrive"), "hot", (
            _e("M235i xDrive 2.0", 1998, "petrol", 306, (2020, 2024)),
            _e("M235 xDrive 2.0", 1998, "petrol", 300, (2024, 2027)))),
    ),
    ("saloon",), "small-family",
)

# ── 3 Series ──────────────────────────────────────────────────────────────────

_M3_BASE_EXCL = ("competition", "comp", "m3 cs", "m3 csl", "csl", "gts", "sport evolution", "m3 evo",
                 "m3 evolution", "e30 evo")

THREE_SERIES = _bmw_model(
    "3 Series", "3-series", _series_aliases("3") + ("3 series compact", "compact"),
    (
        _gen("e30", "E30", (1985, 1994), ("e30",), engines=(
            _b("316i", 1596, 102, (1988, 1994)), _b("318i", 1796, 115, (1985, 1994)),
            _b("318is", 1796, 136, (1989, 1991)), _b("320i", 1990, 129, (1985, 1991)),
            _b("325i", 2494, 171, (1985, 1993)))),
        _gen("e36", "E36", (1991, 2000), ("e36",), ("e36 compact",), engines=(
            _b("316i", 1596, 102, (1991, 2000)), _b("318i", 1796, 115, (1991, 1998)),
            _b("318is", 1895, 140, (1993, 1999)), _b("318ti", 1895, 140, (1994, 2000)),
            _b("318tds", 1665, 90, (1995, 2000)), _b("320i", 1991, 150, (1991, 2000)),
            _b("323i", 2494, 170, (1995, 2000)), _b("325i", 2494, 192, (1991, 1995)),
            _b("325td", 2497, 115, (1991, 1995)), _b("325tds", 2497, 143, (1993, 2000)),
            _b("328i", 2793, 193, (1995, 2000)))),
        _gen("e46", "E46", (1998, 2006), ("e46",), ("e46 compact",), facelift=2001, engines=(
            _b("316i", 1796, 115, (1998, 2005), ci=True), _b("316ti", 1796, 115, (2001, 2005)),
            _b("318i", 1995, 143, (1998, 2005), ci=True), _b("318ti", 1995, 143, (2001, 2005)),
            _b("320i", 2171, 170, (2000, 2005), ci=True), _b("323i", 2494, 170, (1998, 2000), ci=True),
            _b("325i", 2494, 192, (2000, 2006), ci=True), _b("325ti", 2494, 192, (2001, 2005)),
            _b("328i", 2793, 193, (1998, 2000), ci=True), _b("330i", 2979, 231, (2000, 2006), ci=True),
            _b("318d", 1995, 115, (2001, 2005)), _b("320d", 1995, 150, (1998, 2006), ci=True),
            _b("320td", 1995, 150, (2001, 2005)), _b("330d", 2926, 204, (1999, 2006), ci=True))),
        _gen("e90", "E90", (2005, 2013), ("e90", "e91", "e92", "e93"), ("e9x",), facelift=2008, engines=(
            _b("316i", 1995, 122, (2007, 2012)), _b("318i", 1995, 143, (2005, 2012)),
            _b("320i", 1995, 170, (2005, 2012)), _b("320si", 1998, 173, (2006, 2006)),
            _b("323i", 2497, 190, (2007, 2009)), _b("325i", 2996, 218, (2005, 2012)),
            _b("330i", 2996, 272, (2005, 2012)), _b("335i", 2979, 306, (2006, 2013)),
            _b("316d", 1995, 116, (2009, 2012)), _b("318d", 1995, 143, (2005, 2012)),
            _b("320d", 1995, 184, (2005, 2013), extra=("320d efficientdynamics",)),
            _b("325d", 2993, 204, (2006, 2012)), _b("330d", 2993, 245, (2005, 2012)),
            _b("335d", 2993, 286, (2006, 2012)))),
        _gen("f30", "F30", (2012, 2019), ("f30", "f31", "f80", "f81"), facelift=2015, engines=(
            _b("316i", 1598, 136, (2012, 2015)), _b("318i", 1499, 136, (2015, 2019)),
            _b("320i", 1998, 184, (2012, 2019)), _b("328i", 1997, 245, (2012, 2016)),
            _b("330i", 1998, 252, (2016, 2019)), _b("335i", 2979, 306, (2012, 2016)),
            _b("340i", 2998, 326, (2016, 2019)), _b("330e", 1998, 252, (2016, 2019)),
            _b("316d", 1995, 116, (2012, 2019)), _b("318d", 1995, 150, (2012, 2019)),
            _b("320d", 1995, 190, (2012, 2019), extra=("320d efficientdynamics",)),
            _b("325d", 1995, 224, (2013, 2019)), _b("330d", 2993, 258, (2012, 2019)),
            _b("335d", 2993, 313, (2013, 2019)))),
        _gen("g20", "G20", (2019, 2027), ("g20", "g21", "g80", "g81"), facelift=2022, engines=(
            _b("318i", 1998, 156, (2019, 2027)), _b("320i", 1998, 184, (2019, 2027)),
            _b("330i", 1998, 258, (2019, 2025)), _b("330e", 1998, 292, (2019, 2027)),
            _b("318d", 1995, 150, (2019, 2027)), _b("320d", 1995, 190, (2019, 2027)),
            _b("330d", 2993, 286, (2019, 2022)))),
    ),
    (
        _perf("M340i", "m340i", ("m340i", "m340 i", "m 340i", "m340i xdrive"), "hot",
              (_e("M340i 3.0 B58", 2998, "petrol", 374, (2019, 2027), ("b58",)),), generations=("g20",)),
        _perf("M340d", "m340d", ("m340d", "m340 d", "m 340d", "m340d xdrive"), "hot",
              (_e("M340d 3.0", 2993, "diesel", 340, (2020, 2027)),), generations=("g20",)),
        _perf("M3", "m3", ("m3", "bmw m3", "m3 saloon", "m3 coupe", "m3 convertible", "m3 touring"), "super", (
            _e("M3 2.3 S14", 2302, "petrol", 200, (1986, 1991), ("s14",)),
            _e("M3 3.0 S50", 2990, "petrol", 286, (1993, 1995), ("s50",)),
            _e("M3 3.2 S50 Evolution", 3201, "petrol", 321, (1996, 1999), ("s50b32",)),
            _e("M3 3.2 S54", 3246, "petrol", 343, (2000, 2006), ("s54",)),
            _e("M3 4.0 V8 S65", 3999, "petrol", 420, (2007, 2013), ("s65", "v8")),
            _e("M3 3.0 S55", 2979, "petrol", 431, (2014, 2019), ("s55",)),
            _e("M3 3.0 S58", 2993, "petrol", 480, (2021, 2027), ("s58",))),
              generations=("e30", "e36", "e46", "e90", "f30", "g20"), excludes=_M3_BASE_EXCL),
        _perf("M3 Sport Evolution", "m3-sport-evolution",
              ("m3 sport evolution", "m3 sport evo", "m3 evo", "e30 evo", "m3 evolution"), "super",
              (_e("M3 2.5 S14 Sport Evolution", 2467, "petrol", 238, (1990, 1991)),), generations=("e30",)),
        _perf("M3 Competition", "m3-competition",
              ("m3 competition", "m3 comp", "m3 competition pack", "m3 comp pack", "m3 competition package",
               "m3 competition xdrive"), "super", (
                  _e("M3 Competition 3.0 S55", 2979, "petrol", 450, (2016, 2019)),
                  _e("M3 Competition 3.0 S58", 2993, "petrol", 510, (2021, 2027))),
              generations=("e90", "f30", "g20")),
        _perf("M3 CS", "m3-cs", ("m3 cs",), "super", (
            _e("M3 CS 3.2 S54", 3246, "petrol", 343, (2005, 2006)),
            _e("M3 CS 3.0 S55", 2979, "petrol", 460, (2018, 2019)),
            _e("M3 CS 3.0 S58", 2993, "petrol", 550, (2023, 2027))),
              generations=("e46", "f30", "g20")),
        _perf("M3 CSL", "m3-csl", ("m3 csl", "csl"), "super",
              (_e("M3 CSL 3.2 S54", 3246, "petrol", 360, (2003, 2004)),), generations=("e46",)),
        _perf("M3 GTS", "m3-gts", ("m3 gts", "gts"), "super",
              (_e("M3 GTS 4.4 V8", 4361, "petrol", 450, (2010, 2011)),), generations=("e90",)),
    ),
    ("saloon", "estate", "coupe", "convertible", "hatchback"), "exec",
    excludes=("3 series gt", "gran turismo", "3 series gran turismo", "f34", "320d gt", "320 d gt",
              "318d gt", "318 d gt", "320i gt", "320 i gt", "330d gt", "330 d gt", "335i gt", "335 i gt",
              "330i gt", "330 i gt", "325d gt", "325 d gt", "340i gt", "340 i gt"),
)

THREE_SERIES_GT = _bmw_model(
    "3 Series Gran Turismo", "3-series-gt",
    ("3 series gt", "3 series gran turismo", "3 gt", "3gt", "gran turismo"),
    (_gen("f34", "F34", (2013, 2020), ("f34",), facelift=2016, engines=(
        _e("318d GT", 1995, "diesel", 150, (2013, 2020), ("318d gt", "318 d gt")),
        _e("320d GT", 1995, "diesel", 190, (2013, 2020), ("320d gt", "320 d gt")),
        _e("325d GT", 1995, "diesel", 224, (2014, 2020), ("325d gt", "325 d gt")),
        _e("330d GT", 2993, "diesel", 258, (2013, 2020), ("330d gt", "330 d gt")),
        _e("335d GT", 2993, "diesel", 313, (2013, 2016), ("335d gt", "335 d gt")),
        _e("320i GT", 1998, "petrol", 184, (2013, 2020), ("320i gt", "320 i gt")),
        _e("328i GT", 1997, "petrol", 245, (2013, 2016), ("328i gt", "328 i gt")),
        _e("330i GT", 1998, "petrol", 252, (2016, 2020), ("330i gt", "330 i gt")),
        _e("335i GT", 2979, "petrol", 306, (2013, 2016), ("335i gt", "335 i gt")),
        _e("340i GT", 2998, "petrol", 326, (2016, 2020), ("340i gt", "340 i gt")))),),
    (), ("hatchback",), "exec",
    excludes=("5 series", "6 series"),
)

# ── 4 Series ──────────────────────────────────────────────────────────────────

FOUR_SERIES = _bmw_model(
    "4 Series", "4-series", _series_aliases("4") + ("4 series gran coupe", "gran coupe"),
    (
        _gen("f32", "F32", (2013, 2020), ("f32", "f33", "f36", "f82", "f83"), facelift=2017, engines=(
            _b("418i", 1499, 136, (2016, 2020)), _b("420i", 1998, 184, (2013, 2020)),
            _b("428i", 1997, 245, (2013, 2016)), _b("430i", 1998, 252, (2016, 2020)),
            _b("435i", 2979, 306, (2013, 2016)), _b("440i", 2998, 326, (2016, 2020)),
            _b("418d", 1995, 150, (2014, 2020)), _b("420d", 1995, 190, (2013, 2020)),
            _b("425d", 1995, 224, (2014, 2020)), _b("430d", 2993, 258, (2013, 2020)),
            _b("435d", 2993, 313, (2013, 2020)))),
        _gen("g22", "G22", (2020, 2027), ("g22", "g23", "g26", "g82", "g83"), facelift=2024, engines=(
            _b("420i", 1998, 184, (2020, 2027)), _b("430i", 1998, 245, (2020, 2024)),
            _b("420d", 1995, 190, (2020, 2027)), _b("430d", 2993, 286, (2020, 2022)))),
    ),
    (
        _perf("M440i", "m440i", ("m440i", "m440 i", "m 440i", "m440i xdrive"), "hot",
              (_e("M440i 3.0 B58", 2998, "petrol", 374, (2020, 2027), ("b58",)),), generations=("g22",)),
        _perf("M440d", "m440d", ("m440d", "m440 d", "m 440d", "m440d xdrive"), "hot",
              (_e("M440d 3.0", 2993, "diesel", 340, (2020, 2024)),), generations=("g22",)),
        _perf("M4", "m4", ("m4", "bmw m4", "m4 coupe", "m4 convertible"), "super", (
            _e("M4 3.0 S55", 2979, "petrol", 431, (2014, 2020), ("s55",)),
            _e("M4 3.0 S58", 2993, "petrol", 480, (2021, 2027), ("s58",))),
              generations=("f32", "g22"),
              excludes=("competition", "comp", "m4 cs", "m4 csl", "csl", "gts", "dtm")),
        _perf("M4 Competition", "m4-competition",
              ("m4 competition", "m4 comp", "m4 competition pack", "m4 comp pack", "m4 competition xdrive"),
              "super", (_e("M4 Competition 3.0 S55", 2979, "petrol", 450, (2016, 2020)),
                        _e("M4 Competition 3.0 S58", 2993, "petrol", 510, (2021, 2027))),
              generations=("f32", "g22")),
        _perf("M4 CS", "m4-cs", ("m4 cs",), "super", (
            _e("M4 CS 3.0 S55", 2979, "petrol", 460, (2017, 2019)),
            _e("M4 CS 3.0 S58", 2993, "petrol", 550, (2024, 2027))), generations=("f32", "g22")),
        _perf("M4 GTS", "m4-gts", ("m4 gts", "gts"), "super",
              (_e("M4 GTS 3.0 S55", 2979, "petrol", 500, (2016, 2016)),), generations=("f32",)),
        _perf("M4 CSL", "m4-csl", ("m4 csl", "csl"), "super",
              (_e("M4 CSL 3.0 S58", 2993, "petrol", 550, (2022, 2023)),), generations=("g22",)),
    ),
    ("coupe", "convertible", "hatchback"), "exec",
)

# ── 5 Series ──────────────────────────────────────────────────────────────────

FIVE_SERIES = _bmw_model(
    "5 Series", "5-series", _series_aliases("5"),
    (
        _gen("e39", "E39", (1996, 2004), ("e39",), facelift=2000, engines=(
            _b("520i", 1991, 150, (1996, 2004)), _b("523i", 2494, 170, (1996, 2000)),
            _b("525i", 2494, 192, (2000, 2004)), _b("528i", 2793, 193, (1996, 2000)),
            _b("530i", 2979, 231, (2000, 2004)), _b("535i", 3498, 245, (1996, 2003)),
            _b("540i", 4398, 286, (1996, 2004)), _b("520d", 1951, 136, (2000, 2004)),
            _b("525d", 2497, 163, (2000, 2004)), _b("525tds", 2497, 143, (1996, 2000)),
            _b("530d", 2926, 193, (1998, 2004)))),
        _gen("e60", "E60", (2003, 2010), ("e60", "e61"), facelift=2007, engines=(
            _b("520i", 1995, 170, (2003, 2010)), _b("523i", 2497, 190, (2005, 2010)),
            _b("525i", 2497, 218, (2003, 2010)), _b("530i", 2996, 272, (2003, 2010)),
            _b("540i", 4000, 306, (2005, 2010)), _b("545i", 4398, 333, (2003, 2005)),
            _b("550i", 4799, 367, (2005, 2010)), _b("520d", 1995, 177, (2005, 2010)),
            _b("525d", 2993, 197, (2004, 2010)), _b("530d", 2993, 235, (2003, 2010)),
            _b("535d", 2993, 286, (2004, 2010)))),
        _gen("f10", "F10", (2010, 2017), ("f10", "f11", "f18"), facelift=2013, engines=(
            _b("520i", 1997, 184, (2011, 2017)), _b("523i", 2996, 204, (2010, 2011)),
            _b("528i", 1997, 245, (2010, 2016)), _b("535i", 2979, 306, (2010, 2016)),
            _b("550i", 4395, 449, (2010, 2016)), _b("518d", 1995, 150, (2013, 2017)),
            _b("520d", 1995, 190, (2010, 2017), extra=("520d efficientdynamics",)),
            _b("525d", 1995, 218, (2011, 2017)), _b("530d", 2993, 258, (2010, 2017)),
            _b("535d", 2993, 313, (2010, 2017)),
            _e("ActiveHybrid 5", 2979, "hybrid", 340, (2012, 2016), ("activehybrid 5", "active hybrid 5")))),
        _gen("g30", "G30", (2017, 2023), ("g30", "g31", "f90"), facelift=2020, engines=(
            _b("520i", 1998, 184, (2017, 2023)), _b("530i", 1998, 252, (2017, 2023)),
            _b("540i", 2998, 340, (2017, 2023)), _b("520d", 1995, 190, (2017, 2023)),
            _b("530d", 2993, 286, (2017, 2023)), _b("540d", 2993, 340, (2017, 2020)),
            _b("530e", 1998, 292, (2017, 2023)), _b("545e", 2998, 394, (2020, 2023)))),
        _gen("g60", "G60", (2023, 2027), ("g60", "g61", "g90"), engines=(
            _b("520i", 1998, 208, (2023, 2027)), _b("520d", 1995, 197, (2023, 2027)),
            _b("530e", 1998, 299, (2024, 2027)), _b("550e", 2998, 489, (2024, 2027)))),
    ),
    (
        _perf("M550d", "m550d", ("m550d", "m550 d", "m 550d", "m550d xdrive"), "hot", (
            _e("M550d 3.0 Tri-Turbo", 2993, "diesel", 381, (2012, 2017), ("tri turbo",)),
            _e("M550d 3.0 Quad-Turbo", 2993, "diesel", 400, (2017, 2020), ("quad turbo",))),
              generations=("f10", "g30")),
        _perf("M550i", "m550i", ("m550i", "m550 i", "m 550i", "m550i xdrive"), "hot",
              (_e("M550i 4.4 V8", 4395, "petrol", 530, (2017, 2023)),), generations=("g30",)),
        _perf("M5", "m5", ("m5", "bmw m5", "m5 touring"), "super", (
            _e("M5 4.9 V8 S62", 4941, "petrol", 400, (1998, 2003), ("s62",)),
            _e("M5 5.0 V10 S85", 4999, "petrol", 507, (2005, 2010), ("s85", "v10")),
            _e("M5 4.4 V8 S63", 4395, "petrol", 560, (2011, 2016), ("s63",)),
            _e("M5 4.4 V8 xDrive", 4395, "petrol", 600, (2018, 2023)),
            _e("M5 4.4 V8 Hybrid", 4395, "plugin-hybrid", 727, (2024, 2027))),
              generations=("e39", "e60", "f10", "g30", "g60"), excludes=("competition", "comp", "m5 cs")),
        _perf("M5 Competition", "m5-competition", ("m5 competition", "m5 comp", "m5 competition pack"), "super", (
            _e("M5 Competition 4.4 S63", 4395, "petrol", 575, (2014, 2016)),
            _e("M5 Competition 4.4 xDrive", 4395, "petrol", 625, (2018, 2023))), generations=("f10", "g30")),
        _perf("M5 CS", "m5-cs", ("m5 cs",), "super",
              (_e("M5 CS 4.4 V8", 4395, "petrol", 635, (2021, 2022)),), generations=("g30",)),
    ),
    ("saloon", "estate"), "exec",
    excludes=("5 series gt", "gran turismo", "5 series gran turismo", "f07", "530d gt", "530 d gt",
              "535i gt", "535 i gt", "520d gt", "520 d gt", "535d gt", "535 d gt", "550i gt", "550 i gt"),
)

FIVE_SERIES_GT = _bmw_model(
    "5 Series Gran Turismo", "5-series-gt", ("5 series gt", "5 series gran turismo", "5 gt", "5gt"),
    (_gen("f07", "F07", (2009, 2017), ("f07",), facelift=2013, engines=(
        _e("520d GT", 1995, "diesel", 184, (2013, 2017), ("520d gt", "520 d gt")),
        _e("530d GT", 2993, "diesel", 258, (2009, 2017), ("530d gt", "530 d gt")),
        _e("535d GT", 2993, "diesel", 313, (2010, 2017), ("535d gt", "535 d gt")),
        _e("535i GT", 2979, "petrol", 306, (2009, 2017), ("535i gt", "535 i gt")),
        _e("550i GT", 4395, "petrol", 407, (2009, 2017), ("550i gt", "550 i gt")))),),
    (), ("hatchback",), "exec",
)

# ── 6 / 7 / 8 Series ──────────────────────────────────────────────────────────

SIX_SERIES = _bmw_model(
    "6 Series", "6-series", _series_aliases("6") + ("6 series gran coupe",),
    (
        _gen("e63", "E63", (2004, 2010), ("e63", "e64"), facelift=2007, engines=(
            _b("630i", 2996, 272, (2004, 2010), ci=True), _b("635d", 2993, 286, (2007, 2010)),
            _b("645ci", 4398, 333, (2004, 2005)), _b("650i", 4799, 367, (2005, 2010), ci=True))),
        _gen("f12", "F12", (2011, 2018), ("f12", "f13", "f06"), facelift=2015, engines=(
            _b("640i", 2979, 320, (2011, 2018)), _b("640d", 2993, 313, (2011, 2018)),
            _b("650i", 4395, 449, (2011, 2018)))),
    ),
    (
        _perf("M6", "m6", ("m6", "bmw m6", "m6 gran coupe", "m6 convertible"), "super", (
            _e("M6 5.0 V10", 4999, "petrol", 507, (2005, 2010), ("v10", "s85")),
            _e("M6 4.4 V8", 4395, "petrol", 560, (2012, 2018), ("s63",))),
              generations=("e63", "f12"), excludes=("competition", "comp")),
        _perf("M6 Competition", "m6-competition", ("m6 competition", "m6 comp", "m6 competition pack"), "super",
              (_e("M6 Competition 4.4 V8", 4395, "petrol", 600, (2014, 2018)),), generations=("f12",)),
    ),
    ("coupe", "convertible", "saloon"), "luxury",
    excludes=("6 series gt", "gran turismo", "6 series gran turismo", "g32", "630d gt", "630 d gt",
              "630i gt", "630 i gt", "640i gt", "640 i gt", "620d gt", "620 d gt", "640d gt", "640 d gt"),
)

SIX_SERIES_GT = _bmw_model(
    "6 Series Gran Turismo", "6-series-gt", ("6 series gt", "6 series gran turismo", "6 gt", "6gt"),
    (_gen("g32", "G32", (2017, 2023), ("g32",), facelift=2020, engines=(
        _e("620d GT", 1995, "diesel", 190, (2017, 2023), ("620d gt", "620 d gt")),
        _e("630d GT", 2993, "diesel", 265, (2017, 2023), ("630d gt", "630 d gt")),
        _e("640d GT", 2993, "diesel", 320, (2017, 2020), ("640d gt", "640 d gt")),
        _e("630i GT", 1998, "petrol", 258, (2017, 2023), ("630i gt", "630 i gt")),
        _e("640i GT", 2998, "petrol", 340, (2017, 2020), ("640i gt", "640 i gt")))),),
    (), ("hatchback",), "luxury",
)

SEVEN_SERIES = _bmw_model(
    "7 Series", "7-series", _series_aliases("7"),
    (
        _gen("e38", "E38", (1995, 2001), ("e38",), facelift=1998, engines=(
            _b("728i", 2793, 193, (1995, 2001), lwb=True), _b("735i", 3498, 238, (1996, 2001), lwb=True),
            _b("740i", 4398, 286, (1995, 2001), lwb=True), _b("750i", 5379, 326, (1995, 2001), lwb=True),
            _b("725tds", 2497, 143, (1996, 2001)), _b("730d", 2926, 193, (1998, 2001)),
            _b("740d", 3901, 245, (1999, 2001)))),
        _gen("e65", "E65", (2001, 2008), ("e65", "e66"), facelift=2005, engines=(
            _b("730i", 2996, 258, (2005, 2008), lwb=True), _b("735i", 3600, 272, (2001, 2005), lwb=True),
            _b("740i", 4000, 306, (2005, 2008), lwb=True), _b("745i", 4398, 333, (2001, 2005), lwb=True),
            _b("750i", 4799, 367, (2005, 2008), lwb=True), _b("760i", 5972, 445, (2003, 2008), lwb=True),
            _b("730d", 2993, 231, (2002, 2008), lwb=True), _b("745d", 4423, 300, (2005, 2008)))),
        _gen("f01", "F01", (2008, 2015), ("f01", "f02", "f04"), facelift=2012, engines=(
            _b("730d", 2993, 258, (2008, 2015), lwb=True), _b("740d", 2993, 313, (2009, 2015), lwb=True),
            _b("740i", 2979, 326, (2008, 2015), lwb=True), _b("750i", 4395, 449, (2008, 2015), lwb=True),
            _b("760i", 5972, 544, (2009, 2015), lwb=True),
            _e("ActiveHybrid 7", 2979, "hybrid", 354, (2010, 2015), ("activehybrid 7", "active hybrid 7")))),
        _gen("g11", "G11", (2015, 2022), ("g11", "g12"), facelift=2019, engines=(
            _b("725d", 1995, 231, (2016, 2019), lwb=True), _b("730d", 2993, 265, (2015, 2022), lwb=True),
            _b("740d", 2993, 340, (2016, 2022), lwb=True), _b("740i", 2998, 340, (2015, 2022), lwb=True),
            _b("750i", 4395, 530, (2015, 2022), lwb=True), _b("740e", 1998, 326, (2016, 2019), lwb=True),
            _b("745e", 2998, 394, (2019, 2022), lwb=True))),
        _gen("g70", "G70", (2022, 2027), ("g70",), engines=(
            _b("740d", 2993, 300, (2022, 2027)), _b("750e", 2998, 489, (2023, 2027)))),
    ),
    (
        _perf("M760Li", "m760li", ("m760li", "m760 li", "m760i", "m760 i", "m 760li", "m760li xdrive"), "super",
              (_e("M760Li 6.6 V12", 6592, "petrol", 609, (2016, 2022), ("v12",)),), generations=("g11",)),
        _perf("M760e", "m760e", ("m760e", "m760 e", "m760e xdrive"), "hot",
              (_e("M760e 3.0 Hybrid", 2998, "plugin-hybrid", 571, (2023, 2027)),), generations=("g70",)),
    ),
    ("saloon",), "luxury",
)

EIGHT_SERIES = _bmw_model(
    "8 Series", "8-series", _series_aliases("8") + ("8 series gran coupe",),
    (
        _gen("e31", "E31", (1990, 1999), ("e31",), engines=(
            _b("840ci", 4398, 286, (1993, 1999), extra=("840i",)), _b("850i", 4988, 300, (1990, 1994)),
            _b("850ci", 5379, 326, (1994, 1999)))),
        _gen("g14", "G14", (2018, 2027), ("g14", "g15", "g16", "f91", "f92", "f93"), facelift=2022, engines=(
            _b("840i", 2998, 340, (2019, 2027)), _b("840d", 2993, 320, (2018, 2023)))),
    ),
    (
        _perf("850CSi", "850csi", ("850csi", "850 csi"), "super",
              (_e("850CSi 5.6 V12", 5576, "petrol", 380, (1992, 1996), ("s70",)),), generations=("e31",)),
        _perf("M850i", "m850i", ("m850i", "m850 i", "m 850i", "m850i xdrive"), "hot",
              (_e("M850i 4.4 V8", 4395, "petrol", 530, (2018, 2027)),), generations=("g14",)),
        _perf("M8", "m8", ("m8", "bmw m8", "m8 gran coupe"), "super",
              (_e("M8 4.4 V8", 4395, "petrol", 600, (2019, 2022)),), generations=("g14",),
              excludes=("competition", "comp")),
        _perf("M8 Competition", "m8-competition", ("m8 competition", "m8 comp"), "super",
              (_e("M8 Competition 4.4 V8", 4395, "petrol", 625, (2019, 2027)),), generations=("g14",)),
    ),
    ("coupe", "convertible", "saloon"), "luxury",
)

# ── Z cars ────────────────────────────────────────────────────────────────────

Z3 = _bmw_model(
    "Z3", "z3", ("z3",),
    (_gen("e36-7", "E36/7", (1996, 2002), ("e36/7", "e36/8", "e367", "e368"), ("e36 7", "e36 8"), engines=(
        _e("1.8", 1895, "petrol", 115, (1996, 2002), ("z3 1.8",)),
        _e("1.9", 1895, "petrol", 140, (1996, 1999), ("z3 1.9",)),
        _e("2.0", 1991, "petrol", 150, (1999, 2000), ("z3 2.0",)),
        _e("2.2i", 2171, "petrol", 170, (2000, 2002), ("2.2i", "2.2 i")),
        _e("2.8", 2793, "petrol", 193, (1997, 2000), ("z3 2.8",)),
        _e("3.0i", 2979, "petrol", 231, (2000, 2002), ("3.0i", "3.0 i")))),),
    (
        _perf("M Roadster", "m-roadster", ("m roadster", "z3 m roadster", "z3m roadster", "z3m", "z3 m"), "super", (
            _e("M Roadster 3.2 S50", 3201, "petrol", 321, (1997, 2000), ("s50",)),
            _e("M Roadster 3.2 S54", 3246, "petrol", 325, (2001, 2002), ("s54",))),
              excludes=("m coupe",) + _M_SPORT_WORDS),
        _perf("M Coupe", "m-coupe", ("m coupe", "z3 m coupe", "z3m coupe"), "super", (
            _e("M Coupe 3.2 S50", 3201, "petrol", 321, (1998, 2000)),
            _e("M Coupe 3.2 S54", 3246, "petrol", 325, (2001, 2002))), excludes=_M_SPORT_WORDS),
    ),
    ("convertible", "coupe"), "sports",
)

Z4 = _bmw_model(
    "Z4", "z4", ("z4",),
    (
        _gen("e85", "E85", (2003, 2009), ("e85", "e86"), facelift=2006, engines=(
            _e("2.0i", 1995, "petrol", 150, (2005, 2009), ("2.0i", "2.0 i")),
            _e("2.2i", 2171, "petrol", 170, (2003, 2006), ("2.2i", "2.2 i")),
            _e("2.5i", 2494, "petrol", 192, (2003, 2006), ("2.5i", "2.5 i")),
            _e("2.5si", 2497, "petrol", 218, (2006, 2009), ("2.5si", "2.5 si")),
            _e("3.0i", 2979, "petrol", 231, (2003, 2006), ("3.0i", "3.0 i")),
            _e("3.0si", 2996, "petrol", 265, (2006, 2009), ("3.0si", "3.0 si")))),
        _gen("e89", "E89", (2009, 2016), ("e89",), facelift=2013, engines=(
            _bx("18i", 1997, 156, (2013, 2016), "s"), _bx("20i", 1997, 184, (2011, 2016), "s"),
            _bx("23i", 2497, 204, (2009, 2011), "s"), _bx("28i", 1997, 245, (2011, 2016), "s"),
            _bx("30i", 2996, 258, (2009, 2011), "s"), _bx("35i", 2979, 306, (2009, 2016), "s"),
            _bx("35is", 2979, 340, (2010, 2016), "s"))),
        _gen("g29", "G29", (2019, 2027), ("g29",), facelift=2022, engines=(
            _bx("20i", 1998, 197, (2019, 2027), "s"), _bx("30i", 1998, 258, (2019, 2027), "s"))),
    ),
    (
        _perf("Z4 M", "z4-m", ("z4 m roadster", "z4 m coupe", "z4m", "z4 m", "m roadster", "m coupe"), "super",
              (_e("Z4 M 3.2 S54", 3246, "petrol", 343, (2006, 2009), ("s54",)),), generations=("e85",),
              excludes=_M_SPORT_WORDS + ("m40i",)),
        _perf("M40i", "m40i", ("m40i", "m40 i", "z4 m40i"), "hot",
              (_e("M40i 3.0 B58", 2998, "petrol", 340, (2019, 2027), ("b58",)),), generations=("g29",)),
    ),
    ("convertible", "coupe"), "sports",
)

Z8 = _bmw_model(
    "Z8", "z8", ("z8",),
    (_gen("e52", "E52", (2000, 2003), ("e52",), engines=(_e("4.9 V8", 4941, "petrol", 400, (2000, 2003), ("s62",)),)),),
    (), ("convertible",), "sports",
)


# ── X models ──────────────────────────────────────────────────────────────────

def _m_perf(code, ps_engines, gens, perf="hot", fuel=None) -> Trim:
    """BMW M Performance trim of an X model: 'M40d' → aliases 'm40d', 'm40 d', 'x3 m40d'…"""
    c = code.lower()
    num, suf = re.fullmatch(r"m(\d{2})([a-z]*)", c).groups()
    al = [c, f"m{num} {suf}".strip(), f"m {num}{suf}", f"{c} xdrive"]
    return _perf(code, c, al, perf, ps_engines, generations=gens)


def _x_m(model_code, engines_comp, gens):
    """X3 M / X5 M style super trims: base and Competition."""
    mc = model_code.lower()
    base, comp = engines_comp
    trims = [_perf(f"{model_code} M", f"{mc}-m", (f"{mc} m", f"{mc}m", f"bmw {mc} m"), "super", base,
                   generations=gens, excludes=_XM_EXCL + ("competition", "comp"))]
    if comp:
        trims.append(_perf(f"{model_code} M Competition", f"{mc}-m-competition",
                           (f"{mc} m competition", f"{mc}m competition", f"{mc} m comp", f"{mc}m comp"),
                           "super", comp, generations=gens, excludes=_M_SPORT_WORDS))
    return tuple(trims)


X1 = _bmw_model(
    "X1", "x1", ("x1",),
    (
        _gen("e84", "E84", (2009, 2015), ("e84",), facelift=2012, engines=(
            _bx("18i", 1995, 150, (2010, 2015), "sx"), _bx("20i", 1997, 184, (2012, 2015), "sx"),
            _bx("28i", 1997, 245, (2012, 2015)), _bx("16d", 1995, 116, (2012, 2015), "s"),
            _bx("18d", 1995, 143, (2009, 2015), "sx"), _bx("20d", 1995, 184, (2009, 2015), "sx"),
            _bx("23d", 1995, 218, (2010, 2015)), _bx("25d", 1995, 218, (2012, 2015)))),
        _gen("f48", "F48", (2015, 2022), ("f48",), facelift=2019, engines=(
            _bx("18i", 1499, 140, (2015, 2022), "sx"), _bx("20i", 1998, 192, (2015, 2022), "sx"),
            _bx("25i", 1998, 231, (2015, 2019)), _bx("16d", 1496, 116, (2015, 2020), "s"),
            _bx("18d", 1995, 150, (2015, 2022), "sx"), _bx("20d", 1995, 190, (2015, 2022), "sx"),
            _bx("25d", 1995, 231, (2015, 2020)), _bx("25e", 1499, 220, (2020, 2022)))),
        _gen("u11", "U11", (2022, 2027), ("u11",), engines=(
            _bx("18i", 1499, 136, (2022, 2027), "s"), _bx("20i", 1499, 170, (2023, 2027), "s"),
            _bx("23i", 1998, 218, (2022, 2025)), _bx("18d", 1995, 150, (2022, 2027), "s"),
            _bx("23d", 1995, 211, (2022, 2025)), _bx("25e", 1499, 245, (2022, 2027)),
            _bx("30e", 1499, 326, (2022, 2027)))),
    ),
    (_m_perf("M35i", (_e("M35i 2.0", 1998, "petrol", 300, (2023, 2027)),), ("u11",)),),
    ("suv",), "suv", excludes=("ix1",), x=True,
)

X2 = _bmw_model(
    "X2", "x2", ("x2",),
    (
        _gen("f39", "F39", (2018, 2023), ("f39",), engines=(
            _bx("18i", 1499, 140, (2018, 2023), "s"), _bx("20i", 1998, 192, (2018, 2023), "sx"),
            _bx("18d", 1995, 150, (2018, 2023), "sx"), _bx("20d", 1995, 190, (2018, 2023), "x"),
            _bx("25d", 1995, 231, (2018, 2020)), _bx("25e", 1499, 220, (2020, 2023)))),
        _gen("u10", "U10", (2024, 2027), ("u10",), engines=(
            _bx("20i", 1499, 170, (2024, 2027), "s"), _bx("20d", 1995, 163, (2024, 2027), "x"))),
    ),
    (_m_perf("M35i", (_e("M35i 2.0 F39", 1998, "petrol", 306, (2018, 2023)),
                      _e("M35i 2.0 U10", 1998, "petrol", 300, (2024, 2027))), ("f39", "u10")),),
    ("suv",), "suv", excludes=("ix2",), x=True,
)

X3 = _bmw_model(
    "X3", "x3", ("x3",),
    (
        _gen("e83", "E83", (2004, 2010), ("e83",), facelift=2007, engines=(
            _e("2.0i", 1995, "petrol", 150, (2004, 2010), ("2.0i", "2.0 i")),
            _e("2.5i", 2494, "petrol", 192, (2004, 2006), ("2.5i", "2.5 i", "2.5si", "2.5 si")),
            _e("3.0i", 2979, "petrol", 231, (2004, 2006), ("3.0i", "3.0 i")),
            _e("3.0si", 2996, "petrol", 272, (2006, 2010), ("3.0si", "3.0 si", "xdrive30i")),
            _e("2.0d", 1995, "diesel", 177, (2004, 2010), ("2.0d", "2.0 d", "xdrive20d", "xdrive 20d", "20d")),
            _e("3.0d", 2993, "diesel", 218, (2004, 2010), ("3.0d", "3.0 d", "xdrive30d", "xdrive 30d", "30d")),
            _e("3.0sd", 2993, "diesel", 286, (2006, 2010), ("3.0sd", "3.0 sd", "xdrive35d", "35d")))),
        _gen("f25", "F25", (2010, 2017), ("f25",), facelift=2014, engines=(
            _bx("20i", 1997, 184, (2011, 2017)), _bx("28i", 1997, 245, (2011, 2016)),
            _bx("35i", 2979, 306, (2010, 2016)), _bx("18d", 1995, 150, (2012, 2017), "s"),
            _bx("20d", 1995, 190, (2010, 2017), "xs"), _bx("30d", 2993, 258, (2011, 2017)),
            _bx("35d", 2993, 313, (2011, 2017)))),
        _gen("g01", "G01", (2017, 2024), ("g01", "f97"), facelift=2021, engines=(
            _bx("20i", 1998, 184, (2017, 2024)), _bx("30i", 1998, 252, (2017, 2021)),
            _bx("18d", 1995, 150, (2018, 2021), "s"), _bx("20d", 1995, 190, (2017, 2024)),
            _bx("30d", 2993, 286, (2017, 2024)), _bx("30e", 1998, 292, (2020, 2024)))),
        _gen("g45", "G45", (2024, 2027), ("g45",), engines=(
            _e("xDrive20", 1998, "hybrid", 208, (2024, 2027), ("xdrive20", "xdrive 20", "20 xdrive")),
            _bx("20d", 1995, 197, (2024, 2027)), _bx("30e", 1998, 299, (2024, 2027)))),
    ),
    (
        _m_perf("M40i", (_e("M40i 3.0 B58", 2998, "petrol", 360, (2017, 2024), ("b58",)),), ("g01",)),
        _m_perf("M40d", (_e("M40d 3.0", 2993, "diesel", 340, (2018, 2024)),), ("g01",)),
        _m_perf("M50", (_e("M50 3.0", 2998, "hybrid", 398, (2024, 2027)),), ("g45",)),
    ) + _x_m("X3", ((_e("X3 M 3.0 S58", 2993, "petrol", 480, (2019, 2024), ("s58",)),),
                    (_e("X3 M Competition 3.0 S58", 2993, "petrol", 510, (2019, 2024)),)), ("g01",)),
    ("suv",), "suv", excludes=("ix3",), x=True,
)

X4 = _bmw_model(
    "X4", "x4", ("x4",),
    (
        _gen("f26", "F26", (2014, 2018), ("f26",), engines=(
            _bx("20i", 1997, 184, (2014, 2018)), _bx("28i", 1997, 245, (2014, 2016)),
            _bx("35i", 2979, 306, (2014, 2016)), _bx("20d", 1995, 190, (2014, 2018)),
            _bx("30d", 2993, 258, (2014, 2018)), _bx("35d", 2993, 313, (2014, 2018)))),
        _gen("g02", "G02", (2018, 2027), ("g02", "f98"), facelift=2021, engines=(
            _bx("20i", 1998, 184, (2018, 2025)), _bx("30i", 1998, 252, (2018, 2021)),
            _bx("20d", 1995, 190, (2018, 2025)), _bx("30d", 2993, 286, (2018, 2025)))),
    ),
    (
        _m_perf("M40i", (_e("M40i 3.0 N55", 2979, "petrol", 360, (2016, 2018), ("n55",)),
                         _e("M40i 3.0 B58", 2998, "petrol", 360, (2018, 2025), ("b58",))), ("f26", "g02")),
        _m_perf("M40d", (_e("M40d 3.0", 2993, "diesel", 340, (2018, 2025)),), ("g02",)),
    ) + _x_m("X4", ((_e("X4 M 3.0 S58", 2993, "petrol", 480, (2019, 2025), ("s58",)),),
                    (_e("X4 M Competition 3.0 S58", 2993, "petrol", 510, (2019, 2025)),)), ("g02",)),
    ("suv",), "suv", x=True,
)

X5 = _bmw_model(
    "X5", "x5", ("x5",),
    (
        _gen("e53", "E53", (2000, 2006), ("e53",), facelift=2003, engines=(
            _e("3.0i", 2979, "petrol", 231, (2000, 2006), ("3.0i", "3.0 i")),
            _e("4.4i", 4398, "petrol", 320, (2000, 2006), ("4.4i", "4.4 i")),
            _e("4.6is", 4619, "petrol", 347, (2002, 2003), ("4.6is", "4.6 is")),
            _e("4.8is", 4799, "petrol", 360, (2004, 2006), ("4.8is", "4.8 is")),
            _e("3.0d", 2926, "diesel", 218, (2001, 2006), ("3.0d", "3.0 d", "30d")))),
        _gen("e70", "E70", (2007, 2013), ("e70",), facelift=2010, engines=(
            _bx("30d", 2993, 245, (2007, 2013), extra=("3.0d", "3.0 d")),
            _bx("35d", 2993, 286, (2008, 2010), extra=("3.0sd", "3.0 sd")),
            _bx("40d", 2993, 306, (2010, 2013)), _bx("30i", 2996, 272, (2007, 2010), extra=("3.0si",)),
            _bx("35i", 2979, 306, (2010, 2013)), _bx("48i", 4799, 355, (2007, 2010), extra=("4.8i",)),
            _bx("50i", 4395, 407, (2010, 2013)))),
        _gen("f15", "F15", (2013, 2018), ("f15", "f85"), engines=(
            _bx("25d", 1995, 231, (2013, 2018), "sx"), _bx("30d", 2993, 258, (2013, 2018)),
            _bx("40d", 2993, 313, (2013, 2018)), _bx("35i", 2979, 306, (2013, 2018)),
            _bx("50i", 4395, 450, (2013, 2018)), _bx("40e", 1997, 313, (2015, 2018)))),
        _gen("g05", "G05", (2018, 2027), ("g05", "f95"), facelift=2023, engines=(
            _bx("30d", 2993, 298, (2018, 2027)), _bx("40d", 2993, 352, (2019, 2027)),
            _bx("40i", 2998, 381, (2018, 2027)), _bx("45e", 2998, 394, (2019, 2023)),
            _bx("50e", 2998, 489, (2023, 2027)))),
    ),
    (
        _m_perf("M50d", (_e("M50d 3.0 Tri-Turbo", 2993, "diesel", 381, (2012, 2018), ("tri turbo",)),
                         _e("M50d 3.0 Quad-Turbo", 2993, "diesel", 400, (2018, 2020), ("quad turbo",))),
                ("e70", "f15", "g05")),
        _m_perf("M50i", (_e("M50i 4.4 V8", 4395, "petrol", 530, (2020, 2023)),), ("g05",)),
        _m_perf("M60i", (_e("M60i 4.4 V8", 4395, "hybrid", 530, (2023, 2027)),), ("g05",)),
    ) + _x_m("X5", ((_e("X5 M 4.4 V8 E70", 4395, "petrol", 555, (2009, 2013)),
                     _e("X5 M 4.4 V8 F85", 4395, "petrol", 575, (2015, 2018)),
                     _e("X5 M 4.4 V8 F95", 4395, "petrol", 600, (2020, 2023))),
                    (_e("X5 M Competition 4.4 V8", 4395, "petrol", 625, (2020, 2027)),)), ("e70", "f15", "g05")),
    ("suv",), "suv", x=True,
)

X6 = _bmw_model(
    "X6", "x6", ("x6",),
    (
        _gen("e71", "E71", (2008, 2014), ("e71", "e72"), facelift=2012, engines=(
            _bx("30d", 2993, 245, (2008, 2014)), _bx("35d", 2993, 286, (2008, 2010)),
            _bx("40d", 2993, 306, (2010, 2014)), _bx("35i", 2979, 306, (2008, 2014)),
            _bx("50i", 4395, 407, (2008, 2014)),
            _e("ActiveHybrid X6", 4395, "hybrid", 485, (2010, 2011), ("activehybrid x6", "active hybrid x6")))),
        _gen("f16", "F16", (2014, 2019), ("f16", "f86"), engines=(
            _bx("30d", 2993, 258, (2014, 2019)), _bx("40d", 2993, 313, (2014, 2019)),
            _bx("35i", 2979, 306, (2014, 2019)), _bx("50i", 4395, 450, (2014, 2019)))),
        _gen("g06", "G06", (2019, 2027), ("g06", "f96"), facelift=2023, engines=(
            _bx("30d", 2993, 298, (2019, 2027)), _bx("40d", 2993, 352, (2019, 2023)),
            _bx("40i", 2998, 381, (2019, 2027)))),
    ),
    (
        _m_perf("M50d", (_e("M50d 3.0 Tri-Turbo", 2993, "diesel", 381, (2012, 2019)),
                         _e("M50d 3.0 Quad-Turbo", 2993, "diesel", 400, (2019, 2020))), ("e71", "f16", "g06")),
        _m_perf("M50i", (_e("M50i 4.4 V8", 4395, "petrol", 530, (2020, 2023)),), ("g06",)),
        _m_perf("M60i", (_e("M60i 4.4 V8", 4395, "hybrid", 530, (2023, 2027)),), ("g06",)),
    ) + _x_m("X6", ((_e("X6 M 4.4 V8 E71", 4395, "petrol", 555, (2009, 2014)),
                     _e("X6 M 4.4 V8 F86", 4395, "petrol", 575, (2015, 2019)),
                     _e("X6 M 4.4 V8 F96", 4395, "petrol", 600, (2020, 2023))),
                    (_e("X6 M Competition 4.4 V8", 4395, "petrol", 625, (2020, 2027)),)), ("e71", "f16", "g06")),
    ("suv", "coupe"), "suv", x=True,
)

X7 = _bmw_model(
    "X7", "x7", ("x7",),
    (_gen("g07", "G07", (2019, 2027), ("g07",), facelift=2022, engines=(
        _bx("30d", 2993, 298, (2019, 2022)), _bx("40d", 2993, 352, (2019, 2027)),
        _bx("40i", 2998, 381, (2019, 2027)))),),
    (
        _m_perf("M50d", (_e("M50d 3.0 Quad-Turbo", 2993, "diesel", 400, (2019, 2020)),), ("g07",)),
        _m_perf("M50i", (_e("M50i 4.4 V8", 4395, "petrol", 530, (2020, 2022)),), ("g07",)),
        _m_perf("M60i", (_e("M60i 4.4 V8", 4395, "hybrid", 530, (2022, 2027)),), ("g07",)),
    ),
    ("suv",), "suv", x=True,
)

XM = _bmw_model(
    "XM", "xm", ("xm", "bmw xm"),
    (_gen("g09", "G09", (2023, 2027), ("g09",), engines=(
        _e("XM 4.4 V8 Hybrid", 4395, "plugin-hybrid", 653, (2023, 2027)),)),),
    (_perf("XM Label Red", "label-red", ("label red", "xm label red", "xm label"), "super",
           (_e("XM Label Red 4.4 V8 Hybrid", 4395, "plugin-hybrid", 748, (2023, 2027)),)),),
    ("suv",), "suv",
)

# ── BMW i (electric / plug-in) ────────────────────────────────────────────────

I3 = _bmw_model(
    "i3", "i3", ("i3", "bmw i3"),
    (_gen("i01", "I01", (2013, 2022), ("i01",), facelift=2018, engines=(
        _ev("i3 60Ah", 170, (2013, 2016), ("60ah", "60 ah", "22kwh", "22 kwh")),
        _ev("i3 94Ah", 170, (2016, 2018), ("94ah", "94 ah", "33kwh", "33 kwh")),
        _ev("i3 120Ah", 170, (2018, 2022), ("120ah", "120 ah", "42kwh", "42 kwh")),
        _e("i3 Range Extender", 647, "plugin-hybrid", 170, (2013, 2018),
           ("range extender", "rex", "i3 rex", "i3 range extender")))),),
    (
        _std("i3s", "i3s", ("i3s", "i3 s"), tier=3, performance="warm"),
        _std("Standard", "standard", ("standard", "atelier"), tier=2),
        _std("Loft", "loft", ("loft",), tier=3),
        _std("Lodge", "lodge", ("lodge",), tier=3),
        _std("Suite", "suite", ("suite",), tier=3),
    ),
    ("hatchback",), "supermini",
)

I4 = _bmw_model(
    "i4", "i4", ("i4", "bmw i4"),
    (_gen("g26", "G26", (2021, 2027), ("g26",), facelift=2024, engines=(
        _ev("eDrive35", 286, (2022, 2027), ("edrive35", "edrive 35")),
        _ev("eDrive40", 340, (2021, 2027), ("edrive40", "edrive 40")),
        _ev("xDrive40", 401, (2024, 2027), ("xdrive40", "xdrive 40")))),),
    (_perf("M50", "m50", ("m50", "i4 m50", "m50 xdrive"), "hot", (_ev("i4 M50", 544, (2021, 2024)),)),
     _perf("M60", "m60", ("m60", "i4 m60", "m60 xdrive"), "hot", (_ev("i4 M60", 601, (2024, 2027)),))),
    ("hatchback",), "exec",
)

I5 = _bmw_model(
    "i5", "i5", ("i5", "bmw i5"),
    (_gen("g60", "G60", (2023, 2027), ("g60", "g61"), engines=(
        _ev("eDrive40", 340, (2023, 2027), ("edrive40", "edrive 40")),
        _ev("xDrive40", 394, (2024, 2027), ("xdrive40", "xdrive 40")))),),
    (_perf("M60", "m60", ("m60", "i5 m60", "m60 xdrive"), "hot", (_ev("i5 M60", 601, (2023, 2027)),)),),
    ("saloon", "estate"), "exec",
)

I7 = _bmw_model(
    "i7", "i7", ("i7", "bmw i7"),
    (_gen("g70", "G70", (2022, 2027), ("g70",), engines=(
        _ev("xDrive60", 544, (2022, 2027), ("xdrive60", "xdrive 60")),
        _ev("eDrive50", 455, (2023, 2027), ("edrive50", "edrive 50")))),),
    (_perf("M70", "m70", ("m70", "i7 m70", "m70 xdrive"), "super", (_ev("i7 M70", 660, (2023, 2027)),)),),
    ("saloon",), "luxury",
)

I8 = _bmw_model(
    "i8", "i8", ("i8", "bmw i8"),
    (_gen("i12", "I12", (2014, 2020), ("i12", "i15"), facelift=2018, engines=(
        _e("i8 1.5 Hybrid", 1499, "plugin-hybrid", 362, (2014, 2020)),)),),
    (), ("coupe", "convertible"), "sports",
)

IX = _bmw_model(
    "iX", "ix", ("ix", "bmw ix"),
    (_gen("i20", "I20", (2021, 2027), ("i20",), facelift=2025, engines=(
        _ev("xDrive40", 326, (2021, 2025), ("xdrive40", "xdrive 40")),
        _ev("xDrive45", 408, (2025, 2027), ("xdrive45", "xdrive 45")),
        _ev("xDrive50", 523, (2021, 2025), ("xdrive50", "xdrive 50")),
        _ev("xDrive60", 544, (2025, 2027), ("xdrive60", "xdrive 60")))),),
    (_perf("M60", "m60", ("m60", "ix m60"), "hot", (_ev("iX M60", 619, (2022, 2025)),)),
     _perf("M70", "m70", ("m70", "ix m70"), "hot", (_ev("iX M70", 659, (2025, 2027)),))),
    ("suv",), "suv",
)

IX1 = _bmw_model(
    "iX1", "ix1", ("ix1", "bmw ix1"),
    (_gen("u11", "U11", (2022, 2027), ("u11",), engines=(
        _ev("eDrive20", 204, (2023, 2027), ("edrive20", "edrive 20")),
        _ev("xDrive30", 313, (2022, 2027), ("xdrive30", "xdrive 30")))),),
    (), ("suv",), "suv", x=True,
)

IX2 = _bmw_model(
    "iX2", "ix2", ("ix2", "bmw ix2"),
    (_gen("u10", "U10", (2024, 2027), ("u10",), engines=(
        _ev("eDrive20", 204, (2024, 2027), ("edrive20", "edrive 20")),
        _ev("xDrive30", 313, (2024, 2027), ("xdrive30", "xdrive 30")))),),
    (), ("suv",), "suv",
)

IX3 = _bmw_model(
    "iX3", "ix3", ("ix3", "bmw ix3"),
    (
        _gen("g08", "G08", (2021, 2025), ("g08",), facelift=2022, engines=(_ev("iX3 286", 286, (2021, 2025)),)),
        _gen("na5", "NA5", (2025, 2027), ("na5",), ("neue klasse",), engines=(
            _ev("iX3 50 xDrive", 469, (2025, 2027), ("50 xdrive",)),)),
    ),
    (), ("suv",), "suv", x=True,
)

BMW_MODELS = (
    ONE_SERIES, TWO_SERIES, TWO_SERIES_ACTIVE_TOURER, TWO_SERIES_GRAN_TOURER, TWO_SERIES_GRAN_COUPE,
    THREE_SERIES, THREE_SERIES_GT, FOUR_SERIES, FIVE_SERIES, FIVE_SERIES_GT, SIX_SERIES, SIX_SERIES_GT,
    SEVEN_SERIES, EIGHT_SERIES, Z3, Z4, Z8, X1, X2, X3, X4, X5, X6, X7, XM,
    I3, I4, I5, I7, I8, IX, IX1, IX2, IX3,
)


# ═════════════════════════════════════════════════════════════════════════════
# Alpina (its own make: BMW-based, priced well above the BMW it is built on)
# ═════════════════════════════════════════════════════════════════════════════

_ALPINA_TRIMS = (
    _std("Biturbo", "biturbo", ("biturbo", "bi turbo", "bi-turbo"), tier=3),
    _std("Edition", "edition", ("edition 99", "edition 50", "anniversary edition"), tier=4),
    _std("Lang", "lang", ("lang", "lwb"), tier=3),
)


def _alpina(name, gens, body, segment, trims=()) -> Model:
    code = name.lower()
    return Model(name=name, slug=code.replace(" ", "-"),
                 aliases=_uniq((code, code.replace(" ", ""), f"alpina {code}")),
                 generations=tuple(gens), trims=tuple(trims) + _ALPINA_TRIMS, body_types=body, segment=segment)


ALPINA_MODELS = (
    _alpina("B3", (
        _gen("e46", "E46", (2000, 2006), ("e46",), engines=(
            _e("B3 3.3", 3300, "petrol", 280, (2000, 2002)), _e("B3 S 3.4", 3400, "petrol", 305, (2002, 2006)))),
        _gen("e90", "E90", (2007, 2013), ("e90", "e91", "e92", "e93"), engines=(
            _e("B3 Biturbo 3.0", 2979, "petrol", 360, (2007, 2013)),
            _e("B3 S Biturbo 3.0", 2979, "petrol", 400, (2010, 2013)))),
        _gen("f30", "F30", (2013, 2019), ("f30", "f31"), engines=(
            _e("B3 Biturbo 3.0 F30", 2979, "petrol", 410, (2013, 2019)),)),
        _gen("g20", "G20", (2019, 2027), ("g20", "g21"), engines=(
            _e("B3 3.0 G20", 2993, "petrol", 462, (2019, 2027)),)),
    ), ("saloon", "estate", "coupe", "convertible"), "exec",
        (_std("B3 S", "b3-s", ("b3 s", "b3s"), tier=4),)),
    _alpina("B4", (
        _gen("f32", "F32", (2014, 2020), ("f32", "f33", "f36"), engines=(
            _e("B4 Biturbo 3.0", 2979, "petrol", 410, (2014, 2020)),)),
        _gen("g22", "G22", (2021, 2027), ("g22", "g23", "g26"), engines=(
            _e("B4 Gran Coupe 3.0", 2993, "petrol", 495, (2021, 2027)),)),
    ), ("coupe", "convertible", "hatchback"), "exec", (_std("B4 S", "b4-s", ("b4 s", "b4s"), tier=4),)),
    _alpina("B5", (
        _gen("e60", "E60", (2005, 2010), ("e60", "e61"), engines=(_e("B5 4.4 V8", 4398, "petrol", 500, (2005, 2010)),)),
        _gen("f10", "F10", (2010, 2017), ("f10", "f11"), engines=(_e("B5 Biturbo 4.4", 4395, "petrol", 540, (2010, 2017)),)),
        _gen("g30", "G30", (2017, 2023), ("g30", "g31"), engines=(_e("B5 Biturbo 4.4 G30", 4395, "petrol", 608, (2017, 2023)),)),
    ), ("saloon", "estate"), "exec"),
    _alpina("B6", (
        _gen("e63", "E63", (2005, 2010), ("e63", "e64"), engines=(_e("B6 4.4 V8", 4398, "petrol", 500, (2005, 2010)),)),
        _gen("f12", "F12", (2011, 2018), ("f12", "f13", "f06"), engines=(_e("B6 Biturbo 4.4", 4395, "petrol", 540, (2011, 2018)),)),
    ), ("coupe", "convertible", "saloon"), "luxury"),
    _alpina("B7", (
        _gen("e65", "E65", (2003, 2008), ("e65", "e66"), engines=(_e("B7 4.4 V8", 4398, "petrol", 500, (2003, 2008)),)),
        _gen("f01", "F01", (2010, 2015), ("f01", "f02"), engines=(_e("B7 Biturbo 4.4", 4395, "petrol", 507, (2010, 2015)),)),
        _gen("g11", "G11", (2016, 2022), ("g11", "g12"), engines=(_e("B7 4.4 G11", 4395, "petrol", 608, (2016, 2022)),)),
    ), ("saloon",), "luxury"),
    _alpina("B8", (_gen("g14", "G14", (2021, 2027), ("g16",), engines=(
        _e("B8 Gran Coupe 4.4", 4395, "petrol", 621, (2021, 2027)),)),), ("saloon",), "luxury"),
    _alpina("B10", (_gen("e39", "E39", (1997, 2004), ("e39",), engines=(
        _e("B10 3.3", 3300, "petrol", 280, (1997, 2004)), _e("B10 V8 4.6", 4619, "petrol", 340, (1997, 2004)))),),
        ("saloon", "estate"), "exec"),
    _alpina("B12", (_gen("e38", "E38", (1995, 2001), ("e38",), engines=(
        _e("B12 5.7 V12", 5646, "petrol", 387, (1995, 2001)),)),), ("saloon",), "luxury"),
    _alpina("D3", (
        _gen("e90", "E90", (2005, 2012), ("e90", "e91", "e92"), engines=(_e("D3 2.0 Biturbo", 1995, "diesel", 214, (2005, 2012)),)),
        _gen("f30", "F30", (2013, 2019), ("f30", "f31"), engines=(_e("D3 Biturbo 3.0", 2993, "diesel", 350, (2013, 2019)),)),
        _gen("g20", "G20", (2020, 2027), ("g20", "g21"), engines=(_e("D3 S 3.0", 2993, "diesel", 355, (2020, 2027)),)),
    ), ("saloon", "estate"), "exec"),
    _alpina("D4", (_gen("f32", "F32", (2014, 2020), ("f32", "f33", "f36"), engines=(
        _e("D4 Biturbo 3.0", 2993, "diesel", 350, (2014, 2020)),)),), ("coupe", "convertible"), "exec"),
    _alpina("D5", (
        _gen("f10", "F10", (2014, 2017), ("f10", "f11"), engines=(_e("D5 Biturbo 3.0", 2993, "diesel", 350, (2014, 2017)),)),
        _gen("g30", "G30", (2017, 2023), ("g30", "g31"), engines=(_e("D5 S 3.0", 2993, "diesel", 408, (2017, 2023)),)),
    ), ("saloon", "estate"), "exec"),
    _alpina("XD3", (
        _gen("f25", "F25", (2013, 2017), ("f25",), engines=(_e("XD3 Biturbo 3.0", 2993, "diesel", 350, (2013, 2017)),)),
        _gen("g01", "G01", (2018, 2024), ("g01",), engines=(_e("XD3 3.0 G01", 2993, "diesel", 388, (2018, 2024)),)),
    ), ("suv",), "suv"),
    _alpina("XD4", (_gen("g02", "G02", (2018, 2024), ("g02",), engines=(
        _e("XD4 3.0", 2993, "diesel", 388, (2018, 2024)),)),), ("suv",), "suv"),
    _alpina("XB7", (_gen("g07", "G07", (2020, 2027), ("g07",), engines=(
        _e("XB7 4.4 V8", 4395, "petrol", 621, (2020, 2027)),)),), ("suv",), "suv"),
    _alpina("Roadster", (
        _gen("e52", "Z8", (2003, 2003), ("e52",), ("z8", "v8 roadster"), engines=(
            _e("Roadster V8 4.8", 4837, "petrol", 381, (2003, 2003)),)),
        _gen("e85", "Z4", (2006, 2008), ("e85",), ("roadster s", "z4"), engines=(
            _e("Roadster S 3.4", 3400, "petrol", 300, (2006, 2008)),)),
    ), ("convertible",), "sports"),
)


# ═════════════════════════════════════════════════════════════════════════════
# Mini
# ═════════════════════════════════════════════════════════════════════════════

# Engines, by generation / model family.
_R50_ONE = _e("One 1.6 R50", 1598, "petrol", 90, (2001, 2006), ("one 1.6",))
_R50_ONE_D = _e("One D 1.4 R50", 1364, "diesel", 88, (2003, 2006), ("one d 1.4", "1.4 d"))
_R50_COOPER = _e("Cooper 1.6 R50", 1598, "petrol", 115, (2001, 2006), ("cooper 1.6",))
_R53_COOPER_S = _e("Cooper S 1.6 Supercharged", 1598, "petrol", 170, (2002, 2006), ("supercharged", "w11"))
_R53_JCW = _e("JCW 1.6 Supercharged", 1598, "petrol", 210, (2003, 2006), ("jcw supercharged",))
_R53_GP = _e("GP 1.6 Supercharged", 1598, "petrol", 218, (2006, 2006))
_R56_ONE = _e("One 1.4 R56", 1397, "petrol", 95, (2007, 2014), ("one 1.4",))
_R56_FIRST = _e("First 1.4", 1397, "petrol", 75, (2009, 2010), ("first 1.4",))
_R56_COOPER = _e("Cooper 1.6 R56", 1598, "petrol", 122, (2006, 2014), ("cooper 1.6",))
_R56_ONE_D = _e("One D 1.6 R56", 1598, "diesel", 90, (2009, 2014), ("one d 1.6",))
_R56_COOPER_D = _e("Cooper D 1.6 R56", 1598, "diesel", 112, (2007, 2014), ("cooper d 1.6",))
_R56_COOPER_S = _e("Cooper S 1.6 Turbo", 1598, "petrol", 184, (2006, 2014), ("n14", "n18", "1.6 turbo"))
_R56_COOPER_SD = _e("Cooper SD 2.0 R56", 1995, "diesel", 143, (2011, 2014), ("cooper sd 2.0",))
_R56_JCW = _e("JCW 1.6 Turbo", 1598, "petrol", 211, (2008, 2014))
_R56_GP = _e("GP 1.6 Turbo", 1598, "petrol", 218, (2012, 2013))
_F56_ONE = _e("One 1.2/1.5 F56", 1499, "petrol", 102, (2014, 2024), ("one 1.2", "one 1.5"))
_F56_FIRST = _e("First 1.2", 1198, "petrol", 75, (2014, 2016), ("first 1.2",))
_F56_ONE_D = _e("One D 1.5 F56", 1496, "diesel", 95, (2014, 2018), ("one d 1.5",))
_F56_COOPER = _e("Cooper 1.5 F56", 1499, "petrol", 136, (2014, 2024), ("cooper 1.5",))
_F56_COOPER_D = _e("Cooper D 1.5 F56", 1496, "diesel", 116, (2014, 2018), ("cooper d 1.5",))
_F56_COOPER_S = _e("Cooper S 2.0 F56", 1998, "petrol", 192, (2014, 2024), ("cooper s 2.0",))
_F56_COOPER_SD = _e("Cooper SD 2.0 F56", 1995, "diesel", 170, (2014, 2018), ("cooper sd 2.0",))
_F56_COOPER_SE = _ev("Cooper SE F56", 184, (2020, 2024), ("mini electric", "cooper electric", "32.6kwh"))
_F56_JCW = _e("JCW 2.0 F56", 1998, "petrol", 231, (2015, 2024))
_F56_GP = _e("GP 2.0 F56", 1998, "petrol", 306, (2020, 2021))
_F66_COOPER = _e("Cooper C 1.5", 1499, "petrol", 156, (2024, 2027), ("cooper c",))
_F66_COOPER_S = _e("Cooper S 2.0 F66", 1998, "petrol", 204, (2024, 2027))
_F66_JCW = _e("JCW 2.0 F66", 1998, "petrol", 231, (2024, 2027))
_J01_COOPER_E = _ev("Cooper E J01", 184, (2024, 2027), ("cooper e",))
_J01_COOPER_SE = _ev("Cooper SE J01", 218, (2024, 2027))
_J01_JCW_E = _ev("JCW Electric", 258, (2024, 2027), ("jcw electric", "john cooper works electric", "jcw e"))

_MINI_PERF_EXCL = ("cooper sd", "cooper s d", "cooper se", "cooper s e", "s e all4", "se all4")
_JCW_EXCL = ("cooper s", "jcw pack", "jcw kit", "jcw aero", "jcw styling", "jcw trim", "jcw sport",
             "jcw seats", "jcw wheels", "jcw alloys", "jcw bodykit", "jcw body kit", "jcw interior",
             "john cooper works pack", "john cooper works kit", "john cooper works styling",
             "jcw gp", "john cooper works gp", "gp2", "gp3", "gp 2", "gp 3")

# An equipment pack never hides the engine-named trim ("One 1.4 Pepper" is a One).
_PACK_EXCL = ("one", "mini one", "one d", "first")

_MINI_PACKS = (
    _std("Pepper", "pepper", ("pepper", "pepper pack"), tier=2, excludes=_PACK_EXCL),
    _std("Salt", "salt", ("salt", "salt pack"), tier=2, excludes=_PACK_EXCL),
    _std("Chili", "chili", ("chili", "chilli", "chili pack", "chilli pack"), tier=3, excludes=_PACK_EXCL),
    _std("Classic", "classic", ("classic", "classic trim"), tier=2, excludes=("classic mini", "mini classic")),
    _std("Exclusive", "exclusive", ("exclusive", "exclusive trim"), tier=3),
    _std("Sport", "sport", ("sport", "sport trim", "sport pack", "jcw sport"), tier=4, excludes=_PACK_EXCL),
    _std("Level 1", "level-1", ("level 1",), tier=2),
    _std("Level 2", "level-2", ("level 2",), tier=3),
    _std("Level 3", "level-3", ("level 3",), tier=3),
    _std("Shadow Edition", "shadow-edition", ("shadow edition",), tier=3),
    _std("Seven", "seven", ("seven", "mini seven", "seven edition"), tier=3),
    _std("Special Edition", "special-edition",
         ("bayswater", "mayfair", "park lane", "baker street", "camden", "hyde park", "knightsbridge",
          "soho", "sidewalk", "resolute edition", "multitone edition", "untold edition", "rockingham gt",
          "60 years edition", "heddon street", "piccadilly", "oxford edition", "shoreditch", "delaney edition"),
         tier=3),
)


def _mini_trims(one=(), one_d=(), first=(), cooper=(), cooper_d=(), cooper_s=(), cooper_sd=(),
                cooper_se=(), cooper_e=(), jcw=(), gp=(), gp_gens=(), extra_alias=None) -> tuple[Trim, ...]:
    """Mini's engine-named trims (One … JCW, GP) plus equipment packs. Empty engine sets are skipped."""
    xa = extra_alias or {}
    out = []
    if one:
        out.append(_std("One", "one", ("one", "mini one") + xa.get("one", ()), tier=1,
                        excludes=("one d", "oned", "one diesel")))
    if one_d:
        out.append(_std("One D", "one-d", ("one d", "oned", "one diesel"), tier=1))
    if first:
        out.append(_std("First", "first", ("mini first",), tier=1))
    if cooper:
        out.append(_std("Cooper", "cooper", ("cooper", "cooper c") + xa.get("cooper", ()), tier=2,
                        excludes=("cooper s", "cooper d", "cooper sd", "cooper se", "cooper e", "cooper s e",
                                  "john cooper works", "jcw")))
    if cooper_d:
        out.append(_std("Cooper D", "cooper-d", ("cooper d", "cooperd", "cooper diesel") + xa.get("cooper-d", ()),
                        tier=2))
    if cooper_sd:
        out.append(_std("Cooper SD", "cooper-sd", ("cooper sd", "coopersd", "cooper s d") + xa.get("cooper-sd", ()),
                        tier=3))
    if cooper_se:
        out.append(_std("Cooper SE", "cooper-se",
                        ("cooper se", "cooper s e", "cooperse", "se all4", "cooper se all4", "cooper s e all4",
                         "mini electric", "cooper electric") + xa.get("cooper-se", ()), tier=3))
    if cooper_e:
        out.append(_std("Cooper E", "cooper-e", ("cooper e",) + xa.get("cooper-e", ()), tier=2,
                        excludes=("cooper se",)))
    if cooper_s:
        out.append(_perf("Cooper S", "cooper-s", ("cooper s", "coopers", "cooper-s") + xa.get("cooper-s", ()),
                         "hot", cooper_s, excludes=_MINI_PERF_EXCL + ("cooper s gp", "gp kit")))
    if jcw:
        out.append(_perf("John Cooper Works", "john-cooper-works",
                         ("john cooper works", "jcw", "j c w", "john cooper work", "johncooperworks"),
                         "super", jcw, excludes=_JCW_EXCL))
    if gp:
        out.append(_perf("GP", "gp", ("jcw gp", "john cooper works gp", "cooper s gp", "mini gp", "gp2", "gp3",
                                      "gp 2", "gp 3", "gp kit", "jcw gp2", "jcw gp3"),
                         "super", gp, generations=gp_gens))
    return tuple(out) + _MINI_PACKS


_MINI_BODY_WORDS = ("convertible", "cabrio", "cabriolet", "clubman", "countryman", "paceman", "coupe",
                    "roadster", "aceman", "clubvan")

MINI_HATCH = Model(
    name="Hatch", slug="hatch",
    aliases=("hatch", "hatchback", "hardtop", "hard top", "mini cooper", "mini one", "cooper", "one",
             "john cooper works", "jcw"),
    excludes=_MINI_BODY_WORDS + ("classic mini", "mini classic", "austin mini", "rover mini"),
    segment="supermini", body_types=("hatchback",),
    generations=(
        _gen("r50", "R50/R53", (2001, 2006), ("r50", "r53"), ("mk1", "1st gen")),
        _gen("r56", "R56", (2006, 2014), ("r56",), ("mk2", "2nd gen"), facelift=2010),
        _gen("f56", "F56", (2014, 2024), ("f56", "f55"), ("mk3", "3rd gen"), facelift=2018),
        _gen("f66", "F66/J01", (2024, 2027), ("f66", "f65", "j01"), ("mk4", "4th gen")),
    ),
    trims=_mini_trims(
        one=(_R50_ONE, _R56_ONE, _F56_ONE), one_d=(_R50_ONE_D, _R56_ONE_D, _F56_ONE_D),
        first=(_R56_FIRST, _F56_FIRST), cooper=(_R50_COOPER, _R56_COOPER, _F56_COOPER, _F66_COOPER),
        cooper_d=(_R56_COOPER_D, _F56_COOPER_D), cooper_s=(_R53_COOPER_S, _R56_COOPER_S, _F56_COOPER_S, _F66_COOPER_S),
        cooper_sd=(_R56_COOPER_SD, _F56_COOPER_SD), cooper_se=(_F56_COOPER_SE, _J01_COOPER_SE),
        cooper_e=(_J01_COOPER_E,), jcw=(_R53_JCW, _R56_JCW, _F56_JCW, _F66_JCW, _J01_JCW_E),
        gp=(_R53_GP, _R56_GP, _F56_GP), gp_gens=("r50", "r56", "f56")),
)

MINI_CONVERTIBLE = Model(
    name="Convertible", slug="convertible", aliases=("convertible", "cabrio", "cabriolet"),
    excludes=("roadster",), segment="supermini", body_types=("convertible",),
    generations=(
        _gen("r52", "R52", (2004, 2008), ("r52",), ("mk1",)),
        _gen("r57", "R57", (2009, 2015), ("r57",), ("mk2",)),
        _gen("f57", "F57", (2016, 2024), ("f57",), ("mk3",), facelift=2018),
        _gen("f67", "F67", (2024, 2027), ("f67",), ("mk4",)),
    ),
    trims=_mini_trims(
        one=(_R50_ONE, _R56_ONE, _F56_ONE), cooper=(_R50_COOPER, _R56_COOPER, _F56_COOPER, _F66_COOPER),
        cooper_d=(_R56_COOPER_D, _F56_COOPER_D), cooper_sd=(_R56_COOPER_SD, _F56_COOPER_SD),
        cooper_s=(_R53_COOPER_S, _R56_COOPER_S, _F56_COOPER_S, _F66_COOPER_S),
        cooper_se=(_ev("Cooper SE Convertible", 184, (2023, 2024)),),
        jcw=(_R53_JCW, _R56_JCW, _F56_JCW, _F66_JCW)),
)

_COUNTRYMAN_XA = {"cooper": ("countryman c",), "cooper-s": ("countryman s", "s all4"),
                  "cooper-d": ("countryman d",), "cooper-e": ("countryman e",),
                  "cooper-se": ("countryman se",)}

MINI_COUNTRYMAN = Model(
    name="Countryman", slug="countryman", aliases=("countryman", "country man"),
    segment="suv", body_types=("suv", "hatchback"),
    generations=(
        _gen("r60", "R60", (2010, 2017), ("r60",), ("mk1",), facelift=2014),
        _gen("f60", "F60", (2017, 2024), ("f60",), ("mk2",), facelift=2020),
        _gen("u25", "U25", (2024, 2027), ("u25",), ("mk3",)),
    ),
    trims=_mini_trims(
        one=(_e("One 1.6 R60", 1598, "petrol", 98, (2010, 2017)), _e("One 1.5 F60", 1499, "petrol", 102, (2017, 2024))),
        one_d=(_e("One D 1.6 R60", 1598, "diesel", 90, (2010, 2017)), _e("One D 1.5 F60", 1496, "diesel", 116, (2017, 2019))),
        cooper=(_e("Cooper 1.6 R60", 1598, "petrol", 122, (2010, 2017)),
                _e("Cooper 1.5 F60", 1499, "petrol", 136, (2017, 2024)),
                _e("Countryman C 1.5", 1499, "petrol", 170, (2024, 2027))),
        cooper_d=(_e("Cooper D 1.6 R60", 1598, "diesel", 112, (2010, 2017)),
                  _e("Cooper D 2.0 F60", 1995, "diesel", 150, (2017, 2024)),
                  _e("Countryman D 2.0", 1995, "diesel", 163, (2024, 2027))),
        cooper_sd=(_e("Cooper SD 2.0 R60", 1995, "diesel", 143, (2011, 2017)),
                   _e("Cooper SD 2.0 F60", 1995, "diesel", 190, (2017, 2021))),
        cooper_s=(_e("Cooper S 1.6 R60", 1598, "petrol", 184, (2010, 2017)),
                  _e("Cooper S 2.0 F60", 1998, "petrol", 178, (2017, 2024)),
                  _e("Countryman S ALL4 2.0", 1998, "petrol", 218, (2024, 2027))),
        cooper_se=(_e("Cooper SE ALL4 1.5 PHEV", 1499, "plugin-hybrid", 224, (2017, 2024), ("phev",)),
                   _ev("Countryman SE ALL4", 313, (2024, 2027))),
        cooper_e=(_ev("Countryman E", 204, (2024, 2027)),),
        jcw=(_e("JCW 1.6 R60", 1598, "petrol", 218, (2012, 2017)),
             _e("JCW 2.0 F60", 1998, "petrol", 306, (2017, 2024)),
             _e("JCW 2.0 U25", 1998, "petrol", 317, (2024, 2027))),
        extra_alias=_COUNTRYMAN_XA),
)

MINI_CLUBMAN = Model(
    name="Clubman", slug="clubman", aliases=("clubman", "club man"), excludes=("clubvan",),
    segment="supermini", body_types=("estate",),
    generations=(
        _gen("r55", "R55", (2007, 2014), ("r55",), ("mk1",), facelift=2010),
        _gen("f54", "F54", (2015, 2024), ("f54",), ("mk2",), facelift=2019),
    ),
    trims=_mini_trims(
        one=(_R56_ONE, _e("One 1.5 F54", 1499, "petrol", 102, (2015, 2024))),
        one_d=(_R56_ONE_D, _e("One D 1.5 F54", 1496, "diesel", 116, (2015, 2018))),
        cooper=(_R56_COOPER, _F56_COOPER),
        cooper_d=(_R56_COOPER_D, _e("Cooper D 2.0 F54", 1995, "diesel", 150, (2015, 2021))),
        cooper_sd=(_R56_COOPER_SD, _e("Cooper SD 2.0 F54", 1995, "diesel", 190, (2015, 2021))),
        cooper_s=(_R56_COOPER_S, _e("Cooper S 2.0 F54", 1998, "petrol", 192, (2015, 2024))),
        jcw=(_R56_JCW, _e("JCW 2.0 F54", 1998, "petrol", 306, (2016, 2024)))),
)

MINI_PACEMAN = Model(
    name="Paceman", slug="paceman", aliases=("paceman", "pace man"), segment="suv", body_types=("suv", "coupe"),
    generations=(_gen("r61", "R61", (2013, 2016), ("r61",)),),
    trims=_mini_trims(
        cooper=(_R56_COOPER,), cooper_d=(_R56_COOPER_D,), cooper_sd=(_R56_COOPER_SD,),
        cooper_s=(_R56_COOPER_S,), jcw=(_e("JCW 1.6 R61", 1598, "petrol", 218, (2013, 2016)),)),
)

MINI_COUPE = Model(
    name="Coupe", slug="coupe", aliases=("coupe", "mini coupe"), segment="supermini", body_types=("coupe",),
    excludes=("paceman", "clubman", "countryman"),
    generations=(_gen("r58", "R58", (2011, 2015), ("r58",)),),
    trims=_mini_trims(cooper=(_R56_COOPER,), cooper_sd=(_R56_COOPER_SD,), cooper_s=(_R56_COOPER_S,),
                      jcw=(_R56_JCW,)),
)

MINI_ROADSTER = Model(
    name="Roadster", slug="roadster", aliases=("roadster", "mini roadster"), segment="supermini",
    body_types=("convertible",),
    generations=(_gen("r59", "R59", (2012, 2015), ("r59",)),),
    trims=_mini_trims(cooper=(_R56_COOPER,), cooper_sd=(_R56_COOPER_SD,), cooper_s=(_R56_COOPER_S,),
                      jcw=(_R56_JCW,)),
)

MINI_ACEMAN = Model(
    name="Aceman", slug="aceman", aliases=("aceman", "ace man"), segment="supermini",
    body_types=("hatchback", "suv"),
    generations=(_gen("j05", "J05", (2024, 2027), ("j05",)),),
    trims=_mini_trims(cooper_e=(_ev("Aceman E", 184, (2024, 2027)),),
                      cooper_se=(_ev("Aceman SE", 218, (2024, 2027)),),
                      jcw=(_ev("Aceman JCW", 258, (2025, 2027)),),
                      extra_alias={"cooper-e": ("aceman e",), "cooper-se": ("aceman se",)}),
)

MINI_CLUBVAN = Model(
    name="Clubvan", slug="clubvan", aliases=("clubvan", "club van"), segment="van", body_types=("van",),
    generations=(_gen("r55", "R55", (2013, 2014), ("r55",)),),
    trims=_mini_trims(cooper=(_R56_COOPER,), cooper_d=(_R56_COOPER_D,), one=(_R56_ONE,)),
)

MINI_CLASSIC = Model(
    name="Mini (Classic)", slug="classic",
    aliases=("classic mini", "mini classic", "austin mini", "rover mini", "mini mayfair", "mini sprite",
             "mini 1000", "mini 1275"),
    segment="city", body_types=("hatchback",),
    generations=(_gen("rover", "Rover era", (1985, 2000), extra=("mk6", "mk7", "rover")),),
    trims=(
        _std("City", "city", ("city", "city e"), tier=1),
        _std("Sprite", "sprite", ("sprite",), tier=1),
        _std("Mayfair", "mayfair", ("mayfair",), tier=2),
        _std("Cooper", "cooper", ("cooper", "cooper 1.3", "cooper 1275", "cooper sport"), tier=3,
             performance="warm"),
        _std("Knightsbridge", "knightsbridge", ("knightsbridge",), tier=3),
    ),
)

MINI_MODELS = (MINI_HATCH, MINI_CONVERTIBLE, MINI_COUNTRYMAN, MINI_CLUBMAN, MINI_PACEMAN, MINI_COUPE,
               MINI_ROADSTER, MINI_ACEMAN, MINI_CLUBVAN, MINI_CLASSIC)


# ═════════════════════════════════════════════════════════════════════════════
# Mercedes-Benz
# ═════════════════════════════════════════════════════════════════════════════

_AMG_STYLE = ("amg line", "amg sport", "amg styling", "amg pack", "amg kit", "amg bodykit", "amg body kit",
              "amg wheels", "amg alloys", "amg premium", "engineered by amg", "amg night edition")

_MB_STD_TRIMS = (
    _std("Classic", "classic", ("classic",), tier=1, excludes=("classic se",)),
    _std("Classic SE", "classic-se", ("classic se",), tier=2),
    _std("SE", "se", ("se",), tier=2, excludes=("se executive", "classic se", "executive se")),
    _std("SE Executive", "se-executive", ("se executive", "executive se", "se exec"), tier=3),
    _std("Urban", "urban", ("urban",), tier=2),
    _std("Progressive", "progressive", ("progressive", "progressive line"), tier=2),
    _std("Executive", "executive", ("executive", "exec"), tier=3,
         excludes=("se executive", "executive se", "amg line executive", "sport executive")),
    _std("Sport Executive", "sport-executive", ("sport executive", "sport exec"), tier=3),
    _std("Elegance", "elegance", ("elegance",), tier=3),
    _std("Avantgarde", "avantgarde", ("avantgarde", "avant garde", "avantgard"), tier=3),
    _std("Sport", "sport", ("sport", "sport edition"), tier=3,
         excludes=("amg sport", "sport executive", "sports tourer")),
    _std("Exclusive", "exclusive", ("exclusive", "exclusive edition", "exclusive line"), tier=3),
    _std("Designo", "designo", ("designo",), tier=3),
    _std("Premium", "premium", ("premium", "premium plus"), tier=3, excludes=("amg line premium",)),
    _std("AMG Sport", "amg-sport", ("amg sport", "amg sports", "sport amg"), tier=4),
    _std("AMG Line", "amg-line", ("amg line", "amg-line", "amg styling"), tier=4),
    _std("AMG Line Executive", "amg-line-executive", ("amg line executive", "amg line exec"), tier=4),
    _std("AMG Line Premium", "amg-line-premium", ("amg line premium", "amg premium"), tier=4,
         excludes=("amg line premium plus", "premium plus")),
    _std("AMG Line Premium Plus", "amg-line-premium-plus", ("amg line premium plus", "amg premium plus"), tier=4),
    _std("Night Edition", "night-edition", ("night edition", "amg line night edition", "amg night edition",
                                             "night edition premium", "night edition premium plus"), tier=4),
    _std("Engineered by AMG", "engineered-by-amg", ("engineered by amg", "a250 sport", "cla250 sport"), tier=4,
         performance="warm"),
    _std("Edition 1", "edition-1", ("edition 1", "edition one", "edition1"), tier=4),
)


def _amg(prefix, num, performance, engines, gens, s=False, has_s=False, name=None, slug=None,
         extra=(), excludes=()) -> Trim:
    """Mercedes-AMG trim: 'C', '63' → 'C63 AMG' (aliases 'c63', 'c63 amg', 'mercedes amg c63'…)."""
    p = prefix.lower()
    code = f"{p}{num}"
    if s:
        al = (f"{code} s", f"{code}s", f"{code} amg s", f"{code} s amg", f"mercedes amg {code} s",
              f"amg {code} s", f"{code} s e performance")
        nm, sl = name or f"{prefix}{num} S AMG", slug or f"{code}-s-amg"
    else:
        al = (code, f"{code} amg", f"{code}amg", f"mercedes amg {code}", f"amg {code}")
        nm, sl = name or f"{prefix}{num} AMG", slug or f"{code}-amg"
    excl = tuple(excludes)
    if has_s:
        excl += (f"{code} s", f"{code}s", f"{code} amg s", f"{code} s amg")
    return _perf(nm, sl, al + tuple(extra), performance, engines, generations=gens, excludes=excl)


def _mb_model(name, slug, aliases, generations, perf_trims, body, segment, excludes=(), std=None) -> Model:
    return Model(name=name, slug=slug, aliases=_uniq(aliases), generations=tuple(generations),
                 trims=tuple(perf_trims) + (std if std is not None else _MB_STD_TRIMS), body_types=tuple(body),
                 segment=segment, excludes=_uniq(excludes))


def _cls(letter: str) -> tuple[str, ...]:
    """Model aliases for a '<letter>-Class' name."""
    l = letter.lower()
    return (f"{l} class", f"{l}-class", f"{l}class", f"{l} klasse", f"{l} clas")


# ── A / B / C / E / S ─────────────────────────────────────────────────────────

A_CLASS = _mb_model(
    "A-Class", "a-class", _cls("A"),
    (
        _gen("w168", "W168", (1998, 2004), ("w168", "v168"), facelift=2001, engines=(
            _mb("A140", 1397, 82, (1998, 2004)), _mb("A160", 1598, 102, (1998, 2004)),
            _mb("A190", 1898, 125, (1999, 2004)), _mb("A210", 2084, 140, (2002, 2004), extra=("a210 evolution",)),
            _mb("A160 CDI", 1689, 75, (1999, 2004)), _mb("A170 CDI", 1689, 95, (1998, 2004)))),
        _gen("w169", "W169", (2004, 2012), ("w169",), facelift=2008, engines=(
            _mb("A150", 1498, 95, (2004, 2012)), _mb("A170", 1699, 116, (2004, 2012)),
            _mb("A200", 2034, 136, (2004, 2012)), _mb("A200 Turbo", 2034, 193, (2005, 2012)),
            _mb("A160 CDI", 1991, 82, (2004, 2012)), _mb("A180 CDI", 1991, 109, (2004, 2012)),
            _mb("A200 CDI", 1991, 140, (2004, 2012)))),
        _gen("w176", "W176", (2012, 2018), ("w176",), facelift=2015, engines=(
            _mb("A160", 1595, 102, (2015, 2018)), _mb("A180", 1595, 122, (2012, 2018)),
            _mb("A200", 1595, 156, (2012, 2018)), _mb("A220", 1991, 184, (2015, 2018)),
            _mb("A250", 1991, 218, (2012, 2018)), _mb("A160d", 1461, 90, (2015, 2018), alt=("cdi",)),
            _mb("A180d", 1461, 109, (2012, 2018), alt=("cdi",)),
            _mb("A200d", 2143, 136, (2012, 2018), alt=("cdi",)),
            _mb("A220d", 2143, 177, (2012, 2018), alt=("cdi",)))),
        _gen("w177", "W177", (2018, 2027), ("w177", "v177"), facelift=2023, engines=(
            _mb("A180", 1332, 136, (2018, 2023)), _mb("A200", 1332, 163, (2018, 2027)),
            _mb("A220", 1991, 190, (2019, 2023)), _mb("A250", 1991, 224, (2018, 2027)),
            _mb("A250e", 1332, 218, (2019, 2027)), _mb("A180d", 1461, 116, (2018, 2023)),
            _mb("A200d", 1950, 150, (2018, 2027)), _mb("A220d", 1950, 190, (2019, 2023)))),
    ),
    (
        _amg("A", "35", "hot", (_e("A35 2.0", 1991, "petrol", 306, (2018, 2027)),), ("w177",)),
        _amg("A", "45", "super", (
            _e("A45 2.0 W176", 1991, "petrol", 381, (2013, 2018)),
            _e("A45 2.0 W177", 1991, "petrol", 387, (2019, 2027))), ("w176", "w177"), has_s=True),
        _amg("A", "45", "super", (_e("A45 S 2.0", 1991, "petrol", 421, (2019, 2027)),), ("w177",), s=True),
    ),
    ("hatchback", "saloon"), "small-family",
)

B_CLASS = _mb_model(
    "B-Class", "b-class", _cls("B"),
    (
        _gen("w245", "W245", (2005, 2011), ("w245",), facelift=2008, engines=(
            _mb("B150", 1498, 95, (2005, 2011)), _mb("B160", 1498, 95, (2008, 2011)),
            _mb("B170", 1699, 116, (2005, 2011)), _mb("B180", 1699, 116, (2008, 2011)),
            _mb("B200", 2034, 136, (2005, 2011)), _mb("B200 Turbo", 2034, 193, (2005, 2011)),
            _mb("B180 CDI", 1991, 109, (2005, 2011)), _mb("B200 CDI", 1991, 140, (2005, 2011)))),
        _gen("w246", "W246", (2012, 2018), ("w246",), facelift=2015, engines=(
            _mb("B180", 1595, 122, (2012, 2018)), _mb("B200", 1595, 156, (2012, 2018)),
            _mb("B220", 1991, 184, (2015, 2018)), _mb("B250", 1991, 211, (2012, 2018)),
            _mb("B160d", 1461, 90, (2015, 2018), alt=("cdi",)), _mb("B180d", 1461, 109, (2012, 2018), alt=("cdi",)),
            _mb("B200d", 2143, 136, (2012, 2018), alt=("cdi",)), _mb("B220d", 2143, 177, (2012, 2018), alt=("cdi",)),
            _ev("B250e", 179, (2015, 2017), ("b250 e", "electric drive", "b class electric")))),
        _gen("w247", "W247", (2019, 2027), ("w247",), facelift=2022, engines=(
            _mb("B180", 1332, 136, (2019, 2027)), _mb("B200", 1332, 163, (2019, 2027)),
            _mb("B250e", 1332, 218, (2020, 2027)), _mb("B180d", 1461, 116, (2019, 2022)),
            _mb("B200d", 1950, 150, (2019, 2027)), _mb("B220d", 1950, 190, (2019, 2022)))),
    ),
    (), ("mpv", "hatchback"), "mpv",
)

C_CLASS = _mb_model(
    "C-Class", "c-class", _cls("C") + ("c class coupe", "c class estate", "sports coupe", "sportscoupe"),
    (
        _gen("w202", "W202", (1994, 2000), ("w202", "s202"), facelift=1997, engines=(
            _mb("C180", 1799, 122, (1994, 2000)), _mb("C200", 1998, 136, (1994, 2000)),
            _mb("C230 Kompressor", 2295, 193, (1997, 2000)), _mb("C240", 2398, 170, (1997, 2000)),
            _mb("C280", 2799, 197, (1994, 2000)), _mb("C220 CDI", 2151, 125, (1997, 2000)),
            _mb("C250 TD", 2497, 150, (1995, 2000), alt=("turbodiesel", "diesel")))),
        _gen("w203", "W203", (2000, 2007), ("w203", "s203", "cl203"), facelift=2004, engines=(
            _mb("C180", 1998, 129, (2000, 2002)), _mb("C180 Kompressor", 1796, 143, (2002, 2007)),
            _mb("C200 Kompressor", 1796, 163, (2000, 2007)), _mb("C230 Kompressor", 1796, 192, (2002, 2005)),
            _mb("C230", 2496, 204, (2005, 2007)), _mb("C240", 2597, 170, (2000, 2005)),
            _mb("C280", 2996, 231, (2005, 2007)), _mb("C320", 3199, 218, (2000, 2005)),
            _mb("C350", 3498, 272, (2005, 2007)), _mb("C200 CDI", 2148, 122, (2000, 2007)),
            _mb("C220 CDI", 2148, 150, (2000, 2007)), _mb("C270 CDI", 2685, 170, (2000, 2005)),
            _mb("C320 CDI", 2987, 224, (2005, 2007)))),
        _gen("w204", "W204", (2007, 2014), ("w204", "s204", "c204"), facelift=2011, engines=(
            _mb("C180 Kompressor", 1796, 156, (2007, 2011), extra=("c180 blueefficiency",)),
            _mb("C200 Kompressor", 1796, 184, (2007, 2011), alt=("cgi",)),
            _mb("C250 CGI", 1796, 204, (2009, 2014)), _mb("C230", 2496, 204, (2007, 2009)),
            _mb("C280", 2996, 231, (2007, 2009)), _mb("C300", 2996, 231, (2009, 2011)),
            _mb("C350", 3498, 306, (2007, 2014), alt=("cgi",)),
            _mb("C180 CDI", 2143, 120, (2011, 2014)), _mb("C200 CDI", 2143, 136, (2007, 2014)),
            _mb("C220 CDI", 2143, 170, (2007, 2014), alt=("bluetec",)),
            _mb("C250 CDI", 2143, 204, (2009, 2014), alt=("bluetec",)),
            _mb("C320 CDI", 2987, 224, (2007, 2009)), _mb("C350 CDI", 2987, 265, (2009, 2014)))),
        _gen("w205", "W205", (2014, 2021), ("w205", "s205", "c205", "a205"), facelift=2018, engines=(
            _mb("C160", 1595, 129, (2016, 2018)), _mb("C180", 1595, 156, (2014, 2021)),
            _mb("C200", 1991, 184, (2014, 2021)), _mb("C250", 1991, 211, (2014, 2018)),
            _mb("C300", 1991, 258, (2015, 2021)), _mb("C350e", 1991, 279, (2015, 2018)),
            _mb("C300e", 1991, 320, (2019, 2021)), _mb("C300h", 2143, 231, (2014, 2018), alt=("bluetec hybrid",)),
            _mb("C200d", 1598, 160, (2014, 2021), alt=("bluetec",)),
            _mb("C220d", 2143, 194, (2014, 2021), alt=("bluetec", "cdi")),
            _mb("C250d", 2143, 204, (2014, 2018), alt=("bluetec",)), _mb("C300d", 1950, 245, (2018, 2021)),
            _mb("C300de", 1950, 306, (2019, 2021)))),
        _gen("w206", "W206", (2021, 2027), ("w206", "s206", "c206"), engines=(
            _mb("C200", 1496, 204, (2021, 2027)), _mb("C300", 1999, 258, (2021, 2025)),
            _mb("C300e", 1999, 313, (2022, 2027)), _mb("C220d", 1993, 200, (2021, 2027)),
            _mb("C300d", 1993, 265, (2021, 2025)))),
    ),
    (
        _amg("C", "30", "hot", (_e("C30 CDI AMG 3.0", 2950, "diesel", 231, (2002, 2004)),), ("w203",),
             name="C30 CDI AMG", extra=("c30 cdi", "c30 cdi amg")),
        _amg("C", "32", "super", (_e("C32 AMG 3.2 V6 Kompressor", 3199, "petrol", 354, (2001, 2004)),), ("w203",)),
        _amg("C", "36", "hot", (_e("C36 AMG 3.6", 3606, "petrol", 280, (1994, 1997)),), ("w202",)),
        _amg("C", "43", "hot", (
            _e("C43 AMG 4.3 V8", 4266, "petrol", 306, (1997, 2000)),
            _e("C43 AMG 3.0 V6", 2996, "petrol", 390, (2016, 2021)),
            _e("C43 AMG 2.0", 1991, "petrol", 408, (2022, 2027))), ("w202", "w205", "w206"),
             extra=("c450 amg", "c450", "c450 4matic")),
        _amg("C", "55", "super", (_e("C55 AMG 5.4 V8", 5439, "petrol", 367, (2004, 2007)),), ("w203",)),
        _amg("C", "63", "super", (
            _e("C63 AMG 6.2 V8", 6208, "petrol", 457, (2008, 2014), ("m156", "6.2 v8")),
            _e("C63 AMG 4.0 V8", 3982, "petrol", 476, (2015, 2021), ("m177", "4.0 v8"))),
             ("w204", "w205"), has_s=True,
             excludes=("black series", "edition 507", "507 edition", "c63 507", "dr800")),
        _amg("C", "63", "super", (
            _e("C63 S AMG 4.0 V8", 3982, "petrol", 510, (2015, 2021)),
            _e("C63 S E Performance 2.0", 1991, "plugin-hybrid", 680, (2023, 2027), ("e performance",))),
             ("w205", "w206"), s=True),
        _perf("C63 AMG Black Series", "c63-black-series", ("c63 black series", "c63 amg black series", "black series"),
              "super", (_e("C63 Black Series 6.2 V8", 6208, "petrol", 517, (2012, 2013)),), generations=("w204",)),
        _perf("C63 AMG Edition 507", "c63-edition-507",
              ("c63 edition 507", "c63 amg edition 507", "edition 507", "507 edition", "c63 507"),
              "super", (_e("C63 Edition 507 6.2 V8", 6208, "petrol", 507, (2013, 2014)),), generations=("w204",)),
    ),
    ("saloon", "estate", "coupe", "convertible"), "exec",
)

E_CLASS = _mb_model(
    "E-Class", "e-class", _cls("E") + ("e class coupe", "e class estate", "e class cabriolet"),
    (
        _gen("w210", "W210", (1995, 2002), ("w210", "s210"), facelift=1999, engines=(
            _mb("E200", 1998, 136, (1995, 2002)), _mb("E200 Kompressor", 1998, 163, (1997, 2002)),
            _mb("E230", 2295, 150, (1995, 1998)), _mb("E240", 2597, 170, (1997, 2002)),
            _mb("E280", 2799, 204, (1995, 2002)), _mb("E320", 3199, 224, (1995, 2002)),
            _mb("E430", 4266, 279, (1997, 2002)), _mb("E200 CDI", 2148, 115, (1999, 2002)),
            _mb("E220 CDI", 2148, 143, (1998, 2002)), _mb("E270 CDI", 2685, 170, (1999, 2002)),
            _mb("E290 TD", 2874, 129, (1996, 1999), alt=("turbodiesel",)),
            _mb("E300 TD", 2996, 177, (1997, 1999), alt=("turbodiesel", "diesel")),
            _mb("E320 CDI", 3222, 197, (1999, 2002)))),
        _gen("w211", "W211", (2002, 2009), ("w211", "s211"), facelift=2006, engines=(
            _mb("E200 Kompressor", 1796, 184, (2002, 2009)), _mb("E240", 2597, 177, (2002, 2005)),
            _mb("E280", 2996, 231, (2005, 2009)), _mb("E320", 3199, 221, (2002, 2005)),
            _mb("E350", 3498, 272, (2005, 2009)), _mb("E500", 5461, 388, (2002, 2009)),
            _mb("E200 CDI", 2148, 136, (2002, 2009)), _mb("E220 CDI", 2148, 170, (2002, 2009)),
            _mb("E270 CDI", 2685, 177, (2002, 2005)), _mb("E280 CDI", 2987, 190, (2005, 2009)),
            _mb("E320 CDI", 2987, 224, (2002, 2009), alt=("bluetec",)), _mb("E420 CDI", 3996, 314, (2006, 2009)))),
        _gen("w212", "W212", (2009, 2016), ("w212", "s212", "c207", "a207"), facelift=2013, engines=(
            _mb("E200 CGI", 1796, 184, (2009, 2013)), _mb("E250 CGI", 1796, 204, (2009, 2013)),
            _mb("E250", 1991, 211, (2013, 2016)), _mb("E300", 3498, 252, (2013, 2016)),
            _mb("E350 CGI", 3498, 306, (2009, 2013)), _mb("E400", 2996, 333, (2013, 2016)),
            _mb("E500", 4663, 408, (2009, 2016)), _mb("E200 CDI", 2143, 136, (2009, 2013)),
            _mb("E220 CDI", 2143, 170, (2009, 2016), alt=("bluetec",)),
            _mb("E250 CDI", 2143, 204, (2009, 2016), alt=("bluetec",)),
            _mb("E300 BlueTEC Hybrid", 2143, 231, (2012, 2016), extra=("e300 hybrid", "e 300 hybrid", "e300h")),
            _mb("E350 CDI", 2987, 265, (2009, 2016), alt=("bluetec",)))),
        _gen("w213", "W213", (2016, 2023), ("w213", "s213", "c238", "a238"), facelift=2020, engines=(
            _mb("E200", 1991, 197, (2016, 2023)), _mb("E300", 1991, 258, (2016, 2023)),
            _mb("E350", 1991, 299, (2019, 2023)), _mb("E400", 2996, 333, (2016, 2018)),
            _mb("E450", 2999, 367, (2018, 2023)), _mb("E200d", 1950, 160, (2016, 2023)),
            _mb("E220d", 1950, 194, (2016, 2023)), _mb("E300d", 1950, 265, (2018, 2023)),
            _mb("E350d", 2987, 286, (2016, 2020)), _mb("E400d", 2925, 340, (2018, 2023)),
            _mb("E300e", 1991, 320, (2019, 2023)), _mb("E300de", 1950, 306, (2019, 2023)))),
        _gen("w214", "W214", (2023, 2027), ("w214", "s214"), engines=(
            _mb("E200", 1999, 204, (2023, 2027)), _mb("E220d", 1993, 197, (2023, 2027)),
            _mb("E300e", 1999, 313, (2023, 2027)), _mb("E400e", 1999, 381, (2023, 2027)),
            _mb("E450d", 2989, 367, (2024, 2027)))),
    ),
    (
        _amg("E", "43", "hot", (_e("E43 AMG 3.0 V6", 2996, "petrol", 401, (2016, 2019)),), ("w213",)),
        _amg("E", "50", "super", (_e("E50 AMG 5.0 V8", 4973, "petrol", 347, (1996, 1997)),), ("w210",)),
        _amg("E", "53", "hot", (
            _e("E53 AMG 3.0", 2999, "hybrid", 435, (2018, 2023)),
            _e("E53 AMG Hybrid 3.0", 2999, "plugin-hybrid", 612, (2024, 2027))), ("w213", "w214")),
        _amg("E", "55", "super", (
            _e("E55 AMG 5.4 V8", 5439, "petrol", 354, (1998, 2002)),
            _e("E55 AMG 5.4 V8 Kompressor", 5439, "petrol", 476, (2003, 2006))), ("w210", "w211")),
        _amg("E", "63", "super", (
            _e("E63 AMG 6.2 V8", 6208, "petrol", 514, (2006, 2011)),
            _e("E63 AMG 5.5 V8", 5461, "petrol", 557, (2011, 2016)),
            _e("E63 AMG 4.0 V8", 3982, "petrol", 571, (2017, 2018))), ("w211", "w212", "w213"), has_s=True),
        _amg("E", "63", "super", (
            _e("E63 S AMG 5.5 V8", 5461, "petrol", 585, (2013, 2016)),
            _e("E63 S AMG 4.0 V8", 3982, "petrol", 612, (2017, 2023))), ("w212", "w213"), s=True),
    ),
    ("saloon", "estate", "coupe", "convertible"), "exec",
    excludes=("e class all terrain",),
)

S_CLASS = _mb_model(
    "S-Class", "s-class", _cls("S"),
    (
        _gen("w140", "W140", (1991, 1998), ("w140", "c140"), engines=(
            _mb("S280", 2799, 197, (1993, 1998)), _mb("S320", 3199, 231, (1993, 1998)),
            _mb("S420", 4196, 279, (1993, 1998)), _mb("S500", 4973, 320, (1993, 1998)),
            _mb("S600", 5987, 394, (1993, 1998)), _mb("S300 TD", 2996, 177, (1996, 1998), alt=("turbodiesel",)))),
        _gen("w220", "W220", (1998, 2005), ("w220",), facelift=2002, engines=(
            _mb("S280", 2799, 204, (1998, 2002)), _mb("S320", 3199, 224, (1998, 2002)),
            _mb("S350", 3724, 245, (2002, 2005)), _mb("S430", 4266, 279, (1998, 2005)),
            _mb("S500", 4966, 306, (1998, 2005)), _mb("S600", 5513, 500, (2000, 2005)),
            _mb("S320 CDI", 3222, 204, (1999, 2005)), _mb("S400 CDI", 3996, 260, (2000, 2005)))),
        _gen("w221", "W221", (2005, 2013), ("w221",), facelift=2009, engines=(
            _mb("S320 CDI", 2987, 235, (2006, 2009)), _mb("S350 CDI", 2987, 258, (2009, 2013), alt=("bluetec",)),
            _mb("S250 CDI", 2143, 204, (2011, 2013)), _mb("S350", 3498, 306, (2005, 2013)),
            _mb("S400 Hybrid", 3498, 299, (2009, 2013), extra=("s400h", "s 400 h")),
            _mb("S450", 4663, 340, (2006, 2009)), _mb("S500", 5461, 435, (2005, 2013)),
            _mb("S600", 5513, 517, (2005, 2013)))),
        _gen("w222", "W222", (2013, 2020), ("w222", "c217", "a217"), facelift=2017, engines=(
            _mb("S300h", 2143, 231, (2014, 2017), alt=("bluetec hybrid",)),
            _mb("S350d", 2987, 286, (2013, 2020), alt=("bluetec",)), _mb("S400d", 2925, 340, (2017, 2020)),
            _mb("S500", 4663, 455, (2013, 2017)), _mb("S560", 3982, 469, (2017, 2020)),
            _mb("S500e", 2996, 442, (2014, 2017), extra=("s500 plug in hybrid",)), _mb("S560e", 2996, 476, (2018, 2020)),
            _mb("S600", 5980, 530, (2014, 2017)))),
        _gen("w223", "W223", (2020, 2027), ("w223",), engines=(
            _mb("S350d", 2925, 286, (2021, 2027)), _mb("S400d", 2925, 330, (2021, 2027)),
            _mb("S500", 2999, 435, (2021, 2027)), _mb("S580e", 2999, 510, (2021, 2027)),
            _mb("S450e", 2999, 367, (2023, 2027)))),
    ),
    (
        _amg("S", "55", "super", (
            _e("S55 AMG 5.4 V8", 5439, "petrol", 360, (1999, 2002)),
            _e("S55 AMG 5.4 V8 Kompressor", 5439, "petrol", 500, (2002, 2005))), ("w220",)),
        _amg("S", "63", "super", (
            _e("S63 AMG 6.2 V8", 6208, "petrol", 525, (2006, 2010)),
            _e("S63 AMG 5.5 V8", 5461, "petrol", 544, (2010, 2017)),
            _e("S63 AMG 4.0 V8", 3982, "petrol", 612, (2017, 2020)),
            _e("S63 E Performance 4.0", 3982, "plugin-hybrid", 802, (2023, 2027))), ("w221", "w222", "w223")),
        _amg("S", "65", "super", (
            _e("S65 AMG 6.0 V12 W220", 5980, "petrol", 612, (2004, 2005)),
            _e("S65 AMG 6.0 V12", 5980, "petrol", 630, (2006, 2020))), ("w220", "w221", "w222")),
    ),
    ("saloon", "coupe", "convertible"), "luxury",
    excludes=("maybach",),
)

MAYBACH_S_CLASS = _mb_model(
    "Mercedes-Maybach S-Class", "maybach-s-class",
    ("maybach s class", "mercedes maybach", "maybach s500", "maybach s560", "maybach s580", "maybach s600",
     "maybach s650", "maybach s680", "maybach"),
    (
        _gen("x222", "X222", (2015, 2020), ("x222",), engines=(
            _e("Maybach S560 4.0 V8", 3982, "petrol", 469, (2017, 2020), ("s560", "s500")),
            _e("Maybach S650 6.0 V12", 5980, "petrol", 630, (2015, 2020), ("s650", "s600")))),
        _gen("z223", "Z223", (2021, 2027), ("z223",), engines=(
            _e("Maybach S580 4.0 V8", 3982, "hybrid", 503, (2021, 2027), ("s580",)),
            _e("Maybach S680 6.0 V12", 5980, "petrol", 612, (2021, 2027), ("s680",)))),
    ),
    (), ("saloon",), "luxury",
    excludes=("gls", "gls600", "eqs"),
)

# ── Coupes / roadsters ────────────────────────────────────────────────────────

CL_CLASS = _mb_model(
    "CL-Class", "cl-class", ("cl class", "cl-class", "clclass"),
    (
        _gen("c215", "C215", (1999, 2006), ("c215",), engines=(
            _mb("CL500", 4966, 306, (1999, 2006)), _mb("CL600", 5513, 500, (2000, 2006)))),
        _gen("c216", "C216", (2006, 2014), ("c216",), facelift=2010, engines=(
            _mb("CL500", 5461, 435, (2006, 2014)), _mb("CL600", 5513, 517, (2006, 2014)))),
    ),
    (
        _amg("CL", "55", "super", (_e("CL55 AMG 5.4 V8 Kompressor", 5439, "petrol", 500, (2002, 2006)),), ("c215",)),
        _amg("CL", "63", "super", (_e("CL63 AMG", 5461, "petrol", 544, (2007, 2014)),), ("c216",)),
        _amg("CL", "65", "super", (_e("CL65 AMG 6.0 V12", 5980, "petrol", 612, (2003, 2014)),), ("c215", "c216")),
    ),
    ("coupe",), "luxury", excludes=("cla", "clc", "clk", "cls"),
)

CLE = _mb_model(
    "CLE", "cle", ("cle", "cle coupe", "cle cabriolet", "mercedes cle"),
    (_gen("c236", "C236", (2024, 2027), ("c236", "a236"), engines=(
        _mb("CLE200", 1999, 204, (2024, 2027)), _mb("CLE220d", 1993, 197, (2024, 2027)),
        _mb("CLE300", 1999, 258, (2024, 2027)), _mb("CLE450", 2999, 381, (2024, 2027)))),),
    (_amg("CLE", "53", "hot", (_e("CLE53 AMG 3.0", 2999, "hybrid", 449, (2024, 2027)),), ("c236",)),),
    ("coupe", "convertible"), "exec",
)

CLK = _mb_model(
    "CLK", "clk", ("clk", "clk class", "clk-class"),
    (
        _gen("w208", "W208", (1997, 2003), ("w208", "c208", "a208"), facelift=1999, engines=(
            _mb("CLK200", 1998, 136, (1997, 2002)), _mb("CLK200 Kompressor", 1998, 163, (1997, 2002)),
            _mb("CLK230 Kompressor", 2295, 197, (1997, 2002)), _mb("CLK320", 3199, 218, (1997, 2003)),
            _mb("CLK430", 4266, 279, (1998, 2003)))),
        _gen("w209", "W209", (2002, 2010), ("w209", "c209", "a209"), facelift=2005, engines=(
            _mb("CLK200 Kompressor", 1796, 184, (2002, 2010)), _mb("CLK240", 2597, 170, (2002, 2005)),
            _mb("CLK280", 2996, 231, (2005, 2010)), _mb("CLK320", 3199, 218, (2002, 2005)),
            _mb("CLK350", 3498, 272, (2005, 2010)), _mb("CLK500", 5461, 388, (2002, 2010)),
            _mb("CLK220 CDI", 2148, 150, (2005, 2010)), _mb("CLK270 CDI", 2685, 170, (2002, 2005)),
            _mb("CLK320 CDI", 2987, 224, (2005, 2010)))),
    ),
    (
        _amg("CLK", "55", "super", (
            _e("CLK55 AMG 5.4 V8 W208", 5439, "petrol", 347, (2000, 2002)),
            _e("CLK55 AMG 5.4 V8 W209", 5439, "petrol", 367, (2002, 2006))), ("w208", "w209")),
        _amg("CLK", "63", "super", (_e("CLK63 AMG 6.2 V8", 6208, "petrol", 481, (2006, 2010)),), ("w209",),
             excludes=("black series",)),
        _perf("CLK63 AMG Black Series", "clk63-black-series", ("clk63 black series", "clk black series",
                                                                "black series"),
              "super", (_e("CLK63 Black Series 6.2 V8", 6208, "petrol", 507, (2007, 2009)),), generations=("w209",)),
        _perf("CLK DTM AMG", "clk-dtm", ("clk dtm", "clk dtm amg"), "super",
              (_e("CLK DTM 5.4 V8 Kompressor", 5439, "petrol", 582, (2004, 2006)),), generations=("w209",)),
    ),
    ("coupe", "convertible"), "exec",
)

CLS = _mb_model(
    "CLS", "cls", ("cls", "cls class", "cls-class", "cls shooting brake"),
    (
        _gen("c219", "C219", (2004, 2010), ("c219",), facelift=2008, engines=(
            _mb("CLS320 CDI", 2987, 224, (2005, 2010)), _mb("CLS350", 3498, 292, (2004, 2010), alt=("cgi",)),
            _mb("CLS500", 5461, 388, (2004, 2010)))),
        _gen("c218", "C218", (2011, 2017), ("c218", "x218"), facelift=2014, engines=(
            _mb("CLS220 CDI", 2143, 177, (2014, 2017), alt=("bluetec", "d")),
            _mb("CLS250 CDI", 2143, 204, (2011, 2017), alt=("bluetec", "d")),
            _mb("CLS350 CDI", 2987, 258, (2011, 2017), alt=("bluetec", "d")),
            _mb("CLS400", 3498, 333, (2014, 2017)), _mb("CLS500", 4663, 408, (2011, 2017)))),
        _gen("c257", "C257", (2018, 2023), ("c257",), facelift=2021, engines=(
            _mb("CLS220d", 1950, 194, (2019, 2023)), _mb("CLS300d", 1950, 245, (2019, 2023)),
            _mb("CLS350d", 2925, 286, (2018, 2019)), _mb("CLS400d", 2925, 340, (2018, 2023)),
            _mb("CLS350", 1991, 299, (2018, 2023)), _mb("CLS450", 2999, 367, (2018, 2023)))),
    ),
    (
        _amg("CLS", "53", "hot", (_e("CLS53 AMG 3.0", 2999, "hybrid", 435, (2018, 2023)),), ("c257",)),
        _amg("CLS", "55", "super", (_e("CLS55 AMG 5.4 V8 Kompressor", 5439, "petrol", 476, (2005, 2006)),), ("c219",)),
        _amg("CLS", "63", "super", (
            _e("CLS63 AMG 6.2 V8", 6208, "petrol", 514, (2006, 2010)),
            _e("CLS63 AMG 5.5 V8", 5461, "petrol", 557, (2011, 2017))), ("c219", "c218"), has_s=True),
        _amg("CLS", "63", "super", (_e("CLS63 S AMG 5.5 V8", 5461, "petrol", 585, (2013, 2017)),), ("c218",), s=True),
    ),
    ("coupe", "saloon", "estate"), "exec",
)

CLA = _mb_model(
    "CLA", "cla", ("cla", "cla class", "cla-class", "cla shooting brake", "cla coupe"),
    (
        _gen("c117", "C117", (2013, 2019), ("c117", "x117"), facelift=2016, engines=(
            _mb("CLA180", 1595, 122, (2013, 2019)), _mb("CLA200", 1595, 156, (2013, 2019)),
            _mb("CLA220", 1991, 184, (2015, 2019)), _mb("CLA250", 1991, 218, (2013, 2019)),
            _mb("CLA180d", 1461, 109, (2014, 2019), alt=("cdi",)),
            _mb("CLA200d", 2143, 136, (2013, 2019), alt=("cdi",)),
            _mb("CLA220d", 2143, 177, (2013, 2019), alt=("cdi",)))),
        _gen("c118", "C118", (2019, 2025), ("c118", "x118"), facelift=2023, engines=(
            _mb("CLA180", 1332, 136, (2019, 2023)), _mb("CLA200", 1332, 163, (2019, 2025)),
            _mb("CLA220", 1991, 190, (2019, 2023)), _mb("CLA250", 1991, 224, (2019, 2025)),
            _mb("CLA250e", 1332, 218, (2020, 2025)), _mb("CLA180d", 1461, 116, (2019, 2023)),
            _mb("CLA200d", 1950, 150, (2019, 2025)), _mb("CLA220d", 1950, 190, (2019, 2025)))),
        _gen("c174", "C174", (2025, 2027), ("c174",), engines=(
            _ev("CLA 250+", 272, (2025, 2027), ("cla250 plus", "cla 250 plus", "cla250plus")),
            _ev("CLA 350 4MATIC", 354, (2025, 2027), ("cla350", "cla 350")))),
    ),
    (
        _amg("CLA", "35", "hot", (_e("CLA35 AMG 2.0", 1991, "petrol", 306, (2019, 2025)),), ("c118",)),
        _amg("CLA", "45", "super", (
            _e("CLA45 AMG 2.0 C117", 1991, "petrol", 381, (2013, 2019)),
            _e("CLA45 AMG 2.0 C118", 1991, "petrol", 387, (2019, 2025))), ("c117", "c118"), has_s=True),
        _amg("CLA", "45", "super", (_e("CLA45 S AMG 2.0", 1991, "petrol", 421, (2019, 2025)),), ("c118",), s=True),
    ),
    ("saloon", "estate", "coupe"), "small-family",
)

CLC = _mb_model(
    "CLC", "clc", ("clc", "clc class", "clc-class", "clc coupe"),
    (_gen("cl203", "CL203", (2008, 2011), ("cl203",), engines=(
        _mb("CLC160", 1796, 129, (2008, 2011)), _mb("CLC180 Kompressor", 1796, 143, (2008, 2011)),
        _mb("CLC200 Kompressor", 1796, 184, (2008, 2011)), _mb("CLC230", 2497, 204, (2008, 2010)),
        _mb("CLC350", 3498, 272, (2008, 2010)), _mb("CLC200 CDI", 2148, 122, (2008, 2011)),
        _mb("CLC220 CDI", 2148, 150, (2008, 2011)))),),
    (), ("coupe", "hatchback"), "small-family",
)

SLK = _mb_model(
    "SLK", "slk", ("slk", "slk class", "slk-class"),
    (
        _gen("r170", "R170", (1996, 2004), ("r170",), facelift=2000, engines=(
            _mb("SLK200", 1998, 136, (1996, 2004)), _mb("SLK200 Kompressor", 1998, 163, (1996, 2004)),
            _mb("SLK230 Kompressor", 2295, 197, (1996, 2004)), _mb("SLK320", 3199, 218, (2000, 2004)))),
        _gen("r171", "R171", (2004, 2011), ("r171",), facelift=2008, engines=(
            _mb("SLK200 Kompressor", 1796, 184, (2004, 2011)), _mb("SLK280", 2996, 231, (2005, 2009)),
            _mb("SLK300", 2996, 231, (2009, 2011)), _mb("SLK350", 3498, 305, (2004, 2011)))),
        _gen("r172", "R172", (2011, 2016), ("r172",), engines=(
            _mb("SLK200", 1796, 184, (2011, 2016)), _mb("SLK250", 1796, 204, (2011, 2016)),
            _mb("SLK250 CDI", 2143, 204, (2012, 2016), alt=("d",)), _mb("SLK350", 3498, 306, (2011, 2016)))),
    ),
    (
        _amg("SLK", "32", "super", (_e("SLK32 AMG 3.2 V6 Kompressor", 3199, "petrol", 354, (2001, 2004)),), ("r170",)),
        _amg("SLK", "55", "super", (
            _e("SLK55 AMG 5.4 V8", 5439, "petrol", 360, (2004, 2011)),
            _e("SLK55 AMG 5.5 V8", 5461, "petrol", 421, (2012, 2016))), ("r171", "r172")),
    ),
    ("convertible",), "sports", excludes=("slc",),
)

SLC = _mb_model(
    "SLC", "slc", ("slc", "slc class", "slc-class"),
    (_gen("r172", "R172", (2016, 2020), ("r172",), engines=(
        _mb("SLC180", 1595, 156, (2016, 2020)), _mb("SLC200", 1991, 184, (2016, 2020)),
        _mb("SLC300", 1991, 245, (2016, 2020)), _mb("SLC250d", 2143, 204, (2016, 2018)))),),
    (_amg("SLC", "43", "hot", (_e("SLC43 AMG 3.0 V6", 2996, "petrol", 390, (2016, 2020)),), ("r172",)),),
    ("convertible",), "sports",
)

SL = _mb_model(
    "SL", "sl", ("sl", "sl class", "sl-class"),
    (
        _gen("r129", "R129", (1989, 2001), ("r129",), facelift=1998, engines=(
            _mb("SL280", 2799, 204, (1993, 2001)), _mb("SL300", 2960, 190, (1989, 1993)),
            _mb("SL320", 3199, 231, (1993, 2001)), _mb("SL500", 4973, 306, (1989, 2001)),
            _mb("SL600", 5987, 394, (1992, 2001)))),
        _gen("r230", "R230", (2001, 2012), ("r230",), facelift=2008, engines=(
            _mb("SL350", 3498, 316, (2003, 2012)), _mb("SL500", 5461, 388, (2001, 2012)),
            _mb("SL600", 5513, 517, (2003, 2012)))),
        _gen("r231", "R231", (2012, 2020), ("r231",), facelift=2016, engines=(
            _mb("SL350", 3498, 306, (2012, 2015)), _mb("SL400", 2996, 367, (2015, 2020)),
            _mb("SL500", 4663, 455, (2012, 2020)))),
        _gen("r232", "R232", (2022, 2027), ("r232",)),
    ),
    (
        _amg("SL", "43", "hot", (_e("SL43 AMG 2.0", 1991, "petrol", 381, (2023, 2027)),), ("r232",)),
        _amg("SL", "55", "super", (
            _e("SL55 AMG 5.4 V8 Kompressor", 5439, "petrol", 517, (2002, 2008)),
            _e("SL55 AMG 4.0 V8", 3982, "petrol", 476, (2022, 2027))), ("r230", "r232")),
        _amg("SL", "63", "super", (
            _e("SL63 AMG 6.2 V8", 6208, "petrol", 525, (2008, 2012)),
            _e("SL63 AMG 5.5 V8", 5461, "petrol", 585, (2012, 2020)),
            _e("SL63 AMG 4.0 V8", 3982, "petrol", 585, (2022, 2027))), ("r230", "r231", "r232")),
        _amg("SL", "65", "super", (_e("SL65 AMG 6.0 V12", 5980, "petrol", 630, (2004, 2020)),), ("r230", "r231"),
             excludes=("black series",)),
        _perf("SL65 AMG Black Series", "sl65-black-series", ("sl65 black series", "sl black series", "black series"),
              "super", (_e("SL65 Black Series 6.0 V12", 5980, "petrol", 670, (2009, 2010)),), generations=("r230",)),
    ),
    ("convertible",), "sports", excludes=("slk", "slc", "sls", "slr"),
)

SLR = _mb_model(
    "SLR McLaren", "slr", ("slr", "slr mclaren"),
    (_gen("c199", "C199", (2004, 2009), ("c199", "r199"), engines=(
        _e("SLR 5.4 V8 Kompressor", 5439, "petrol", 626, (2004, 2009)),)),),
    (), ("coupe", "convertible"), "sports", std=(),
)

SLS = _mb_model(
    "SLS AMG", "sls", ("sls", "sls amg"),
    (_gen("c197", "C197", (2010, 2015), ("c197", "r197"), engines=(
        _e("SLS AMG 6.2 V8", 6208, "petrol", 571, (2010, 2015)),)),),
    (
        _perf("SLS AMG GT", "gt", ("sls gt", "sls amg gt"), "super",
              (_e("SLS AMG GT 6.2 V8", 6208, "petrol", 591, (2012, 2015)),)),
        _perf("SLS AMG Black Series", "black-series", ("sls black series", "black series"), "super",
              (_e("SLS Black Series 6.2 V8", 6208, "petrol", 631, (2013, 2014)),)),
    ),
    ("coupe", "convertible"), "sports", std=(),
)

_GT_BASE = "re:(?<![a-z0-9])amg gt(?! (?:s|c|r|43|53|55|63|black|4 door|4dr))(?![a-z0-9])"

AMG_GT = _mb_model(
    "AMG GT", "amg-gt", ("amg gt", "mercedes amg gt", "amg gt coupe", "amg gt roadster", "amg gt 4 door"),
    (
        _gen("c190", "C190", (2015, 2021), ("c190", "r190"), facelift=2019),
        _gen("x290", "X290", (2018, 2027), ("x290",), ("4 door", "4dr", "4 door coupe")),
        _gen("c192", "C192", (2023, 2027), ("c192",)),
    ),
    (
        _perf("AMG GT", "gt", (_GT_BASE, "gt v8"), "super",
              (_e("AMG GT 4.0 V8", 3982, "petrol", 476, (2015, 2021)),), generations=("c190",)),
        _perf("AMG GT S", "gt-s", ("gt s", "amg gt s"), "super",
              (_e("AMG GT S 4.0 V8", 3982, "petrol", 522, (2015, 2019)),), generations=("c190",)),
        _perf("AMG GT C", "gt-c", ("gt c", "amg gt c"), "super",
              (_e("AMG GT C 4.0 V8", 3982, "petrol", 557, (2017, 2021)),), generations=("c190",)),
        _perf("AMG GT R", "gt-r", ("gt r", "amg gt r"), "super",
              (_e("AMG GT R 4.0 V8", 3982, "petrol", 585, (2017, 2021)),), generations=("c190",),
              excludes=("gt r pro",)),
        _perf("AMG GT R Pro", "gt-r-pro", ("gt r pro", "amg gt r pro"), "super",
              (_e("AMG GT R Pro 4.0 V8", 3982, "petrol", 585, (2019, 2020)),), generations=("c190",)),
        _perf("AMG GT Black Series", "black-series", ("gt black series", "black series"), "super",
              (_e("AMG GT Black Series 4.0 V8", 3982, "petrol", 730, (2021, 2021)),), generations=("c190",)),
        _perf("AMG GT 43", "gt-43", ("gt 43", "amg gt 43", "gt43"), "hot",
              (_e("AMG GT 43 3.0", 2999, "hybrid", 367, (2019, 2024)),), generations=("x290",)),
        _perf("AMG GT 53", "gt-53", ("gt 53", "amg gt 53", "gt53"), "hot",
              (_e("AMG GT 53 3.0", 2999, "hybrid", 435, (2019, 2024)),), generations=("x290",)),
        _perf("AMG GT 55", "gt-55", ("gt 55", "amg gt 55", "gt55"), "super",
              (_e("AMG GT 55 4.0 V8", 3982, "petrol", 476, (2024, 2027)),), generations=("c192",)),
        _perf("AMG GT 63", "gt-63", ("gt 63", "amg gt 63", "gt63"), "super", (
            _e("AMG GT 63 4.0 V8 X290", 3982, "petrol", 585, (2019, 2024)),
            _e("AMG GT 63 4.0 V8 C192", 3982, "petrol", 585, (2024, 2027))), generations=("x290", "c192"),
              excludes=("gt 63 s", "gt63 s", "gt63s")),
        _perf("AMG GT 63 S", "gt-63-s", ("gt 63 s", "amg gt 63 s", "gt63 s", "gt63s", "gt 63 s e performance"),
              "super", (_e("AMG GT 63 S 4.0 V8", 3982, "petrol", 639, (2019, 2024)),
                        _e("AMG GT 63 S E Performance", 3982, "plugin-hybrid", 843, (2022, 2027))),
              generations=("x290",)),
    ),
    ("coupe", "convertible", "hatchback"), "sports", std=(_std("Night Edition", "night-edition", ("night edition",), tier=4),
                                                         _std("Premium", "premium", ("premium", "premium plus"), tier=3)),
)

# ── SUVs ──────────────────────────────────────────────────────────────────────

GLA = _mb_model(
    "GLA", "gla", ("gla", "gla class", "gla-class"),
    (
        _gen("x156", "X156", (2014, 2020), ("x156",), facelift=2017, engines=(
            _mb("GLA180", 1595, 122, (2014, 2020)), _mb("GLA200", 1595, 156, (2014, 2020)),
            _mb("GLA220", 1991, 184, (2015, 2020)), _mb("GLA250", 1991, 211, (2014, 2020)),
            _mb("GLA180d", 1461, 109, (2015, 2020), alt=("cdi",)),
            _mb("GLA200d", 2143, 136, (2014, 2020), alt=("cdi",)),
            _mb("GLA220d", 2143, 177, (2014, 2020), alt=("cdi",)))),
        _gen("h247", "H247", (2020, 2027), ("h247",), facelift=2023, engines=(
            _mb("GLA180", 1332, 136, (2020, 2023)), _mb("GLA200", 1332, 163, (2020, 2027)),
            _mb("GLA250e", 1332, 218, (2020, 2027)), _mb("GLA200d", 1950, 150, (2020, 2027)),
            _mb("GLA220d", 1950, 190, (2020, 2027)))),
    ),
    (
        _amg("GLA", "35", "hot", (_e("GLA35 AMG 2.0", 1991, "petrol", 306, (2020, 2027)),), ("h247",)),
        _amg("GLA", "45", "super", (
            _e("GLA45 AMG 2.0 X156", 1991, "petrol", 381, (2014, 2020)),
            _e("GLA45 AMG 2.0 H247", 1991, "petrol", 387, (2020, 2023))), ("x156", "h247"), has_s=True),
        _amg("GLA", "45", "super", (_e("GLA45 S AMG 2.0", 1991, "petrol", 421, (2020, 2027)),), ("h247",), s=True),
    ),
    ("suv",), "suv",
)

GLB = _mb_model(
    "GLB", "glb", ("glb", "glb class", "glb-class"),
    (_gen("x247", "X247", (2019, 2027), ("x247",), facelift=2023, engines=(
        _mb("GLB200", 1332, 163, (2019, 2027)), _mb("GLB250", 1991, 224, (2019, 2027)),
        _mb("GLB200d", 1950, 150, (2019, 2027)), _mb("GLB220d", 1950, 190, (2019, 2027)))),),
    (_amg("GLB", "35", "hot", (_e("GLB35 AMG 2.0", 1991, "petrol", 306, (2020, 2027)),), ("x247",)),),
    ("suv",), "suv",
)

GLC = _mb_model(
    "GLC", "glc", ("glc", "glc class", "glc-class", "glc coupe"),
    (
        _gen("x253", "X253", (2015, 2022), ("x253", "c253"), facelift=2019, engines=(
            _mb("GLC200", 1991, 197, (2019, 2022)), _mb("GLC250", 1991, 211, (2015, 2019)),
            _mb("GLC300", 1991, 258, (2019, 2022)), _mb("GLC350e", 1991, 320, (2016, 2019)),
            _mb("GLC300e", 1991, 320, (2019, 2022)), _mb("GLC300de", 1950, 306, (2019, 2022)),
            _mb("GLC220d", 2143, 170, (2015, 2022)), _mb("GLC250d", 2143, 204, (2015, 2019)),
            _mb("GLC300d", 1950, 245, (2019, 2022)))),
        _gen("x254", "X254", (2022, 2027), ("x254", "c254"), engines=(
            _mb("GLC220d", 1993, 197, (2022, 2027)), _mb("GLC300", 1999, 258, (2022, 2027)),
            _mb("GLC300e", 1999, 313, (2023, 2027)), _mb("GLC300de", 1993, 335, (2023, 2027)),
            _mb("GLC400e", 1999, 381, (2023, 2027)))),
    ),
    (
        _amg("GLC", "43", "hot", (
            _e("GLC43 AMG 3.0 V6", 2996, "petrol", 390, (2016, 2022)),
            _e("GLC43 AMG 2.0", 1991, "petrol", 421, (2023, 2027))), ("x253", "x254")),
        _amg("GLC", "63", "super", (_e("GLC63 AMG 4.0 V8", 3982, "petrol", 476, (2017, 2022)),), ("x253",),
             has_s=True),
        _amg("GLC", "63", "super", (
            _e("GLC63 S AMG 4.0 V8", 3982, "petrol", 510, (2017, 2022)),
            _e("GLC63 S E Performance 2.0", 1991, "plugin-hybrid", 680, (2023, 2027))), ("x253", "x254"), s=True),
    ),
    ("suv", "coupe"), "suv",
)

M_CLASS = _mb_model(
    "M-Class", "m-class", ("m class", "m-class", "mclass", "ml", "ml class", "ml-class"),
    (
        _gen("w163", "W163", (1998, 2005), ("w163",), facelift=2002, engines=(
            _mb("ML230", 2295, 150, (1998, 2000)), _mb("ML320", 3199, 218, (1998, 2002)),
            _mb("ML350", 3724, 235, (2002, 2005)), _mb("ML430", 4266, 272, (1999, 2002)),
            _mb("ML500", 4966, 292, (2002, 2005)), _mb("ML270 CDI", 2685, 163, (1999, 2005)),
            _mb("ML400 CDI", 3996, 250, (2001, 2005)))),
        _gen("w164", "W164", (2005, 2011), ("w164",), facelift=2008, engines=(
            _mb("ML280 CDI", 2987, 190, (2005, 2009)), _mb("ML300 CDI", 2987, 204, (2009, 2011), alt=("bluetec",)),
            _mb("ML320 CDI", 2987, 224, (2005, 2009)), _mb("ML350 CDI", 2987, 231, (2009, 2011), alt=("bluetec",)),
            _mb("ML420 CDI", 3996, 306, (2006, 2009)), _mb("ML350", 3498, 272, (2005, 2011)),
            _mb("ML500", 5461, 388, (2005, 2011)))),
        _gen("w166", "W166", (2011, 2015), ("w166",), engines=(
            _mb("ML250 CDI", 2143, 204, (2011, 2015), alt=("bluetec",)),
            _mb("ML350 CDI", 2987, 258, (2011, 2015), alt=("bluetec",)),
            _mb("ML350", 3498, 306, (2011, 2015)), _mb("ML500", 4663, 408, (2012, 2015)))),
    ),
    (
        _amg("ML", "55", "super", (_e("ML55 AMG 5.4 V8", 5439, "petrol", 347, (2000, 2003)),), ("w163",)),
        _amg("ML", "63", "super", (
            _e("ML63 AMG 6.2 V8", 6208, "petrol", 510, (2006, 2011)),
            _e("ML63 AMG 5.5 V8", 5461, "petrol", 525, (2012, 2015))), ("w164", "w166")),
    ),
    ("suv",), "suv",
)

GLE = _mb_model(
    "GLE", "gle", ("gle", "gle class", "gle-class", "gle coupe"),
    (
        _gen("w166", "W166", (2015, 2019), ("w166", "c292"), engines=(
            _mb("GLE250d", 2143, 204, (2015, 2019)), _mb("GLE350d", 2987, 258, (2015, 2019)),
            _mb("GLE400", 2996, 333, (2015, 2019)), _mb("GLE500e", 2996, 442, (2015, 2019)))),
        _gen("v167", "V167", (2019, 2027), ("v167", "w167", "c167"), facelift=2023, engines=(
            _mb("GLE300d", 1950, 269, (2019, 2027)), _mb("GLE350d", 2925, 272, (2019, 2023)),
            _mb("GLE400d", 2925, 330, (2019, 2023)), _mb("GLE350de", 1950, 320, (2020, 2027)),
            _mb("GLE450", 2999, 381, (2019, 2027)), _mb("GLE400e", 1999, 381, (2023, 2027)),
            _mb("GLE450d", 2989, 367, (2023, 2027)))),
    ),
    (
        _amg("GLE", "43", "hot", (_e("GLE43 AMG 3.0 V6", 2996, "petrol", 367, (2015, 2019)),), ("w166",),
             extra=("gle450 amg",)),
        _amg("GLE", "53", "hot", (_e("GLE53 AMG 3.0", 2999, "hybrid", 435, (2019, 2027)),), ("v167",)),
        _amg("GLE", "63", "super", (_e("GLE63 AMG 5.5 V8", 5461, "petrol", 557, (2015, 2019)),), ("w166",),
             has_s=True),
        _amg("GLE", "63", "super", (
            _e("GLE63 S AMG 5.5 V8", 5461, "petrol", 585, (2015, 2019)),
            _e("GLE63 S AMG 4.0 V8", 3982, "hybrid", 612, (2020, 2027))), ("w166", "v167"), s=True),
    ),
    ("suv", "coupe"), "suv",
)

GL_CLASS = _mb_model(
    "GL-Class", "gl-class", ("gl class", "gl-class", "glclass"),
    (
        _gen("x164", "X164", (2006, 2012), ("x164",), facelift=2009, engines=(
            _mb("GL320 CDI", 2987, 224, (2006, 2009)), _mb("GL350 CDI", 2987, 265, (2009, 2012), alt=("bluetec",)),
            _mb("GL420 CDI", 3996, 306, (2006, 2009)), _mb("GL450 CDI", 3996, 306, (2009, 2012)),
            _mb("GL500", 5461, 388, (2006, 2012)))),
        _gen("x166", "X166", (2012, 2016), ("x166",), engines=(
            _mb("GL350 CDI", 2987, 258, (2012, 2016), alt=("bluetec",)), _mb("GL500", 4663, 435, (2012, 2016)))),
    ),
    (_amg("GL", "63", "super", (_e("GL63 AMG 5.5 V8", 5461, "petrol", 557, (2013, 2016)),), ("x166",)),),
    ("suv",), "suv", excludes=("gla", "glb", "glc", "gle", "gls"),
)

GLS = _mb_model(
    "GLS", "gls", ("gls", "gls class", "gls-class"),
    (
        _gen("x166", "X166", (2016, 2019), ("x166",), engines=(
            _mb("GLS350d", 2987, 258, (2016, 2019)), _mb("GLS500", 4663, 455, (2016, 2019)))),
        _gen("x167", "X167", (2019, 2027), ("x167",), facelift=2023, engines=(
            _mb("GLS400d", 2925, 330, (2019, 2023)), _mb("GLS450d", 2989, 367, (2023, 2027)),
            _mb("GLS450", 2999, 381, (2023, 2027)), _mb("GLS580", 3982, 489, (2019, 2027)),
            _e("Maybach GLS600", 3982, "hybrid", 557, (2021, 2027), ("maybach gls", "gls600", "gls 600")))),
    ),
    (_amg("GLS", "63", "super", (
        _e("GLS63 AMG 5.5 V8", 5461, "petrol", 585, (2016, 2019)),
        _e("GLS63 AMG 4.0 V8", 3982, "hybrid", 612, (2020, 2027))), ("x166", "x167")),),
    ("suv",), "suv",
)

G_CLASS = _mb_model(
    "G-Class", "g-class", _cls("G") + ("g wagon", "g-wagon", "gwagon", "g wagen", "gelandewagen", "g wagon"),
    (
        _gen("w463", "W463", (1990, 2018), ("w463",), facelift=2012, engines=(
            _mb("G320", 3199, 215, (1994, 2001)), _mb("G400 CDI", 3996, 250, (2001, 2006)),
            _mb("G500", 5461, 388, (1998, 2018)), _mb("G270 CDI", 2685, 156, (2002, 2006)),
            _mb("G320 CDI", 2987, 224, (2006, 2009)), _mb("G350 CDI", 2987, 245, (2009, 2018), alt=("bluetec", "d")))),
        _gen("w463a", "W463A", (2018, 2027), ("w463a", "w464"), ("new g class", "2018 g class"), engines=(
            _mb("G350d", 2925, 286, (2019, 2023)), _mb("G400d", 2925, 330, (2019, 2027)),
            _mb("G500", 3982, 422, (2018, 2027)),
            _ev("G580", 587, (2024, 2027), ("g580", "g 580", "g580 eq", "g580 with eq technology")))),
    ),
    (
        _amg("G", "55", "super", (
            _e("G55 AMG 5.4 V8", 5439, "petrol", 354, (1999, 2004)),
            _e("G55 AMG 5.4 V8 Kompressor", 5439, "petrol", 507, (2004, 2012))), ("w463",)),
        _amg("G", "63", "super", (
            _e("G63 AMG 5.5 V8", 5461, "petrol", 544, (2012, 2018)),
            _e("G63 AMG 4.0 V8", 3982, "petrol", 585, (2018, 2027))), ("w463", "w463a")),
        _amg("G", "65", "super", (_e("G65 AMG 6.0 V12", 5980, "petrol", 612, (2012, 2018)),), ("w463",)),
    ),
    ("suv",), "suv",
)

R_CLASS = _mb_model(
    "R-Class", "r-class", _cls("R"),
    (_gen("w251", "W251", (2006, 2012), ("w251", "v251"), facelift=2010, engines=(
        _mb("R280 CDI", 2987, 190, (2006, 2009)), _mb("R300 CDI", 2987, 204, (2009, 2012)),
        _mb("R320 CDI", 2987, 224, (2006, 2009)), _mb("R350 CDI", 2987, 265, (2009, 2012), alt=("bluetec",)),
        _mb("R350", 3498, 272, (2006, 2012)), _mb("R500", 4966, 306, (2006, 2008)))),),
    (_amg("R", "63", "super", (_e("R63 AMG 6.2 V8", 6208, "petrol", 510, (2007, 2008)),), ("w251",)),),
    ("mpv",), "mpv",
)

# ── EQ (electric) ─────────────────────────────────────────────────────────────


def _eq_model(name, gens, body, segment, perf=(), excludes=()) -> Model:
    code = name.lower()
    return _mb_model(name, code.replace(" ", "-"), (code, code.replace(" ", ""), f"mercedes {code}"),
                     gens, perf, body, segment, excludes=excludes)


def _eqe(prefix, num, ps, years) -> Engine:
    p = prefix.lower()
    return _ev(f"{prefix} {num}", ps, years, (f"{p}{num}", f"{p} {num}"))


EQ_MODELS = (
    _eq_model("EQA", (_gen("h243", "H243", (2021, 2027), ("h243",), facelift=2024, engines=(
        _eqe("EQA", "250", 190, (2021, 2027)), _eqe("EQA", "250+", 190, (2024, 2027)),
        _eqe("EQA", "300", 228, (2021, 2027)), _eqe("EQA", "350", 292, (2021, 2027)))),), ("suv",), "suv"),
    _eq_model("EQB", (_gen("x243", "X243", (2021, 2027), ("x243",), facelift=2024, engines=(
        _eqe("EQB", "250", 190, (2022, 2027)), _eqe("EQB", "300", 228, (2021, 2027)),
        _eqe("EQB", "350", 292, (2021, 2027)))),), ("suv",), "suv"),
    _eq_model("EQC", (_gen("n293", "N293", (2019, 2024), ("n293",), engines=(
        _eqe("EQC", "400", 408, (2019, 2024)),)),), ("suv",), "suv"),
    _eq_model("EQE", (_gen("v295", "V295", (2022, 2027), ("v295",), engines=(
        _eqe("EQE", "300", 245, (2022, 2027)), _eqe("EQE", "350", 292, (2022, 2027)),
        _eqe("EQE", "500", 408, (2023, 2027)))),), ("saloon",), "exec",
        excludes=("eqe suv",), perf=(_amg("EQE", "43", "hot", (_ev("AMG EQE 43", 476, (2022, 2027)),), ("v295",)),
         _amg("EQE", "53", "super", (_ev("AMG EQE 53", 626, (2022, 2027)),), ("v295",)))),
    _eq_model("EQE SUV", (_gen("x294", "X294", (2023, 2027), ("x294",), engines=(
        _eqe("EQE", "350 SUV", 292, (2023, 2027)), _eqe("EQE", "500 SUV", 408, (2023, 2027)))),),
        ("suv",), "suv"),
    _eq_model("EQS", (_gen("v297", "V297", (2021, 2027), ("v297",), engines=(
        _eqe("EQS", "450+", 333, (2021, 2027)), _eqe("EQS", "580", 523, (2021, 2027)))),), ("saloon",), "luxury",
        excludes=("eqs suv",), perf=(_amg("EQS", "53", "super", (_ev("AMG EQS 53", 658, (2022, 2027)),), ("v297",)),)),
    _eq_model("EQS SUV", (_gen("x296", "X296", (2022, 2027), ("x296",), engines=(
        _eqe("EQS", "450 SUV", 360, (2022, 2027)), _eqe("EQS", "580 SUV", 544, (2022, 2027)))),),
        ("suv",), "luxury"),
    _eq_model("EQV", (_gen("w447", "W447", (2020, 2027), ("w447",), engines=(
        _eqe("EQV", "300", 204, (2020, 2027)),)),), ("mpv",), "mpv"),
)

# ── Vans / MPVs / pickup ──────────────────────────────────────────────────────

_VAN_TRIMS = (
    _std("Pure", "pure", ("pure",), tier=1),
    _std("Progressive", "progressive", ("progressive",), tier=2),
    _std("Premium", "premium", ("premium",), tier=3),
    _std("Select", "select", ("select",), tier=3),
    _std("Sport", "sport", ("sport", "sport x"), tier=4, excludes=("amg sport",)),
    _std("AMG Line", "amg-line", ("amg line",), tier=4),
    _std("SE", "se", ("se",), tier=2),
    _std("Dualiner", "dualiner", ("dualiner", "dual liner", "crew cab", "crewcab"), tier=2),
    _std("Traveliner", "traveliner", ("traveliner", "travel liner"), tier=2),
    _std("Tourer", "tourer", ("tourer", "tourer pro", "tourer select", "tourer base"), tier=2),
    _std("Mixto", "mixto", ("mixto",), tier=2),
    _std("Worker", "worker", ("worker",), tier=1),
    _std("Exclusive", "exclusive", ("exclusive",), tier=3),
    _std("Night Edition", "night-edition", ("night edition",), tier=4),
)

V_CLASS = _mb_model(
    "V-Class", "v-class", _cls("V"),
    (
        _gen("w638", "W638", (1996, 2003), ("w638",), engines=(
            _mb("V220 CDI", 2151, 122, (1999, 2003)), _mb("V230", 2295, 143, (1996, 2003)),
            _mb("V280", 2792, 174, (1997, 2003)))),
        _gen("w447", "W447", (2014, 2027), ("w447",), facelift=2019, engines=(
            _mb("V220d", 2143, 163, (2014, 2019), alt=("cdi", "bluetec")),
            _mb("V250d", 2143, 190, (2014, 2019), alt=("cdi", "bluetec")),
            _mb("V300d", 1950, 239, (2019, 2027)))),
    ),
    (), ("mpv",), "mpv", excludes=("marco polo",),
    std=(
        _std("SE", "se", ("se",), tier=2), _std("Sport", "sport", ("sport",), tier=3, excludes=("amg sport",)),
        _std("AMG Line", "amg-line", ("amg line",), tier=4), _std("Exclusive", "exclusive", ("exclusive",), tier=3),
        _std("Select", "select", ("select",), tier=3), _std("Avantgarde", "avantgarde", ("avantgarde",), tier=3),
        _std("Night Edition", "night-edition", ("night edition",), tier=4)),
)

MARCO_POLO = _mb_model(
    "Marco Polo", "marco-polo", ("marco polo", "marcopolo", "v class marco polo", "viano marco polo"),
    (
        _gen("w639", "W639", (2004, 2014), ("w639",), engines=(
            _e("Marco Polo 2.2 CDI", 2148, "diesel", 150, (2004, 2014), ("2.2 cdi",)),
            _e("Marco Polo 3.0 CDI", 2987, "diesel", 204, (2006, 2014), ("3.0 cdi",)))),
        _gen("w447", "W447", (2015, 2027), ("w447",), engines=(
            _mb("V220d", 2143, 163, (2015, 2019)), _mb("V250d", 2143, 190, (2015, 2027)),
            _mb("V300d", 1950, 239, (2019, 2027)))),
    ),
    (), ("mpv",), "mpv",
    std=(_std("Horizon", "horizon", ("horizon", "marco polo horizon"), tier=2),
         _std("Activity", "activity", ("activity", "marco polo activity"), tier=2),
         _std("Sport", "sport", ("sport",), tier=3), _std("AMG Line", "amg-line", ("amg line",), tier=4)),
)

VIANO = _mb_model(
    "Viano", "viano", ("viano",),
    (_gen("w639", "W639", (2003, 2014), ("w639",), facelift=2010, engines=(
        _e("Viano 2.0 CDI", 2148, "diesel", 116, (2004, 2014), ("2.0 cdi",)),
        _e("Viano 2.2 CDI", 2143, "diesel", 163, (2004, 2014), ("2.2 cdi",)),
        _e("Viano 3.0 CDI", 2987, "diesel", 224, (2006, 2014), ("3.0 cdi",)),
        _e("Viano 3.5", 3498, "petrol", 258, (2006, 2014), ("3.5 v6",)))),),
    (), ("mpv",), "mpv", excludes=("marco polo",),
    std=(_std("Ambiente", "ambiente", ("ambiente",), tier=3), _std("Trend", "trend", ("trend",), tier=2),
         _std("Fun", "fun", ("fun",), tier=2), _std("X-Clusive", "x-clusive", ("x clusive", "xclusive"), tier=3),
         _std("Sport", "sport", ("sport",), tier=4)),
)


def _vito_engines(codes, cc, years):
    return tuple(_van("vito", str(c), cc, ps, years) for c, ps in codes)


VITO = _mb_model(
    "Vito", "vito", ("vito", "vito van", "vito tourer", "vito crew", "vito dualiner"),
    (
        _gen("w638", "W638", (1996, 2003), ("w638",), engines=(
            _van("vito", "108", 2151, 82, (1999, 2003)), _van("vito", "110", 2151, 102, (1999, 2003)),
            _van("vito", "112", 2151, 122, (1999, 2003)), _van("vito", "110D", 2299, 98, (1996, 1999), suffix="td"))),
        _gen("w639", "W639", (2003, 2014), ("w639",), facelift=2010, engines=(
            _vito_engines(((109, 88), (111, 109), (113, 136), (115, 150), (116, 163), (122, 224)), 2148, (2003, 2014))
            + (_van("vito", "120", 2987, 204, (2006, 2010)), _van("vito", "126", 3498, 258, (2006, 2014), fuel="petrol",
                                                              suffix="v6")))),
        _gen("w447", "W447", (2014, 2027), ("w447",), facelift=2020, engines=(
            _vito_engines(((109, 88), (111, 114), (114, 136), (116, 163), (119, 190), (110, 102)), 2143, (2014, 2027))
            + (_ev("eVito", 116, (2019, 2027), ("e vito", "evito tourer")),))),
    ),
    (), ("van", "mpv"), "van", std=_VAN_TRIMS,
)


def _sprinter_engines(weights, powers, cc, years):
    return tuple(_van("sprinter", f"{w}{p:02d}", cc, ps, years) for w in weights for p, ps in powers)


SPRINTER = _mb_model(
    "Sprinter", "sprinter", ("sprinter", "sprinter van", "sprinter minibus", "sprinter camper"),
    (
        _gen("t1n", "T1N", (1995, 2006), ("t1n", "w901", "w902", "w903", "w904", "w905"), facelift=2000,
             engines=_sprinter_engines((2, 3, 4), ((8, 82), (11, 109), (13, 129), (16, 156)), 2148, (2000, 2006))),
        _gen("ncv3", "NCV3", (2006, 2018), ("ncv3", "w906"), facelift=2013,
             engines=_sprinter_engines((2, 3, 5), ((9, 88), (10, 95), (11, 109), (13, 129), (16, 163), (19, 190)),
                                       2143, (2006, 2018))),
        _gen("w907", "W907", (2018, 2027), ("w907", "w910"), facelift=2023,
             engines=_sprinter_engines((2, 3, 4, 5), ((11, 114), (14, 143), (16, 163), (17, 170), (19, 190)),
                                       2143, (2018, 2027)) + (_ev("eSprinter", 116, (2019, 2027), ("e sprinter",)),)),
    ),
    (), ("van",), "van", std=_VAN_TRIMS,
)

CITAN = _mb_model(
    "Citan", "citan", ("citan", "citan van", "citan tourer"),
    (
        _gen("w415", "W415", (2012, 2021), ("w415",), engines=(
            _van("citan", "108", 1461, 75, (2012, 2021)), _van("citan", "109", 1461, 90, (2012, 2021)),
            _van("citan", "111", 1461, 110, (2013, 2021)),
            _van("citan", "112", 1192, 114, (2013, 2021), fuel="petrol", suffix="blueefficiency"))),
        _gen("w420", "W420", (2022, 2027), ("w420",), engines=(
            _van("citan", "110", 1461, 95, (2022, 2027)), _van("citan", "112", 1461, 116, (2022, 2027)),
            _van("citan", "113", 1333, 131, (2022, 2027), fuel="petrol", suffix="t"),
            _ev("eCitan", 122, (2022, 2027), ("e citan",)))),
    ),
    (), ("van", "mpv"), "van", std=_VAN_TRIMS,
)

T_CLASS = _mb_model(
    "T-Class", "t-class", _cls("T"),
    (_gen("w420", "W420", (2022, 2027), ("w420",), engines=(
        _mb("T180", 1333, 131, (2022, 2027)), _mb("T180d", 1461, 116, (2022, 2027)),
        _ev("EQT", 122, (2022, 2027), ("eqt", "eqt 200")))),),
    (), ("mpv",), "mpv",
)

X_CLASS = _mb_model(
    "X-Class", "x-class", _cls("X") + ("x class pickup",),
    (_gen("470", "470", (2017, 2020), extra=("w470",), engines=(
        _mb("X220d", 2298, 163, (2017, 2020)), _mb("X250d", 2298, 190, (2017, 2020)),
        _mb("X350d", 2987, 258, (2018, 2020)))),),
    (), ("pickup",), "van",
    std=(_std("Pure", "pure", ("pure",), tier=1), _std("Progressive", "progressive", ("progressive",), tier=2),
         _std("Power", "power", ("power",), tier=3)),
)

VANEO = _mb_model(
    "Vaneo", "vaneo", ("vaneo",),
    (_gen("w414", "W414", (2002, 2005), ("w414",), engines=(
        _e("Vaneo 1.6", 1598, "petrol", 102, (2002, 2005)), _e("Vaneo 1.7 CDI", 1689, "diesel", 91, (2002, 2005)))),),
    (), ("mpv",), "mpv", std=(_std("Ambiente", "ambiente", ("ambiente",), tier=2),
                               _std("Trend", "trend", ("trend",), tier=2)),
)

MERCEDES_MODELS = (
    A_CLASS, B_CLASS, C_CLASS, E_CLASS, S_CLASS, MAYBACH_S_CLASS, CL_CLASS, CLE, CLK, CLS, CLA, CLC,
    SLK, SLC, SL, SLR, SLS, AMG_GT, GLA, GLB, GLC, M_CLASS, GLE, GL_CLASS, GLS, G_CLASS, R_CLASS,
) + EQ_MODELS + (V_CLASS, MARCO_POLO, VIANO, VITO, SPRINTER, CITAN, T_CLASS, X_CLASS, VANEO)


# ═════════════════════════════════════════════════════════════════════════════
# Smart
# ═════════════════════════════════════════════════════════════════════════════

_SMART_TRIMS = (
    _std("Pure", "pure", ("pure", "pure plus"), tier=1),
    _std("Pulse", "pulse", ("pulse",), tier=2),
    _std("Passion", "passion", ("passion",), tier=3),
    _std("Prime", "prime", ("prime", "prime premium", "prime premium plus", "prime sport"), tier=3),
    _std("Proxy", "proxy", ("proxy",), tier=3),
    _std("Edition", "edition", ("edition 1", "edition one", "black edition", "white edition", "night sky edition",
                                "urban shadow", "greystyle", "cityflame", "edition 21"), tier=3),
    _std("Brabus Line", "brabus-line", ("brabus line", "brabus style", "brabus sport", "brabus sport pack",
                                        "brabus styling", "brabus wheels", "brabus alloys", "brabus pack"), tier=4),
)
_BRABUS_EXCL = ("brabus line", "brabus style", "brabus sport pack", "brabus styling", "brabus pack",
                "brabus wheels", "brabus alloys")

SMART_FORTWO = Model(
    name="ForTwo", slug="fortwo",
    aliases=("fortwo", "for two", "for-two", "city coupe", "city-coupe", "citycoupe", "city cabrio",
             "fortwo coupe", "fortwo cabrio", "eq fortwo"),
    segment="city", body_types=("hatchback", "convertible"),
    generations=(
        _gen("w450", "W450", (1998, 2007), ("w450",), ("mk1", "450"), facelift=2003, engines=(
            _e("0.6", 599, "petrol", 61, (1998, 2003), ("0.6",)), _e("0.7", 698, "petrol", 61, (2003, 2007), ("0.7",)),
            _e("0.8 CDI", 799, "diesel", 41, (1999, 2007), ("0.8 cdi", "cdi")))),
        _gen("w451", "W451", (2007, 2014), ("w451",), ("mk2", "451"), facelift=2010, engines=(
            _e("1.0", 999, "petrol", 71, (2007, 2014), ("1.0 mhd", "mhd")),
            _e("1.0 Turbo", 999, "petrol", 84, (2007, 2014), ("1.0 turbo",)),
            _e("0.8 CDI", 799, "diesel", 54, (2007, 2014), ("0.8 cdi", "cdi")),
            _ev("Electric Drive", 75, (2012, 2014), ("electric drive", "ed")))),
        _gen("w453", "W453", (2014, 2024), ("w453", "c453", "a453"), ("mk3", "453"), engines=(
            _e("1.0", 999, "petrol", 71, (2014, 2019), ("1.0",)),
            _e("0.9 Turbo", 898, "petrol", 90, (2014, 2019), ("0.9 turbo", "0.9")),
            _ev("EQ", 82, (2017, 2024), ("eq", "electric drive", "eq fortwo")))),
    ),
    trims=(
        _perf("Brabus", "brabus", ("brabus", "brabus xclusive", "brabus exclusive", "brabus tailor made"), "hot", (
            _e("Brabus 0.7", 698, "petrol", 74, (2003, 2007)),
            _e("Brabus 1.0 Turbo", 999, "petrol", 102, (2008, 2014)),
            _e("Brabus 0.9 Turbo", 898, "petrol", 109, (2016, 2019))), excludes=_BRABUS_EXCL),
    ) + _SMART_TRIMS,
)

SMART_FORFOUR = Model(
    name="ForFour", slug="forfour", aliases=("forfour", "for four", "for-four", "eq forfour"),
    segment="city", body_types=("hatchback",),
    generations=(
        _gen("w454", "W454", (2004, 2006), ("w454",), ("454",), engines=(
            _e("1.1", 1124, "petrol", 75, (2004, 2006), ("1.1",)), _e("1.3", 1332, "petrol", 95, (2004, 2006), ("1.3",)),
            _e("1.5", 1499, "petrol", 109, (2004, 2006), ("1.5",)),
            _e("1.5 CDI", 1493, "diesel", 95, (2004, 2006), ("1.5 cdi", "cdi")))),
        _gen("w453", "W453", (2014, 2021), ("w453",), ("453",), engines=(
            _e("1.0", 999, "petrol", 71, (2014, 2019), ("1.0",)),
            _e("0.9 Turbo", 898, "petrol", 90, (2014, 2019), ("0.9 turbo", "0.9")),
            _ev("EQ", 82, (2017, 2021), ("eq", "eq forfour")))),
    ),
    trims=(
        _perf("Brabus", "brabus", ("brabus", "brabus xclusive", "brabus exclusive"), "hot", (
            _e("Brabus 1.5 Turbo", 1468, "petrol", 177, (2005, 2006)),
            _e("Brabus 0.9 Turbo", 898, "petrol", 109, (2016, 2019))), excludes=_BRABUS_EXCL),
    ) + _SMART_TRIMS,
)

SMART_ROADSTER = Model(
    name="Roadster", slug="roadster", aliases=("roadster", "roadster coupe", "smart roadster"),
    segment="sports", body_types=("convertible", "coupe"),
    generations=(_gen("w452", "W452", (2003, 2006), ("w452",), ("452",), engines=(
        _e("0.7", 698, "petrol", 82, (2003, 2006), ("0.7",)),)),),
    trims=(
        _perf("Brabus", "brabus", ("brabus", "brabus roadster", "brabus v6"), "hot",
              (_e("Brabus 0.7", 698, "petrol", 101, (2003, 2006)),), excludes=_BRABUS_EXCL),
    ) + _SMART_TRIMS,
)

_SMART_NEW_TRIMS = (
    _std("Pro", "pro", ("pro", "pro plus"), tier=2),
    _std("Premium", "premium", ("premium",), tier=3),
    _std("Pulse", "pulse", ("pulse",), tier=3),
    _std("Launch Edition", "launch-edition", ("launch edition", "25th anniversary edition"), tier=3),
)


def _smart_new(num, gen_slug, years, body, segment, brabus_ps, base_ps) -> Model:
    return Model(
        name=f"#{num}", slug=f"number-{num}",
        aliases=(f"#{num}", f"smart #{num}", f"smart {num}", f"hashtag {num}", f"hashtag{num}", f"number {num}"),
        segment=segment, body_types=body,
        generations=(_gen(gen_slug, gen_slug.upper(), years, (gen_slug,), engines=(
            _ev(f"#{num} Pro", base_ps, years, (f"#{num} pro",)),)),),
        trims=(_perf("Brabus", "brabus", ("brabus",), "super",
                     (_ev(f"#{num} Brabus", brabus_ps, years),), excludes=_BRABUS_EXCL),) + _SMART_NEW_TRIMS,
    )


SMART_MODELS = (
    SMART_FORTWO, SMART_FORFOUR, SMART_ROADSTER,
    _smart_new(1, "hx11", (2023, 2027), ("suv",), "small-family", 428, 272),
    _smart_new(3, "hc11", (2024, 2027), ("suv", "coupe"), "small-family", 428, 272),
    _smart_new(5, "hy11", (2025, 2027), ("suv",), "family", 646, 363),
)


# ═════════════════════════════════════════════════════════════════════════════

MAKES = [
    Make("BMW", "bmw", ("bmw", "b.m.w", "beemer", "bimmer", "bmw m"), BMW_MODELS),
    Make("Alpina", "alpina", ("alpina", "bmw alpina", "alpina bmw"), ALPINA_MODELS),
    Make("Mini", "mini", ("mini", "bmw mini", "mini cooper"), MINI_MODELS),
    Make("Mercedes-Benz", "mercedes-benz",
         ("mercedes-benz", "mercedes benz", "mercedes", "merc", "merc benz", "mercedez", "mercedes amg",
          "mercedes-amg", "mb", "benz", "mercedes maybach"), MERCEDES_MODELS),
    Make("Smart", "smart", ("smart", "smart car", "mcc smart"), SMART_MODELS),
]
