"""
catalogue/vag.py

UK catalogue data for the Volkswagen Group makes: Volkswagen (cars and commercials),
Audi, SEAT, Cupra, Skoda and Porsche. Pure data built with schema.py dataclasses and
a few small helpers; read by the decoder and the matcher through catalogue.all_makes().

Notes on choices made here:
- Golf Mk7.5 (2017-2020) and Mk8.5 (2024-) are their own generations ("mk7-5",
  "mk8-5"): UK titles say so and the market prices them apart. Elsewhere a facelift
  is a facelift_year.
- Performance derivatives (GTI, GTD, R, R32, S3, RS6, vRS, Cupra, Porsche Carrera /
  Turbo / GT3...) are perf_badge trims of their model; special editions of a
  performance model (GTI Clubsport, Edition 40, TCR, Cupra R, RS6 Performance...)
  are their own perf_badge trims so they never mix with the base performance car.
- Cupra is a make from 2018 (Ateca) / 2020 (Formentor, Leon). Before that "SEAT Leon
  Cupra" / "SEAT Ibiza Cupra" are perf trims of the SEAT model.
- Every Porsche 911 / Boxster / Cayman / Cayenne / Macan / Panamera / Taycan variant
  above the base car is a perf_badge trim; on the 911 the base Carrera is one too.
"""
import re
from dataclasses import replace

from app.services.vehicle_identity.normalise import normalise
from app.services.vehicle_identity.schema import Engine, Generation, Make, Model, Trim

# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------

_ROMAN = {1: "i", 2: "ii", 3: "iii", 4: "iv", 5: "v", 6: "vi", 7: "vii", 8: "viii", 9: "ix"}
_ORD = {1: "1st", 2: "2nd", 3: "3rd", 4: "4th", 5: "5th", 6: "6th", 7: "7th", 8: "8th", 9: "9th"}


def _slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower().replace("&", " ")).strip("-")


def _uniq(items) -> tuple[str, ...]:
    seen: list[str] = []
    for item in items:
        if item and item not in seen:
            seen.append(item)
    return tuple(seen)


def _mk(n: int, *extra: str) -> tuple[str, ...]:
    """Mark-number aliases: mk6, mk 6, mark 6, mkvi, mk vi, 6th gen, + extras."""
    r = _ROMAN[n]
    return _uniq((*extra, f"mk{n}", f"mk {n}", f"mark {n}", f"mk{r}", f"mk {r}",
                  f"{_ORD[n]} gen", f"{_ORD[n]} generation"))


def E(label: str, cc: int | None, fuel: str, ps: int | None = None, *aliases: str,
      years: tuple[int, int] | None = None) -> Engine:
    return Engine(label, cc, fuel, ps, aliases=tuple(aliases), years=years)


def G(slug: str, name: str, years: tuple[int, int], *aliases: str, fl: int | None = None,
      engines: tuple[Engine, ...] = ()) -> Generation:
    return Generation(slug, name, years, aliases=_uniq(aliases), facelift_year=fl, engines=engines)


def T(name: str, *aliases: str, tier: int = 2, gens: tuple[str, ...] = (),
      years: tuple[int, int] | None = None, excludes: tuple[str, ...] = (),
      slug: str | None = None, perf: str = "std", engines: tuple[Engine, ...] = (),
      name_alias: bool = True) -> Trim:
    """A non-performance-badge trim. The lowercased name is an alias unless name_alias=False."""
    al = _uniq(((name.lower(),) if name_alias else ()) + aliases)
    return Trim(name, slug or _slug(name), aliases=al, tier=tier, performance=perf,
                perf_badge=False, years=years, generations=gens, engines=engines,
                excludes=excludes)


def P(name: str, *aliases: str, perf: str = "hot", engines: tuple[Engine, ...],
      gens: tuple[str, ...] = (), years: tuple[int, int] | None = None,
      excludes: tuple[str, ...] = (), slug: str | None = None,
      name_alias: bool = True) -> Trim:
    """A performance-badge trim (a distinct performance model; tier 5)."""
    al = _uniq(((name.lower(),) if name_alias else ()) + aliases)
    return Trim(name, slug or _slug(name), aliases=al, tier=5, performance=perf,
                perf_badge=True, years=years, generations=gens, engines=engines,
                excludes=excludes)


def _model_prefixed(trims: tuple[Trim, ...], model_aliases: tuple[str, ...]) -> tuple[Trim, ...]:
    """Tidy trim aliases that start with the model name ("golf r", "cayenne turbo").

    The decoder scans all trim phrases with one regex, so "golf r" would swallow the
    start of "golf r line" and hide "r line". An alias "<model> <x>" is dropped when
    "<x>" is itself an alias of the trim; otherwise it becomes a raw regex that refuses
    the continuations other trims' aliases start with ("golf r" not before "line").
    """
    def norm(a: str) -> str:
        return normalise(a, drop_noise=False)

    prefixes = sorted({norm(a) for a in model_aliases}, key=len, reverse=True)
    plain = [[norm(a) for a in t.aliases if not a.startswith("re:")] for t in trims]
    out = []
    for ti, t in enumerate(trims):
        new_aliases = []
        for a in t.aliases:
            na = norm(a) if not a.startswith("re:") else ""
            matching = [p for p in prefixes if na.startswith(p + " ")]
            if not matching:
                new_aliases.append(a)
                continue
            if any(na[len(p) + 1:] in plain[ti] for p in matching):
                continue
            rest = na[len(matching[0]) + 1:]
            conts = sorted({o[len(rest) + 1:].split()[0] for oi, aliases in enumerate(plain) if oi != ti
                            for o in aliases if o.startswith(rest + " ")})
            if conts:
                guard = "|".join(re.escape(c) for c in conts)
                new_aliases.append(f"re:\\b{re.escape(na)}\\b(?! (?:{guard})\\b)")
            else:
                new_aliases.append(a)
        out.append(replace(t, aliases=_uniq(new_aliases)))
    return tuple(out)


def M(name: str, *aliases: str, gens: tuple[Generation, ...], trims: tuple[Trim, ...] = (),
      body: tuple[str, ...] = ("hatchback",), segment: str | None = None,
      excludes: tuple[str, ...] = (), slug: str | None = None) -> Model:
    model_aliases = _uniq((name.lower(),) + aliases)
    return Model(name, slug or _slug(name), aliases=model_aliases,
                 generations=gens, trims=_model_prefixed(trims, model_aliases), body_types=body,
                 segment=segment, excludes=excludes)


# ---------------------------------------------------------------------------
# shared VW-group trims
# ---------------------------------------------------------------------------

def _black_edition(*perf_words: str, tier: int = 4, gens: tuple[str, ...] = ()) -> Trim:
    return T("Black Edition", "black ed", "black-edition", tier=tier, gens=gens,
             excludes=perf_words)


VW_S = T("S", "s", tier=1, name_alias=False, excludes=("s line", "gti clubsport s"))
VW_E = T("E", "golf e", "polo e", "lupo e", tier=1, name_alias=False)
VW_SE = T("SE", "se nav", "se navigation", "se-nav", tier=2)
VW_MATCH = T("Match", tier=2, excludes=("match edition",))
VW_MATCH_ED = T("Match Edition", "match ed", tier=3)
VW_RLINE = T("R-Line", "r line", "rline", "r-line edition", "r line edition", "r-line tech", tier=4)
VW_LIFE = T("Life", tier=1, excludes=("caddy life", "maxi life", "max life"))
VW_STYLE = T("Style", tier=3)
VW_ACTIVE = T("Active", tier=2)
VW_UNITED = T("United", tier=2)
VW_TWIST = T("Twist", tier=1)
VW_BLUEMOTION = T("Bluemotion", "blue motion", tier=2,
                  excludes=("bluemotion tech", "bluemotion technology", "bmt", "blue motion tech"))
VW_HIGHLINE = T("Highline", tier=3)
VW_TRENDLINE = T("Trendline", tier=2)
VW_COMFORTLINE = T("Comfortline", tier=2)
VW_STARTLINE = T("Startline", tier=1)
VW_ELEGANCE = T("Elegance", tier=3)
VW_SEL = T("SEL", tier=3)
VW_DESIGN = T("Design", tier=2)
VW_SPORT = T("Sport", tier=2)
VW_EXECUTIVE = T("Executive", tier=3)
_EDITION_EX = ("black edition", "special edition", "first edition", "1st edition", "launch edition",
               "final edition", "match edition", "sport edition", "colour edition", "color edition",
               "design edition", "matt edition", "ocean edition", "vz edition", "edition 1", "edition 30",
               "edition 35", "edition 40", "r-line edition", "r line edition", "limited edition",
               "elegance edition", "fender edition", "style edition", "platinum edition", "se l first edition")
VW_EDITION = T("Edition", tier=3, excludes=_EDITION_EX)

_VW_PERF = ("gti", "gtd", "gte", "golf r", "polo r", "r32", "clubsport", "tcr", "r black edition",
            "t-roc r", "tiguan r", "arteon r", "touareg r", "golf r black")

# ---------------------------------------------------------------------------
# Volkswagen — Golf
# ---------------------------------------------------------------------------

_GOLF_GENS = (
    G("mk2", "Mk2", (1985, 1992), *_mk(2, "19e", "1g", "typ 1g")),
    G("mk3", "Mk3", (1991, 1999), *_mk(3, "1h", "typ 1h"), engines=(
        E("1.4", 1391, "petrol", 60), E("1.6", 1598, "petrol", 100), E("1.8", 1781, "petrol", 90),
        E("2.0 8v", 1984, "petrol", 115), E("1.9 TD", 1896, "diesel", 75, "1.9 td"),
        E("1.9 TDI 90", 1896, "diesel", 90, "tdi 90"), E("1.9 TDI 110", 1896, "diesel", 110, "tdi 110"),
        E("1.9 SDI", 1896, "diesel", 64, "sdi"),
    )),
    G("mk4", "Mk4", (1997, 2004), *_mk(4, "1j", "typ 1j"), engines=(
        E("1.4 16v", 1390, "petrol", 75), E("1.6", 1595, "petrol", 100), E("1.6 FSI", 1598, "petrol", 110),
        E("2.0 8v", 1984, "petrol", 115), E("1.8T 150", 1781, "petrol", 150, "1.8t", "1.8 t", "20v turbo"),
        E("2.3 V5", 2324, "petrol", 150, "v5"), E("2.8 V6", 2792, "petrol", 204, "v6"),
        E("1.9 SDI", 1896, "diesel", 68, "sdi"), E("1.9 TDI 90", 1896, "diesel", 90, "tdi 90"),
        E("1.9 TDI 100", 1896, "diesel", 100, "tdi 100", "pd100"),
        E("1.9 TDI 110", 1896, "diesel", 110, "tdi 110"), E("1.9 TDI 115", 1896, "diesel", 115, "pd115"),
        E("1.9 TDI 130", 1896, "diesel", 130, "pd130", "tdi 130"),
        E("1.9 TDI 150", 1896, "diesel", 150, "pd150", "tdi 150", "arl"),
    )),
    G("mk5", "Mk5", (2003, 2009), *_mk(5, "1k", "typ 1k", "a5", "pq35"), engines=(
        E("1.4", 1390, "petrol", 80), E("1.6", 1595, "petrol", 102), E("1.6 FSI", 1598, "petrol", 115),
        E("1.4 TSI 122", 1390, "petrol", 122, "tsi 122"), E("1.4 TSI 140", 1390, "petrol", 140, "tsi 140"),
        E("1.4 TSI 170", 1390, "petrol", 170, "tsi 170", "twincharger"), E("2.0 FSI", 1984, "petrol", 150, "fsi"),
        E("1.9 TDI 105", 1896, "diesel", 105, "tdi 105", "pd105"), E("1.9 TDI 90", 1896, "diesel", 90),
        E("2.0 TDI 140", 1968, "diesel", 140, "tdi 140", "pd140"), E("2.0 TDI 170", 1968, "diesel", 170, "tdi 170"),
        E("2.0 SDI", 1968, "diesel", 75, "sdi"),
    )),
    G("mk6", "Mk6", (2008, 2013), *_mk(6, "5k", "typ 5k", "a6"), engines=(
        E("1.4", 1390, "petrol", 80), E("1.6", 1595, "petrol", 102), E("1.2 TSI 105", 1197, "petrol", 105, "tsi 105"),
        E("1.4 TSI 122", 1390, "petrol", 122, "tsi 122"), E("1.4 TSI 160", 1390, "petrol", 160, "tsi 160"),
        E("1.6 TDI 90", 1598, "diesel", 90, "tdi 90"), E("1.6 TDI 105", 1598, "diesel", 105, "tdi 105"),
        E("2.0 TDI 110", 1968, "diesel", 110, "tdi 110"), E("2.0 TDI 140", 1968, "diesel", 140, "tdi 140", "cr140"),
        E("2.0 TDI 170", 1968, "diesel", 170, "tdi 170", "cr170"),
    )),
    G("mk7", "Mk7", (2012, 2017), *_mk(7, "5g", "typ 5g", "au", "mqb"), engines=(
        E("1.0 TSI 115", 999, "petrol", 115, "tsi 115"), E("1.2 TSI 85", 1197, "petrol", 85, "tsi 85"),
        E("1.2 TSI 105", 1197, "petrol", 105, "tsi 105"), E("1.2 TSI 110", 1197, "petrol", 110, "tsi 110"),
        E("1.4 TSI 122", 1395, "petrol", 122, "tsi 122"), E("1.4 TSI 125", 1395, "petrol", 125, "tsi 125"),
        E("1.4 TSI ACT 140", 1395, "petrol", 140, "tsi 140", "act"), E("1.4 TSI ACT 150", 1395, "petrol", 150, "tsi 150"),
        E("1.6 TDI 90", 1598, "diesel", 90, "tdi 90"), E("1.6 TDI 105", 1598, "diesel", 105, "tdi 105"),
        E("1.6 TDI 110", 1598, "diesel", 110, "tdi 110"), E("2.0 TDI 150", 1968, "diesel", 150, "tdi 150", "ea288"),
        E("2.0 TDI 184", 1968, "diesel", 184, "tdi 184"),
    )),
    G("mk7-5", "Mk7.5", (2017, 2020), "mk7.5", "mk 7.5", "mk7 5", "mk 7 5", "mk75", "mk7.5 facelift",
      "mk7 facelift", "mk7 fl", "mk7.5 fl", "mkvii.5", "mk vii.5", "7.5", "5g facelift", engines=(
        E("1.0 TSI 85", 999, "petrol", 85), E("1.0 TSI 110", 999, "petrol", 110, "tsi 110"),
        E("1.0 TSI 115", 999, "petrol", 115, "tsi 115"), E("1.4 TSI 125", 1395, "petrol", 125, "tsi 125"),
        E("1.5 TSI EVO 130", 1498, "petrol", 130, "tsi 130", "evo 130", "1.5 tsi evo"),
        E("1.5 TSI EVO 150", 1498, "petrol", 150, "tsi 150", "evo 150"),
        E("1.6 TDI 115", 1598, "diesel", 115, "tdi 115"), E("2.0 TDI 150", 1968, "diesel", 150, "tdi 150"),
        E("2.0 TDI 184", 1968, "diesel", 184, "tdi 184"),
    )),
    G("mk8", "Mk8", (2020, 2024), *_mk(8, "cd", "cd1", "typ cd"), engines=(
        E("1.0 TSI 110", 999, "petrol", 110, "tsi 110"), E("1.0 eTSI 110", 999, "hybrid", 110, "etsi 110", "1.0 etsi"),
        E("1.5 TSI 130", 1498, "petrol", 130, "tsi 130"), E("1.5 TSI 150", 1498, "petrol", 150, "tsi 150"),
        E("1.5 eTSI 150", 1498, "hybrid", 150, "etsi 150", "1.5 etsi"),
        E("1.4 eHybrid 204", 1395, "plugin-hybrid", 204, "ehybrid", "e-hybrid"),
        E("2.0 TDI 115", 1968, "diesel", 115, "tdi 115"), E("2.0 TDI 150", 1968, "diesel", 150, "tdi 150", "evo tdi"),
    )),
    G("mk8-5", "Mk8.5", (2024, 2027), "mk8.5", "mk 8.5", "mk8 5", "mk 8 5", "mk85", "mk8 facelift", "mk8 fl",
      "mkviii.5", "8.5", engines=(
        E("1.5 TSI 116", 1498, "petrol", 116, "tsi 116"), E("1.5 eTSI 116", 1498, "hybrid", 116, "etsi 116"),
        E("1.5 eTSI 150", 1498, "hybrid", 150, "etsi 150"),
        E("1.5 eHybrid 204", 1498, "plugin-hybrid", 204, "ehybrid 204"),
        E("2.0 TDI 116", 1968, "diesel", 116, "tdi 116"), E("2.0 TDI 150", 1968, "diesel", 150, "tdi 150"),
    )),
)

_GOLF_TRIMS = (
    # entry / mid / high
    T("CL", tier=1, gens=("mk2", "mk3")), T("GL", tier=2, gens=("mk2", "mk3")),
    T("Driver", tier=2, gens=("mk2", "mk3")), T("Rio", tier=2, gens=("mk3",)),
    T("Ryder", tier=2, gens=("mk3",)), T("Avantgarde", tier=3, gens=("mk3",)),
    T("Colour Concept", tier=3, gens=("mk3",)),
    VW_S, VW_E, VW_SE, VW_MATCH, VW_MATCH_ED, VW_LIFE, VW_STYLE, VW_ACTIVE, VW_UNITED, VW_TWIST,
    VW_BLUEMOTION, VW_RLINE, VW_HIGHLINE, VW_TRENDLINE, VW_COMFORTLINE,
    T("Ocean", tier=2, gens=("mk4",)), T("Generation", tier=2, gens=("mk4",)),
    T("Sport", tier=2, gens=("mk5",), excludes=("gti sport",)),
    T("Alltrack", tier=3, gens=("mk7", "mk7-5")),
    _black_edition(*_VW_PERF, gens=("mk7", "mk7-5", "mk8", "mk8-5")),
    # warm
    T("GT", "gt tdi", "gt tsi", "gt sport", tier=3, perf="warm", gens=("mk4", "mk5", "mk6", "mk7", "mk7-5"),
      excludes=("gti", "gtd", "gte", "gt edge", "gt line", "gt3"), engines=(
          E("1.9 TDI 130 GT", 1896, "diesel", 130, years=(2001, 2004)),
          E("1.9 TDI 150 GT", 1896, "diesel", 150, years=(2001, 2004)),
          E("1.4 TSI 170 GT", 1390, "petrol", 170, years=(2006, 2009)),
          E("2.0 TDI 140 GT", 1968, "diesel", 140, years=(2005, 2013)),
          E("2.0 TDI 170 GT", 1968, "diesel", 170, years=(2006, 2009)),
          E("1.4 TSI 160 GT", 1390, "petrol", 160, years=(2009, 2012)),
          E("1.4 TSI ACT 150 GT", 1395, "petrol", 150, years=(2013, 2017)),
          E("2.0 TDI 150 GT", 1968, "diesel", 150, years=(2013, 2020)),
          E("1.5 TSI EVO 150 GT", 1498, "petrol", 150, years=(2017, 2020)),
      )),
    T("GT Edge", tier=3, perf="warm", gens=("mk7",), excludes=("gti", "gtd")),
    T("e-Golf", "egolf", "e golf", tier=3, gens=("mk7", "mk7-5"), engines=(
        E("e-Golf 115", None, "electric", 115, years=(2014, 2016)),
        E("e-Golf 136", None, "electric", 136, years=(2017, 2020)),
    )),
    # performance
    P("GTI", "gti 16v", "16v gti", "gti 8v", "gti mk2", "gti mk3", "gti mk4", "gti mk5", "gti mk6",
      "gti mk7", "gti mk7.5", "gti mk8", "gti dsg", "gtimk5", "gtimk6", "gtimk7", "gtimk8",
      excludes=("clubsport", "tcr", "edition 30", "edition 35", "edition 40", "pirelli", "gti performance"),
      gens=("mk2", "mk3", "mk4", "mk5", "mk6", "mk7", "mk7-5", "mk8", "mk8-5"), engines=(
          E("1.8 8v GTI", 1781, "petrol", 112, years=(1985, 1992)),
          E("1.8 16v GTI", 1781, "petrol", 139, "16v", years=(1986, 1992)),
          E("2.0 8v GTI", 1984, "petrol", 115, years=(1991, 1999)),
          E("2.0 16v GTI", 1984, "petrol", 150, "16v", "abf", years=(1993, 1999)),
          E("1.8T GTI 150", 1781, "petrol", 150, "1.8t", "1.8 t", years=(1998, 2004)),
          E("2.0 GTI 115", 1984, "petrol", 115, years=(1998, 2004)),
          E("1.9 TDI GTI 150", 1896, "diesel", 150, years=(2001, 2004)),
          E("2.0 TFSI 200", 1984, "petrol", 200, "tfsi 200", "ea113", "bwa", "axx", years=(2004, 2009)),
          E("2.0 TSI 210", 1984, "petrol", 210, "tsi 210", "ea888", years=(2009, 2013)),
          E("2.0 TSI 220", 1984, "petrol", 220, "tsi 220", years=(2013, 2017)),
          E("2.0 TSI 230", 1984, "petrol", 230, "tsi 230", years=(2017, 2018)),
          E("2.0 TSI 245", 1984, "petrol", 245, "tsi 245", years=(2018, 2024)),
          E("2.0 TSI 265", 1984, "petrol", 265, "tsi 265", years=(2024, 2027)),
      )),
    P("GTI 25th Anniversary", "gti anniversary", "25th anniversary", "anniversary edition",
      gens=("mk4",), engines=(E("1.8T 180", 1781, "petrol", 180, "1.8t 180"),)),
    P("GTI Edition 30", "edition 30", "ed30", "ed 30", "gti ed30", "gti 30", gens=("mk5",),
      engines=(E("2.0 TFSI 230", 1984, "petrol", 230, "tfsi 230"),)),
    P("GTI Pirelli", "pirelli", "pirelli edition", "gti pirelli edition", gens=("mk5",),
      engines=(E("2.0 TFSI 230", 1984, "petrol", 230, "tfsi 230"),)),
    P("GTI Edition 35", "edition 35", "ed35", "ed 35", "gti ed35", "gti 35", gens=("mk6",),
      engines=(E("2.0 TSI 235", 1984, "petrol", 235, "tsi 235"),)),
    P("GTI Performance", "gti performance pack", "gti perf", "gti pp", "gti performance edition",
      gens=("mk7", "mk7-5"), engines=(
          E("2.0 TSI 230", 1984, "petrol", 230, "tsi 230", years=(2013, 2017)),
          E("2.0 TSI 245", 1984, "petrol", 245, "tsi 245", years=(2017, 2020)),
      )),
    P("GTI Clubsport", "clubsport", "club sport", "gti club sport", gens=("mk7", "mk8", "mk8-5"),
      excludes=("clubsport s", "club sport s", "edition 40"), engines=(
          E("2.0 TSI 265", 1984, "petrol", 265, "tsi 265", years=(2016, 2017)),
          E("2.0 TSI 300", 1984, "petrol", 300, "tsi 300", years=(2021, 2027)),
      )),
    P("GTI Clubsport S", "clubsport s", "club sport s", gens=("mk7",),
      engines=(E("2.0 TSI 310", 1984, "petrol", 310, "tsi 310"),)),
    P("GTI Edition 40", "edition 40", "ed40", "ed 40", "clubsport edition 40", "gti clubsport edition 40",
      gens=("mk7",), engines=(E("2.0 TSI 265", 1984, "petrol", 265, "tsi 265"),)),
    P("GTI TCR", "tcr", "gti tcr", gens=("mk7-5",), engines=(E("2.0 TSI 290", 1984, "petrol", 290, "tsi 290"),)),
    P("VR6", "vr6", "2.8 vr6", "golf vr6", gens=("mk3",), engines=(E("2.8 VR6", 2792, "petrol", 174, "vr6"),)),
    P("V6 4Motion", "v6 4motion", "v6 4 motion", "2.8 v6", "golf v6", perf="warm", gens=("mk4",),
      engines=(E("2.8 V6 4Motion", 2792, "petrol", 204, "v6"),)),
    P("V5", "v5", "2.3 v5", perf="warm", gens=("mk4",), engines=(
        E("2.3 V5 150", 2324, "petrol", 150, years=(1997, 2000)), E("2.3 V5 170", 2324, "petrol", 170, years=(2000, 2004)),
    )),
    P("GTD", "gtd dsg", "2.0 gtd", "gtdmk6", "gtdmk7", gens=("mk6", "mk7", "mk7-5", "mk8"), perf="warm",
      engines=(
          E("2.0 TDI 170 GTD", 1968, "diesel", 170, "cr170", years=(2009, 2013)),
          E("2.0 TDI 184 GTD", 1968, "diesel", 184, "tdi 184", years=(2013, 2020)),
          E("2.0 TDI 200 GTD", 1968, "diesel", 200, "tdi 200", years=(2020, 2024)),
      )),
    P("GTE", "gte advance", "golf gte", gens=("mk7", "mk7-5", "mk8", "mk8-5"), perf="warm", engines=(
        E("1.4 TSI GTE 204", 1395, "plugin-hybrid", 204, years=(2014, 2020)),
        E("1.4 eHybrid GTE 245", 1395, "plugin-hybrid", 245, years=(2020, 2024)),
        E("1.5 eHybrid GTE 272", 1498, "plugin-hybrid", 272, years=(2024, 2027)),
    )),
    P("R32", "r 32", "golf r32", "3.2 r32", "3.2 v6 r32", perf="super", gens=("mk4", "mk5"), engines=(
        E("3.2 VR6 241", 3189, "petrol", 241, "vr6", years=(2002, 2004)),
        E("3.2 VR6 250", 3189, "petrol", 250, "vr6", years=(2005, 2009)),
    )),
    P("R", "golf r", "golf r 4motion", "golfr", "re:\\br\\s*(?:4\\s?motion|dsg|tsi)\\b",
      "re:\\b2[. ]?0\\s*tsi\\s+r\\b(?![- ]?line)", perf="super", name_alias=False,
      gens=("mk6", "mk7", "mk7-5", "mk8", "mk8-5"),
      excludes=("r-line", "r line", "rline", "r32", "r36", "r 20 years", "20 years", "r performance"), engines=(
          E("2.0 TSI 270", 1984, "petrol", 270, "tsi 270", years=(2010, 2013)),
          E("2.0 TSI 300", 1984, "petrol", 300, "tsi 300", years=(2014, 2018)),
          E("2.0 TSI 310", 1984, "petrol", 310, "tsi 310", years=(2018, 2020)),
          E("2.0 TSI 320", 1984, "petrol", 320, "tsi 320", years=(2021, 2024)),
          E("2.0 TSI 333", 1984, "petrol", 333, "tsi 333", years=(2024, 2027)),
      )),
    P("R 20 Years", "r 20 years", "20 years", "r20 years", "r 20th", "20 years edition", perf="super",
      name_alias=False, gens=("mk8",), engines=(E("2.0 TSI 333", 1984, "petrol", 333, "tsi 333"),)),
    P("R Performance", "r performance", "r performance pack", "golf r performance", "r akrapovic",
      perf="super", name_alias=False, gens=("mk7-5", "mk8", "mk8-5"), engines=(
          E("2.0 TSI 310", 1984, "petrol", 310, years=(2018, 2020)),
          E("2.0 TSI 320", 1984, "petrol", 320, years=(2021, 2024)),
          E("2.0 TSI 333", 1984, "petrol", 333, years=(2024, 2027)),
      )),
)

GOLF = M("Golf", "golf cabriolet", "golf cabrio", "golf estate", "golf variant", "golf alltrack",
         gens=_GOLF_GENS, trims=_GOLF_TRIMS, body=("hatchback", "estate", "convertible"),
         segment="small-family",
         excludes=("golf plus", "golf+", "golf sv", "golf sportsvan", "sportsvan", "golf sportsvan"))

GOLF_PLUS = M("Golf Plus", "golf+", "golfplus", gens=(
    G("mk1", "Mk1", (2005, 2014), "1kp", "mk5 plus", "mk6 plus", fl=2009),
), trims=(VW_S, VW_SE, VW_SEL, VW_MATCH, VW_BLUEMOTION, T("Luna", tier=2), T("Sport", tier=3),
          T("Life", tier=2), T("Escape", tier=3)),
    body=("mpv",), segment="mpv")

GOLF_SV = M("Golf SV", "golf sportsvan", "sportsvan", "golfsv", gens=(
    G("mk1", "Mk1", (2014, 2020), "am", "am1", fl=2018),
), trims=(VW_S, VW_SE, VW_MATCH, VW_MATCH_ED, VW_RLINE, VW_BLUEMOTION,
          T("GT", tier=3, perf="warm", excludes=("gti", "gtd"))), body=("mpv",), segment="mpv")

# ---------------------------------------------------------------------------
# Volkswagen — small cars
# ---------------------------------------------------------------------------

POLO = M("Polo", "polo gti", "polo r wrc", gens=(
    G("mk3", "Mk3", (1994, 2002), *_mk(3, "6n", "6n1", "6n2", "6kv", "typ 6n"), fl=1999),
    G("mk4", "Mk4", (2002, 2009), *_mk(4, "9n", "9n3", "typ 9n"), fl=2005),
    G("mk5", "Mk5", (2009, 2017), *_mk(5, "6r", "6c", "typ 6r"), fl=2014),
    G("mk6", "Mk6", (2017, 2027), *_mk(6, "aw", "aw1", "typ aw"), fl=2021, engines=(
        E("1.0 MPI 65", 999, "petrol", 65), E("1.0 MPI 80", 999, "petrol", 80),
        E("1.0 TSI 95", 999, "petrol", 95, "tsi 95"), E("1.0 TSI 110", 999, "petrol", 110, "tsi 110"),
        E("1.5 TSI 150", 1498, "petrol", 150, "tsi 150"), E("1.6 TDI 80", 1598, "diesel", 80),
        E("1.6 TDI 95", 1598, "diesel", 95),
    )),
), trims=(
    VW_S, VW_E, VW_SE, VW_MATCH, VW_MATCH_ED, VW_LIFE, VW_STYLE, VW_UNITED, VW_TWIST, VW_BLUEMOTION,
    VW_RLINE, T("Moda", tier=2), T("Fun", tier=2), T("Dune", tier=3), T("Beats", tier=3),
    T("Sport", tier=2, excludes=("gti",)), T("SEL", tier=3), T("Active", tier=2),
    _black_edition(*_VW_PERF, gens=("mk6",)),
    T("GT", "gt tdi", tier=3, perf="warm", gens=("mk4", "mk5"), excludes=("gti",)),
    T("BlueGT", "blue gt", "bluegt", tier=3, perf="warm", gens=("mk5",),
      engines=(E("1.4 TSI ACT 140", 1395, "petrol", 140),)),
    P("GTI", "polo gti", "gti dsg", gens=("mk3", "mk4", "mk5", "mk6"), excludes=("r wrc",), engines=(
        E("1.6 16v GTI", 1598, "petrol", 125, years=(2000, 2002)),
        E("1.8T GTI", 1781, "petrol", 150, "1.8t", years=(2006, 2009)),
        E("1.4 TSI 180", 1390, "petrol", 180, "tsi 180", "twincharger", years=(2010, 2014)),
        E("1.8 TSI 192", 1798, "petrol", 192, "tsi 192", years=(2015, 2017)),
        E("2.0 TSI 200", 1984, "petrol", 200, "tsi 200", years=(2018, 2021)),
        E("2.0 TSI 207", 1984, "petrol", 207, "tsi 207", years=(2021, 2027)),
    )),
    P("R WRC", "polo r wrc", "r wrc", "polo r", perf="hot", name_alias=False, gens=("mk5",),
      excludes=("r-line", "r line", "rline"),
      engines=(E("2.0 TSI 220", 1984, "petrol", 220),)),
), body=("hatchback", "saloon", "estate"), segment="supermini", excludes=("polo vivo",))

UP = M("Up", "up!", "e-up", "e up", "eup", "take up", "move up", "high up", "up gti", gens=(
    G("mk1", "Mk1", (2012, 2023), "aa", "121", fl=2016),
), trims=(
    T("Take Up", "take up!", "take-up", tier=1), T("Move Up", "move up!", "move-up", tier=2),
    T("High Up", "high up!", "high-up", tier=3), T("Club Up", "club up!", tier=2),
    T("Groove Up", tier=2), T("Rock Up", tier=2), T("Street Up", tier=2), T("Cup Up", tier=2),
    T("Up Beats", "up by beats", "beats up", "beats", tier=3), T("Up Black", "black up", tier=3),
    T("Up White", "white up", tier=3), T("Cross Up", "cross up!", tier=3), T("Bluemotion", tier=2),
    T("e-Up", "e-up!", "eup", "e up", tier=3, engines=(
        E("e-Up 82", None, "electric", 82, years=(2014, 2019)), E("e-Up 83", None, "electric", 83, years=(2020, 2023)),
    )),
    P("GTI", "up gti", "up! gti", gens=("mk1",), engines=(E("1.0 TSI 115", 999, "petrol", 115, "tsi 115"),)),
), segment="city")

LUPO = M("Lupo", gens=(G("mk1", "Mk1", (1998, 2005), "6x", "6e"),), trims=(
    VW_E, VW_S, T("Sport", tier=2), T("3L", "3l tdi", tier=2), T("Match", tier=2),
    P("GTI", "lupo gti", engines=(E("1.6 16v GTI", 1598, "petrol", 125),)),
), segment="city")

FOX = M("Fox", gens=(G("mk1", "Mk1", (2006, 2011), "5z"),), trims=(
    T("Urban Fox", "urban", tier=2),
), segment="city")

BEETLE = M("Beetle", "new beetle", "beetle cabriolet", "beetle cabrio", gens=(
    G("new-beetle", "New Beetle", (1999, 2010), "new beetle", "9c", "1c", "1y", "typ 9c", fl=2005),
    G("a5", "Beetle (A5)", (2012, 2019), "a5", "5c", "typ 5c", "21st century beetle", fl=2016),
), trims=(
    VW_S, VW_SE, T("Design", tier=2), T("Sport", tier=3), VW_RLINE, T("Dune", tier=3),
    T("Luna", tier=2), T("Fender Edition", "fender", tier=3), T("Turbo Black", tier=4),
    T("Bug", tier=2), T("Highline", tier=3),
    P("Turbo", "beetle turbo", "turbo s", "2.0 tsi turbo", perf="warm", gens=("new-beetle", "a5"),
      excludes=("turbo black",), engines=(
          E("1.8T 150", 1781, "petrol", 150, years=(2000, 2005)), E("1.8T 180 Turbo S", 1781, "petrol", 180, years=(2002, 2005)),
          E("2.0 TSI 200", 1984, "petrol", 200, years=(2012, 2016)), E("2.0 TSI 220", 1984, "petrol", 220, years=(2016, 2019)),
      )),
    P("RSi", "rsi", "new beetle rsi", gens=("new-beetle",), engines=(E("3.2 V6 RSi", 3189, "petrol", 225),)),
), body=("hatchback", "convertible"), segment="small-family")

# ---------------------------------------------------------------------------
# Volkswagen — family / exec / sporting
# ---------------------------------------------------------------------------

BORA = M("Bora", gens=(G("mk1", "Mk1", (1999, 2005), "1j", "a4", "jetta mk4"),), trims=(
    VW_S, VW_SE, T("Sport", tier=3), T("Highline", tier=3),
    P("V5", "2.3 v5", perf="warm", engines=(E("2.3 V5", 2324, "petrol", 150),)),
    P("V6 4Motion", "v6 4motion", "2.8 v6", engines=(E("2.8 V6", 2792, "petrol", 204),)),
), body=("saloon", "estate"), segment="small-family")

VENTO = M("Vento", gens=(G("mk1", "Mk1", (1992, 1998), "1h", "jetta mk3"),), trims=(
    T("CL", tier=1), T("GL", tier=2), P("VR6", "2.8 vr6", engines=(E("2.8 VR6", 2792, "petrol", 174),)),
), body=("saloon",), segment="small-family")

JETTA = M("Jetta", gens=(
    G("mk5", "Mk5", (2005, 2011), *_mk(5, "1k", "a5")),
    G("mk6", "Mk6", (2011, 2018), *_mk(6, "1b", "16", "a6"), fl=2015),
), trims=(
    VW_S, VW_SE, T("Sport", tier=3), T("GT", "gt tdi", tier=3, perf="warm", excludes=("gti",)),
    T("Highline", tier=3), T("TDI Sport", tier=3), T("Hybrid", tier=3),
), body=("saloon",), segment="small-family")

PASSAT = M("Passat", "passat estate", "passat alltrack", gens=(
    G("b5", "B5", (1997, 2005), "b5", "3b", "3bg", "b5.5", "b5 5", "mk5", "typ 3b", fl=2000),
    G("b6", "B6", (2005, 2010), "b6", "3c", "mk6", "typ 3c"),
    G("b7", "B7", (2010, 2014), "b7", "3c facelift", "mk7", "362", "365"),
    G("b8", "B8", (2014, 2023), "b8", "3g", "b8.5", "b8 5", "mk8", "typ 3g", fl=2019, engines=(
        E("1.4 TSI 125", 1395, "petrol", 125), E("1.4 TSI 150", 1395, "petrol", 150),
        E("1.5 TSI 150", 1498, "petrol", 150), E("1.6 TDI 120", 1598, "diesel", 120),
        E("2.0 TDI 150", 1968, "diesel", 150, "tdi 150"), E("2.0 TDI 190", 1968, "diesel", 190, "tdi 190"),
        E("2.0 BiTDI 240", 1968, "diesel", 240, "bitdi", "bi-tdi"),
    )),
    G("b9", "B9", (2024, 2027), "b9", "mk9"),
), trims=(
    VW_S, VW_SE, T("SE Business", tier=2), T("Highline", tier=3), T("Sport", tier=3),
    T("Sport Edition", tier=3), T("Executive", tier=3), T("Executive Style", tier=3),
    T("CL", tier=1), T("GT", tier=3, excludes=("gte", "gti")), T("Elegance", tier=3),
    VW_RLINE, T("Alltrack", tier=3), VW_BLUEMOTION, T("Life", tier=1), T("Match", tier=2),
    _black_edition(*_VW_PERF, gens=("b8",)),
    P("GTE", "gte advance", gens=("b8", "b9"), perf="warm", engines=(
        E("1.4 TSI GTE 218", 1395, "plugin-hybrid", 218, years=(2015, 2023)),
        E("1.5 eHybrid 204", 1498, "plugin-hybrid", 204, years=(2024, 2027)),
        E("1.5 eHybrid 272", 1498, "plugin-hybrid", 272, years=(2024, 2027)),
    )),
    P("R36", "r 36", "3.6 r36", "passat r36", perf="super", gens=("b6",),
      engines=(E("3.6 VR6 300", 3597, "petrol", 300, "vr6"),)),
    P("W8", "4.0 w8", "passat w8", gens=("b5",), engines=(E("4.0 W8", 3999, "petrol", 275),)),
    P("V6 4Motion", "v6 4motion", "2.8 v6", "3.2 v6", "v6 syncro", perf="warm", gens=("b5", "b6"), engines=(
        E("2.8 V6", 2771, "petrol", 193, years=(1997, 2005)), E("3.2 V6 FSI", 3168, "petrol", 250, years=(2005, 2010)),
    )),
), body=("saloon", "estate"), segment="family", excludes=("passat cc",))

CC = M("CC", "passat cc", gens=(
    G("mk1", "Mk1", (2008, 2017), "35", "3c cc", fl=2012),
), trims=(
    T("GT", tier=3, excludes=("gti",)), VW_RLINE,
    T("Black Edition", tier=4), T("Turismo", tier=3), T("Sport", tier=3),
    P("V6 4Motion", "v6 4motion", "3.6 v6", engines=(E("3.6 V6 FSI", 3597, "petrol", 300),)),
), body=("saloon",), segment="family")

ARTEON = M("Arteon", "arteon shooting brake", gens=(
    G("mk1", "Mk1", (2017, 2024), "3h", fl=2020),
), trims=(
    VW_SE, T("Elegance", tier=3), VW_RLINE, T("Elegance Edition", tier=3),
    _black_edition(*_VW_PERF),
    P("R", "arteon r", "r 4motion", "r shooting brake", perf="super", name_alias=False,
      excludes=("r-line", "r line", "rline"), engines=(E("2.0 TSI 320", 1984, "petrol", 320),)),
    P("eHybrid", "ehybrid", "e-hybrid", perf="warm", name_alias=False,
      engines=(E("1.4 eHybrid 218", 1395, "plugin-hybrid", 218),)),
), body=("hatchback", "estate"), segment="exec")

SCIROCCO = M("Scirocco", gens=(
    G("mk3", "Mk3", (2008, 2017), *_mk(3, "137", "138", "13"), fl=2014),
), trims=(
    VW_RLINE, T("Bluemotion", tier=2),
    T("Sport", tier=2), T("Black Edition", tier=4, excludes=("scirocco r",)),
    T("GT", "gt tsi", "gt tdi", tier=3, perf="warm", excludes=("gts", "gt black"), engines=(
        E("1.4 TSI 160", 1390, "petrol", 160), E("2.0 TSI 200", 1984, "petrol", 200, years=(2008, 2014)),
        E("2.0 TSI 210", 1984, "petrol", 210, years=(2008, 2014)), E("2.0 TSI 220", 1984, "petrol", 220, years=(2014, 2017)),
        E("2.0 TDI 140", 1968, "diesel", 140), E("2.0 TDI 170", 1968, "diesel", 170),
        E("2.0 TDI 150", 1968, "diesel", 150), E("2.0 TDI 184", 1968, "diesel", 184),
    )),
    P("GTS", "scirocco gts", years=(2015, 2017), engines=(E("2.0 TSI 220 GTS", 1984, "petrol", 220),)),
    P("R", "scirocco r", "r dsg", perf="hot", name_alias=False, excludes=("r-line", "r line", "rline"),
      engines=(E("2.0 TSI 265", 1984, "petrol", 265, years=(2009, 2014)),
               E("2.0 TSI 280", 1984, "petrol", 280, years=(2014, 2017)))),
), body=("coupe",), segment="sports")

CORRADO = M("Corrado", gens=(G("mk1", "Mk1", (1988, 1995), "53i"),), trims=(
    P("VR6", "2.9 vr6", "2.8 vr6", engines=(E("2.9 VR6", 2861, "petrol", 190),)),
    P("G60", "g60", engines=(E("1.8 G60", 1781, "petrol", 160),)),
    T("16v", "2.0 16v", tier=3),
), body=("coupe",), segment="sports")

EOS = M("Eos", gens=(G("mk1", "Mk1", (2006, 2015), "1f", fl=2011),), trims=(
    VW_S, VW_SE, T("Sport", tier=3), T("GT", tier=3, excludes=("gti",)), T("Exclusive", tier=3),
    T("Black Edition", tier=4), T("Individual", tier=3),
    P("V6", "3.2 v6", "eos v6", engines=(E("3.2 V6", 3189, "petrol", 250),)),
), body=("convertible",), segment="small-family")

PHAETON = M("Phaeton", gens=(G("mk1", "Mk1", (2002, 2016), "3d", fl=2010),), trims=(
    T("V6 TDI", "3.0 v6 tdi", tier=3),
    P("V8", "4.2 v8", perf="warm", engines=(E("4.2 V8", 4172, "petrol", 335),)),
    P("W12", "6.0 w12", engines=(E("6.0 W12", 5998, "petrol", 420),)),
    P("V10 TDI", "5.0 v10 tdi", perf="warm", engines=(E("5.0 V10 TDI", 4921, "diesel", 313),)),
), body=("saloon",), segment="luxury")

# ---------------------------------------------------------------------------
# Volkswagen — MPVs and SUVs
# ---------------------------------------------------------------------------

SHARAN = M("Sharan", gens=(
    G("mk1", "Mk1", (1995, 2010), "7m", fl=2000),
    G("mk2", "Mk2", (2010, 2021), "7n"),
), trims=(
    VW_S, VW_SE, T("SEL", tier=3), T("Sport", tier=3), T("Highline", tier=3),
    T("Carat", tier=3), T("Escape", tier=3), T("Bluemotion", tier=2),
), body=("mpv",), segment="mpv")

TOURAN = M("Touran", "cross touran", gens=(
    G("mk1", "Mk1", (2003, 2015), "1t", "1t2", "1t3", fl=2010),
    G("mk2", "Mk2", (2015, 2025), "5t"),
), trims=(
    VW_S, VW_SE, T("SE Family", tier=2), VW_MATCH, T("Sport", tier=3), T("Highline", tier=3),
    VW_RLINE, T("Cross Touran", "cross", tier=3), T("Bluemotion", tier=2), T("Escape", tier=3),
    T("Black Edition", tier=4), T("Life", tier=2),
), body=("mpv",), segment="mpv")

_TIGUAN_TRIMS = (
    VW_S, VW_SE, VW_MATCH, VW_LIFE, VW_ELEGANCE, VW_ACTIVE, VW_RLINE, T("Escape", tier=3),
    T("Sport", tier=3), T("SEL", tier=3), T("Track & Style", "track and style", tier=3),
    T("Track & Field", "track and field", tier=3), T("Bluemotion", tier=2), T("Design", tier=2),
    _black_edition(*_VW_PERF),
    T("eHybrid", "ehybrid", "e-hybrid", tier=3, name_alias=False,
      engines=(E("1.4 eHybrid 245", 1395, "plugin-hybrid", 245), E("1.5 eHybrid 204", 1498, "plugin-hybrid", 204),
               E("1.5 eHybrid 272", 1498, "plugin-hybrid", 272))),
)

TIGUAN = M("Tiguan", gens=(
    G("mk1", "Mk1", (2007, 2016), *_mk(1, "5n", "typ 5n"), fl=2011),
    G("mk2", "Mk2", (2016, 2024), *_mk(2, "ad1", "5na", "typ ad1"), fl=2020),
    G("mk3", "Mk3", (2024, 2027), *_mk(3, "cr")),
), trims=_TIGUAN_TRIMS + (
    P("R", "tiguan r", "r 4motion", perf="super", name_alias=False, gens=("mk2",),
      excludes=("r-line", "r line", "rline"), engines=(E("2.0 TSI 320", 1984, "petrol", 320),)),
), body=("suv",), segment="suv", excludes=("allspace", "tiguan allspace"))

TIGUAN_ALLSPACE = M("Tiguan Allspace", "allspace", gens=(
    G("mk1", "Mk1", (2018, 2024), "bw2", fl=2021),
), trims=(VW_SE, VW_MATCH, VW_LIFE, VW_ELEGANCE, VW_RLINE, T("SEL", tier=3), _black_edition(*_VW_PERF)),
    body=("suv",), segment="suv")

TAYRON = M("Tayron", gens=(G("mk1", "Mk1", (2025, 2027)),), trims=(
    VW_LIFE, VW_ELEGANCE, VW_RLINE, T("Match", tier=2),
    T("eHybrid", "ehybrid", "e-hybrid", tier=3, name_alias=False,
      engines=(E("1.5 eHybrid 272", 1498, "plugin-hybrid", 272),)),
), body=("suv",), segment="suv")

T_ROC = M("T-Roc", "t roc", "troc", "t-roc cabriolet", "t roc cabriolet", gens=(
    G("mk1", "Mk1", (2017, 2025), *_mk(1, "a1", "a11", "typ a1"), fl=2022),
    G("mk2", "Mk2", (2025, 2027), *_mk(2)),
), trims=(
    VW_S, VW_SE, VW_LIFE, VW_STYLE, VW_ACTIVE, VW_MATCH, VW_UNITED, VW_RLINE, T("Design", tier=2),
    T("SEL", tier=3), T("SE L", tier=3), VW_EDITION,
    _black_edition(*_VW_PERF),
    T("GT", tier=3, excludes=("gti",)),
    P("R", "t-roc r", "t roc r", "troc r", "r 4motion", perf="super", name_alias=False,
      excludes=("r-line", "r line", "rline"), engines=(E("2.0 TSI 300", 1984, "petrol", 300),)),
), body=("suv", "convertible"), segment="suv")

T_CROSS = M("T-Cross", "t cross", "tcross", gens=(G("mk1", "Mk1", (2019, 2027), "c1", fl=2024),), trims=(
    VW_S, VW_SE, VW_UNITED, VW_SEL, VW_RLINE, VW_ACTIVE, VW_LIFE, VW_STYLE, VW_MATCH,
    _black_edition(*_VW_PERF),
), body=("suv",), segment="suv")

TAIGO = M("Taigo", gens=(G("mk1", "Mk1", (2022, 2027), "cs"),), trims=(
    VW_LIFE, VW_STYLE, VW_RLINE, VW_MATCH, _black_edition(*_VW_PERF),
), body=("suv",), segment="suv")

TOUAREG = M("Touareg", gens=(
    G("mk1", "Mk1", (2002, 2010), *_mk(1, "7l", "typ 7l"), fl=2007),
    G("mk2", "Mk2", (2010, 2018), *_mk(2, "7p", "typ 7p"), fl=2014),
    G("mk3", "Mk3", (2018, 2027), *_mk(3, "cr7", "typ cr"), fl=2024),
), trims=(
    VW_S, VW_SE, T("Altitude", tier=3), T("Escape", tier=3), VW_RLINE,
    T("Elegance", tier=3), T("Sport", tier=3), _black_edition(*_VW_PERF), T("Hybrid", tier=3),
    P("V8", "4.2 v8", "v8 tdi", "4.2 v8 tdi", perf="warm", gens=("mk1", "mk2"), engines=(
        E("4.2 V8", 4163, "petrol", 310), E("4.2 V8 TDI", 4134, "diesel", 340),
    )),
    P("V10 TDI", "5.0 v10", "v10", perf="warm", gens=("mk1",), engines=(E("5.0 V10 TDI", 4921, "diesel", 313),)),
    P("W12", "6.0 w12", gens=("mk1",), engines=(E("6.0 W12", 5998, "petrol", 450),)),
    P("R", "touareg r", "r ehybrid", perf="super", name_alias=False, gens=("mk3",),
      excludes=("r-line", "r line", "rline"), engines=(E("3.0 V6 eHybrid 462", 2995, "plugin-hybrid", 462),)),
), body=("suv",), segment="suv")

# ---------------------------------------------------------------------------
# Volkswagen — ID electric
# ---------------------------------------------------------------------------

_ID_STD = (
    T("Life", tier=1), T("Business", tier=2), T("Family", tier=2), T("Tech", tier=3), T("Max", tier=3),
    T("Style", tier=3), T("1st Edition", "1st", "first edition", tier=3), T("Match", tier=2),
    T("Pro", tier=2, excludes=("pro s", "pro performance")), T("Pro S", tier=3),
    T("Pro Performance", tier=3), T("Pure", tier=1), T("Tour", tier=3), T("Essential", tier=1),
)

ID3 = M("ID.3", "id3", "id 3", "id.3", gens=(G("mk1", "Mk1", (2020, 2027), "e11", fl=2023),), trims=_ID_STD + (
    P("GTX", "id3 gtx", "gtx performance", engines=(E("GTX 326", None, "electric", 326),)),
), segment="small-family", slug="id-3")

ID4 = M("ID.4", "id4", "id 4", "id.4", gens=(G("mk1", "Mk1", (2021, 2027), "e21"),), trims=_ID_STD + (
    P("GTX", "id4 gtx", engines=(E("GTX 299", None, "electric", 299), E("GTX 340", None, "electric", 340))),
), body=("suv",), segment="suv", slug="id-4")

ID5 = M("ID.5", "id5", "id 5", "id.5", gens=(G("mk1", "Mk1", (2022, 2027), "e39"),), trims=_ID_STD + (
    P("GTX", "id5 gtx", engines=(E("GTX 299", None, "electric", 299), E("GTX 340", None, "electric", 340))),
), body=("suv",), segment="suv", slug="id-5")

ID7 = M("ID.7", "id7", "id 7", "id.7", "id.7 tourer", "id7 tourer", gens=(G("mk1", "Mk1", (2023, 2027)),),
        trims=_ID_STD + (
            P("GTX", "id7 gtx", engines=(E("GTX 340", None, "electric", 340),)),
        ), body=("hatchback", "estate"), segment="exec", slug="id-7")

ID_BUZZ = M("ID. Buzz", "id buzz", "id.buzz", "idbuzz", "id. buzz", gens=(G("mk1", "Mk1", (2022, 2027)),), trims=(
    T("Life", tier=1), T("Style", tier=3), T("1st Edition", "first edition", tier=3), T("Pro", tier=2),
    T("LWB", "long wheelbase", tier=3),
    P("GTX", "id buzz gtx", engines=(E("GTX 340", None, "electric", 340),)),
), body=("mpv",), segment="mpv", excludes=("cargo",), slug="id-buzz")

ID_BUZZ_CARGO = M("ID. Buzz Cargo", "id buzz cargo", "id.buzz cargo", "id. buzz cargo", gens=(
    G("mk1", "Mk1", (2022, 2027)),
), trims=(T("Commerce", tier=2), T("Commerce Plus", tier=3)), body=("van",), segment="van",
    slug="id-buzz-cargo")

# ---------------------------------------------------------------------------
# Volkswagen — commercials
# ---------------------------------------------------------------------------

_VAN_TRIMS = (
    VW_STARTLINE, VW_TRENDLINE, VW_HIGHLINE,
    T("Sportline", "sport line", tier=4), T("Commerce", tier=2, excludes=("commerce plus",)),
    T("Commerce Plus", tier=3), T("Commerce Pro", tier=3), T("Kombi", tier=2),
    T("Shuttle", tier=3), T("Panel Van", "panel", tier=1), T("Window Van", tier=2),
    T("Edition", "transporter edition", tier=3, name_alias=False),
    T("Black Edition", tier=4), T("Leader", tier=3), T("Life", tier=2, excludes=("maxi life",)),
)

_TRANSPORTER_GENS = (
    G("t4", "T4", (1990, 2003), "t4", "t 4", "70x", "7d", fl=1996),
    G("t5", "T5", (2003, 2009), "t5", "t 5", "7h", "7j", "pre-facelift t5"),
    G("t5-1", "T5.1", (2009, 2015), "t5.1", "t5 1", "t5-1", "t 5.1", "t51", "t5 facelift", "t5 fl"),
    G("t6", "T6", (2015, 2019), "t6", "t 6", "sg"),
    G("t6-1", "T6.1", (2019, 2024), "t6.1", "t6 1", "t6-1", "t 6.1", "t61", "t6 facelift", "t6 fl"),
    G("t7", "T7", (2024, 2027), "t7", "t 7", "st"),
)

_TRANSPORTER_ENGINES = (
    E("1.9 TD", 1896, "diesel", 68), E("2.4 D", 2370, "diesel", 78), E("2.5 TDI 88", 2461, "diesel", 88),
    E("2.5 TDI 102", 2461, "diesel", 102), E("2.5 TDI 150", 2461, "diesel", 150), E("2.8 VR6", 2792, "petrol", 140),
    E("1.9 TDI 86", 1896, "diesel", 86), E("1.9 TDI 105", 1896, "diesel", 105),
    E("2.5 TDI 130", 2461, "diesel", 130), E("2.5 TDI 174", 2461, "diesel", 174),
    E("2.0 TDI 84", 1968, "diesel", 84), E("2.0 TDI 102", 1968, "diesel", 102),
    E("2.0 TDI 114", 1968, "diesel", 114), E("2.0 TDI 140", 1968, "diesel", 140),
    E("2.0 BiTDI 180", 1968, "diesel", 180, "bitdi"), E("2.0 TDI 150", 1968, "diesel", 150),
    E("2.0 BiTDI 204", 1968, "diesel", 204, "bitdi"), E("2.0 TDI 110", 1968, "diesel", 110),
    E("2.0 TDI 199", 1968, "diesel", 199),
)

TRANSPORTER = M("Transporter", "vw t4", "vw t5", "vw t6", "t28", "t30", "t32", gens=_TRANSPORTER_GENS,
                trims=_VAN_TRIMS, body=("van", "mpv"), segment="van",
                excludes=("caravelle", "california", "multivan", "grand california"))

CARAVELLE = M("Caravelle", gens=_TRANSPORTER_GENS[:5], trims=(
    T("SE", tier=2), T("Executive", tier=3), T("Executive Plus", tier=3), T("Highline", tier=3),
    T("Trendline", tier=2), T("Life", tier=2), T("GL", tier=2), T("CL", tier=1),
), body=("mpv",), segment="mpv")

MULTIVAN = M("Multivan", gens=(
    G("t5", "T5", (2003, 2015), "t5", "t5.1"), G("t6", "T6", (2015, 2021), "t6", "t6.1"),
    G("t7", "T7", (2022, 2027), "t7", "st"),
), trims=(T("Life", tier=1), T("Style", tier=3), T("Energetic", tier=3), T("Highline", tier=3),
          T("eHybrid", "ehybrid", "e-hybrid", tier=3, name_alias=False,
            engines=(E("1.4 eHybrid 218", 1395, "plugin-hybrid", 218),))),
    body=("mpv",), segment="mpv")

CALIFORNIA = M("California", "vw california", "california beach", "california ocean", gens=(
    G("t4", "T4", (1996, 2003), "t4"), G("t5", "T5", (2004, 2015), "t5", "t5.1"),
    G("t6", "T6", (2015, 2019), "t6"), G("t6-1", "T6.1", (2019, 2024), "t6.1", "t6 1", "t61"),
    G("t7", "T7", (2024, 2027), "t7"),
), trims=(
    T("Beach", tier=2, excludes=("beach tour", "beach camper")), T("Beach Tour", tier=2),
    T("Beach Camper", tier=2), T("Coast", tier=3), T("Ocean", tier=4), T("SE", tier=3),
    T("Ocean Edition", tier=4), T("Exclusive", tier=4), T("Coach", tier=1),
), body=("mpv",), segment="van", excludes=("grand california",))

GRAND_CALIFORNIA = M("Grand California", "grand cali", gens=(G("mk1", "Mk1", (2019, 2027), "sy"),), trims=(
    T("600", "grand california 600", tier=2, name_alias=False), T("680", "grand california 680", tier=3,
                                                                    name_alias=False),
), body=("van",), segment="van")

CADDY = M("Caddy", "caddy maxi", "caddy life", "caddy van", gens=(
    G("mk2", "Mk2", (1996, 2004), *_mk(2, "9k", "9u")),
    G("mk3", "Mk3", (2004, 2015), *_mk(3, "2k", "2ka"), fl=2010),
    G("mk4", "Mk4", (2015, 2020), *_mk(4, "2k facelift", "sa")),
    G("mk5", "Mk5", (2020, 2027), *_mk(5, "sb", "sk")),
), trims=(
    VW_STARTLINE, VW_TRENDLINE, VW_HIGHLINE, T("C20", tier=1), T("Kombi", tier=2), T("Life", tier=2,
                                                                                         excludes=("maxi life",)),
    T("Maxi Life", tier=3), T("Black Edition", tier=4), T("Sportline", "sport line", tier=4),
    T("Commerce", tier=2, excludes=("commerce plus",)), T("Commerce Plus", tier=3),
    T("Commerce Pro", tier=3), T("California", "caddy california", tier=3), T("Alltrack", tier=3),
    T("Style", tier=3), T("Bluemotion", tier=2), VW_EDITION,
), body=("van", "mpv"), segment="van")

CRAFTER = M("Crafter", gens=(
    G("mk1", "Mk1", (2006, 2017), *_mk(1, "2e", "2f"), fl=2011),
    G("mk2", "Mk2", (2017, 2027), *_mk(2, "sy", "sz"), fl=2024),
), trims=(
    VW_STARTLINE, VW_TRENDLINE, VW_HIGHLINE, T("CR30", "cr 30", tier=2), T("CR35", "cr 35", tier=2),
    T("CR50", "cr 50", tier=2), T("Commerce", tier=2, excludes=("commerce plus",)),
    T("Commerce Plus", tier=3), T("Commerce Pro", tier=3), VW_EDITION,
), body=("van",), segment="van")

LT = M("LT", "lt35", "lt 35", "lt46", "lt28", gens=(G("mk2", "Mk2", (1996, 2006), "2d"),), body=("van",),
       segment="van")

AMAROK = M("Amarok", gens=(
    G("mk1", "Mk1", (2010, 2020), *_mk(1, "2h", "typ 2h"), fl=2016),
    G("mk2", "Mk2", (2023, 2027), *_mk(2)),
), trims=(
    VW_STARTLINE, VW_TRENDLINE, VW_HIGHLINE, T("Atacama", tier=3), T("Aventura", tier=4),
    T("Canyon", tier=4), T("Black Edition", tier=4), T("Ultimate", tier=4), T("Life", tier=1),
    T("Style", tier=3), T("PanAmericana", "pan americana", tier=4), T("Trendline Plus", tier=2),
    T("Highline Plus", tier=3),
    T("V6", "3.0 v6", "v6 tdi", tier=3, engines=(
        E("3.0 V6 TDI 204", 2967, "diesel", 204), E("3.0 V6 TDI 224", 2967, "diesel", 224),
        E("3.0 V6 TDI 258", 2967, "diesel", 258), E("3.0 V6 TDI 240", 2993, "diesel", 240),
    )),
), body=("pickup",), segment="van")

VOLKSWAGEN = Make("Volkswagen", "volkswagen", aliases=("volkswagen", "vw", "v.w.", "v.w", "volkswagon", "volks"),
                  models=(GOLF, GOLF_PLUS, GOLF_SV, POLO, UP, LUPO, FOX, BEETLE, BORA, VENTO, JETTA, PASSAT,
                          CC, ARTEON, SCIROCCO, CORRADO, EOS, PHAETON, SHARAN, TOURAN, TIGUAN,
                          TIGUAN_ALLSPACE, TAYRON, T_ROC, T_CROSS, TAIGO, TOUAREG, ID3, ID4, ID5, ID7,
                          ID_BUZZ, ID_BUZZ_CARGO, TRANSPORTER, CARAVELLE, MULTIVAN, CALIFORNIA,
                          GRAND_CALIFORNIA, CADDY, CRAFTER, LT, AMAROK))

# ---------------------------------------------------------------------------
# Audi
# ---------------------------------------------------------------------------

def _audi_std(*perf_words: str, gens: tuple[str, ...] = ()) -> tuple[Trim, ...]:
    """The Audi equipment ladder shared by most models (badge trims veto perf names)."""
    return (
        T("SE", tier=1, gens=gens, excludes=("se technik", "se executive", "executive se")),
        T("Sport", tier=2, gens=gens, excludes=("sport edition",)),
        T("Technik", "se technik", "sport technik", tier=2, gens=gens),
        T("S line", "s-line", "sline", "s line plus", tier=4, gens=gens,
          excludes=("s line black edition", "s line competition") + perf_words),
        T("Black Edition", "black ed", "s line black edition", "s-line black edition", tier=4, gens=gens,
          excludes=perf_words),
        T("Vorsprung", tier=4, gens=gens, excludes=perf_words),
        T("Edition 1", "edition one", tier=4, gens=gens, excludes=perf_words),
        T("Launch Edition", tier=3, gens=gens, excludes=perf_words),
        T("Special Edition", tier=3, gens=gens, excludes=perf_words),
        T("Final Edition", tier=3, gens=gens, excludes=perf_words),
        T("Sport Edition", tier=3, gens=gens, excludes=perf_words),
        T("Competition", "s line competition", tier=4, gens=gens, excludes=perf_words),
    )


A1 = M("A1", "a1 sportback", "s1", "a1 citycarver", gens=(
    G("8x", "8X", (2010, 2018), "8x", "mk1", "1st gen", fl=2015),
    G("gb", "GB", (2018, 2026), "gb", "mk2", "2nd gen"),
), trims=_audi_std("s1", "quattro") + (
    T("Citycarver", "city carver", tier=3, gens=("gb",)), T("Contest", tier=3, gens=("8x",)),
    T("Amplified", "amplified edition", tier=3, gens=("8x",)),
    P("S1", "s1 quattro", "s1 sportback", gens=("8x",), engines=(E("2.0 TFSI 231", 1984, "petrol", 231),)),
    P("Quattro", "a1 quattro", perf="super", gens=("8x",), excludes=("s1",),
      engines=(E("2.0 TFSI 256", 1984, "petrol", 256),)),
), segment="supermini")

A2 = M("A2", gens=(G("8z", "8Z", (2000, 2005), "8z"),), trims=(
    T("SE", tier=2), T("Sport", tier=3), T("Special Edition", tier=3), T("Colour Storm", tier=3),
), segment="supermini")

_A3_PERF = ("s3", "rs3", "rs 3")
A3 = M("A3", "a3 sportback", "a3 saloon", "a3 cabriolet", "a3 cabrio", "s3", "rs3", "rs 3", gens=(
    G("8l", "8L", (1996, 2003), "8l", "mk1", "1st gen", fl=2000),
    G("8p", "8P", (2003, 2013), "8p", "8pa", "mk2", "2nd gen", fl=2008, engines=(
        E("1.6", 1595, "petrol", 102), E("1.4 TFSI 125", 1390, "petrol", 125), E("1.8 TFSI 160", 1798, "petrol", 160),
        E("2.0 TFSI 200", 1984, "petrol", 200), E("3.2 V6", 3189, "petrol", 250, "v6"),
        E("1.6 TDI 105", 1598, "diesel", 105), E("1.9 TDI 105", 1896, "diesel", 105),
        E("2.0 TDI 140", 1968, "diesel", 140), E("2.0 TDI 170", 1968, "diesel", 170),
    )),
    G("8v", "8V", (2012, 2020), "8v", "8va", "mk3", "3rd gen", fl=2016, engines=(
        E("1.0 TFSI 116", 999, "petrol", 116), E("1.2 TFSI 110", 1197, "petrol", 110),
        E("1.4 TFSI 125", 1395, "petrol", 125), E("1.4 TFSI 150 COD", 1395, "petrol", 150, "cod"),
        E("1.5 TFSI 150", 1498, "petrol", 150), E("1.8 TFSI 180", 1798, "petrol", 180),
        E("2.0 TFSI 190", 1984, "petrol", 190), E("1.6 TDI 110", 1598, "diesel", 110),
        E("2.0 TDI 150", 1968, "diesel", 150), E("2.0 TDI 184", 1968, "diesel", 184),
    )),
    G("8y", "8Y", (2020, 2027), "8y", "mk4", "4th gen", fl=2024, engines=(
        E("30 TFSI", 999, "petrol", 110), E("35 TFSI", 1498, "petrol", 150), E("40 TFSI", 1984, "petrol", 190),
        E("30 TDI", 1968, "diesel", 116), E("35 TDI", 1968, "diesel", 150),
    )),
), trims=_audi_std(*_A3_PERF) + (
    T("Attraction", tier=1, gens=("8l",)), T("Ambition", tier=2, gens=("8l",)),
    T("Ambiente", tier=2, gens=("8l",)), T("Contemporary", tier=3),
    T("e-tron", "sportback e-tron", "a3 e-tron", tier=3, gens=("8v",),
      engines=(E("1.4 TFSI e-tron 204", 1395, "plugin-hybrid", 204),)),
    T("TFSI e", "40 tfsi e", "45 tfsi e", tier=3, gens=("8y",),
      engines=(E("40 TFSI e 204", 1395, "plugin-hybrid", 204), E("45 TFSI e 245", 1395, "plugin-hybrid", 245),
               E("TFSI e 272", 1498, "plugin-hybrid", 272))),
    P("S3", "s3 quattro", "s3 sportback", "s3 saloon", "s3 cabriolet", excludes=("rs3", "rs 3"), engines=(
        E("1.8T 210", 1781, "petrol", 210, years=(1999, 2001)), E("1.8T 225", 1781, "petrol", 225, years=(2001, 2003)),
        E("2.0 TFSI 265", 1984, "petrol", 265, years=(2006, 2012)),
        E("2.0 TFSI 300", 1984, "petrol", 300, years=(2013, 2016)),
        E("2.0 TFSI 310", 1984, "petrol", 310, years=(2016, 2024)),
        E("2.0 TFSI 333", 1984, "petrol", 333, years=(2024, 2027)),
    )),
    P("RS3", "rs 3", "rs3 sportback", "rs3 saloon", perf="super", gens=("8p", "8v", "8y"),
      excludes=("performance edition",), engines=(
          E("2.5 TFSI 340", 2480, "petrol", 340, years=(2011, 2012)),
          E("2.5 TFSI 367", 2480, "petrol", 367, years=(2015, 2017)),
          E("2.5 TFSI 400", 2480, "petrol", 400, years=(2017, 2027)),
      )),
    P("RS3 Performance Edition", "rs3 performance", "performance edition", perf="super", gens=("8y",),
      engines=(E("2.5 TFSI 407", 2480, "petrol", 407),)),
), body=("hatchback", "saloon", "convertible"), segment="small-family")

_A4_PERF = ("s4", "rs4", "rs 4")
A4 = M("A4", "a4 avant", "a4 allroad", "a4 cabriolet", "s4", "rs4", "rs 4", gens=(
    G("b5", "B5", (1995, 2001), "b5", "8d", fl=1999),
    G("b6", "B6", (2001, 2005), "b6", "8e"),
    G("b7", "B7", (2005, 2008), "b7", "8ec", "8ed"),
    G("b8", "B8", (2008, 2016), "b8", "8k", "b8.5", fl=2012, engines=(
        E("1.8 TFSI 120", 1798, "petrol", 120), E("1.8 TFSI 160", 1798, "petrol", 160),
        E("2.0 TFSI 211", 1984, "petrol", 211), E("2.0 TDI 136", 1968, "diesel", 136),
        E("2.0 TDI 143", 1968, "diesel", 143), E("2.0 TDI 150", 1968, "diesel", 150),
        E("2.0 TDI 177", 1968, "diesel", 177), E("3.0 TDI 240", 2967, "diesel", 240),
    )),
    G("b9", "B9", (2015, 2024), "b9", "8w", fl=2019, engines=(
        E("35 TFSI", 1984, "petrol", 150), E("40 TFSI", 1984, "petrol", 190), E("45 TFSI", 1984, "petrol", 245),
        E("2.0 TDI 150", 1968, "diesel", 150), E("2.0 TDI 190", 1968, "diesel", 190),
        E("3.0 TDI 272", 2967, "diesel", 272),
    )),
), trims=_audi_std(*_A4_PERF) + (
    T("Allroad", "allroad quattro", tier=3, gens=("b8", "b9")),
    T("DTM Edition", tier=4, gens=("b7",)), T("Ultra", tier=2, gens=("b8", "b9")),
    P("S4", "s4 avant", "s4 quattro", "s4 cabriolet", excludes=("rs4", "rs 4"), engines=(
        E("2.7 V6 biturbo 265", 2671, "petrol", 265, years=(1997, 2001)),
        E("4.2 V8 344", 4163, "petrol", 344, years=(2003, 2008)),
        E("3.0 TFSI 333", 2995, "petrol", 333, years=(2009, 2016)),
        E("3.0 TFSI 354", 2995, "petrol", 354, years=(2016, 2019)),
        E("3.0 TDI 347", 2967, "diesel", 347, years=(2019, 2024)),
    )),
    P("RS4", "rs 4", "rs4 avant", "rs4 cabriolet", perf="super", gens=("b5", "b7", "b8", "b9"),
      excludes=("rs4 competition",), engines=(
          E("2.7 V6 biturbo 380", 2671, "petrol", 380, years=(2000, 2001)),
          E("4.2 V8 420", 4163, "petrol", 420, years=(2006, 2008)),
          E("4.2 V8 450", 4163, "petrol", 450, years=(2012, 2015)),
          E("2.9 TFSI 450", 2894, "petrol", 450, years=(2018, 2024)),
      )),
    P("RS4 Competition", "rs4 competition", "rs 4 competition", perf="super", gens=("b9",),
      engines=(E("2.9 TFSI 450", 2894, "petrol", 450),)),
), body=("saloon", "estate", "convertible"), segment="family")

_A5_PERF = ("s5", "rs5", "rs 5")
A5 = M("A5", "a5 sportback", "a5 coupe", "a5 cabriolet", "s5", "rs5", "rs 5", gens=(
    G("8t", "8T", (2007, 2016), "8t", "8f", "b8", "mk1", fl=2011),
    G("f5", "F5", (2016, 2024), "f5", "b9", "mk2", fl=2020),
    G("b10", "B10", (2024, 2027), "b10", "mk3"),
), trims=_audi_std(*_A5_PERF) + (
    T("e-hybrid", "tfsi e", tier=3, gens=("b10",), engines=(E("TFSI e 299", 1984, "plugin-hybrid", 299),)),
    P("S5", "s5 sportback", "s5 coupe", "s5 cabriolet", "s5 avant", excludes=("rs5", "rs 5"), engines=(
        E("4.2 V8 354", 4163, "petrol", 354, years=(2007, 2011)),
        E("3.0 TFSI 333", 2995, "petrol", 333, years=(2009, 2016)),
        E("3.0 TFSI 354", 2995, "petrol", 354, years=(2016, 2019)),
        E("3.0 TDI 347", 2967, "diesel", 347, years=(2019, 2024)),
        E("3.0 TFSI 367", 2995, "petrol", 367, years=(2024, 2027)),
    )),
    P("RS5", "rs 5", "rs5 sportback", "rs5 coupe", "rs5 cabriolet", perf="super", gens=("8t", "f5"), engines=(
        E("4.2 V8 450", 4163, "petrol", 450, years=(2010, 2015)),
        E("2.9 TFSI 450", 2894, "petrol", 450, years=(2017, 2024)),
    )),
), body=("coupe", "hatchback", "convertible", "estate", "saloon"), segment="family")

_A6_PERF = ("s6", "rs6", "rs 6")
A6 = M("A6", "a6 avant", "a6 allroad", "allroad", "s6", "rs6", "rs 6", gens=(
    G("c4", "C4", (1994, 1997), "c4", "4a"),
    G("c5", "C5", (1997, 2005), "c5", "4b", fl=2001),
    G("c6", "C6", (2004, 2011), "c6", "4f", fl=2008),
    G("c7", "C7", (2011, 2018), "c7", "4g", fl=2014, engines=(
        E("2.0 TDI 177", 1968, "diesel", 177), E("2.0 TDI 190 Ultra", 1968, "diesel", 190, "ultra"),
        E("3.0 TDI 204", 2967, "diesel", 204), E("3.0 TDI 245", 2967, "diesel", 245),
        E("3.0 BiTDI 313", 2967, "diesel", 313, "bitdi", "competition"), E("2.0 TFSI 180", 1984, "petrol", 180),
        E("3.0 TFSI 300", 2995, "petrol", 300),
    )),
    G("c8", "C8", (2018, 2025), "c8", "4k", fl=2023, engines=(
        E("40 TDI", 1968, "diesel", 204), E("45 TDI", 2967, "diesel", 231), E("50 TDI", 2967, "diesel", 286),
        E("40 TFSI", 1984, "petrol", 204), E("45 TFSI", 1984, "petrol", 245),
        E("50 TFSI e", 1984, "plugin-hybrid", 299), E("55 TFSI e", 1984, "plugin-hybrid", 367),
    )),
    G("c9", "C9", (2025, 2027), "c9", "a6 2025"),
), trims=_audi_std(*_A6_PERF) + (
    T("Allroad", "allroad quattro", tier=3), T("Le Mans", "s line le mans", tier=4, gens=("c6",)),
    T("Executive", "se executive", "executive se", tier=3),
    T("Ultra", tier=2, gens=("c7",)),
    P("S6", "s6 avant", "s6 saloon", excludes=("rs6", "rs 6", "s6 e-tron"), engines=(
        E("4.2 V8 340", 4172, "petrol", 340, years=(1999, 2004)),
        E("5.2 V10 435", 5204, "petrol", 435, years=(2006, 2011)),
        E("4.0 TFSI 420", 3993, "petrol", 420, years=(2012, 2014)),
        E("4.0 TFSI 450", 3993, "petrol", 450, years=(2015, 2018)),
        E("3.0 TDI 349", 2967, "diesel", 349, years=(2019, 2025)),
    )),
    P("RS6", "rs 6", "rs6 avant", "rs6 saloon", perf="super", gens=("c5", "c6", "c7", "c8"),
      excludes=("rs6 performance", "rs 6 performance", "rs6 gt"), engines=(
          E("4.2 V8 biturbo 450", 4172, "petrol", 450, years=(2002, 2004)),
          E("5.0 V10 580", 4991, "petrol", 580, years=(2008, 2010)),
          E("4.0 TFSI 560", 3993, "petrol", 560, years=(2013, 2018)),
          E("4.0 TFSI 600", 3996, "petrol", 600, years=(2020, 2025)),
      )),
    P("RS6 Performance", "rs6 performance", "rs 6 performance", "rs6 avant performance", "rs6 gt", perf="super",
      gens=("c7", "c8"), engines=(
          E("4.0 TFSI 605", 3993, "petrol", 605, years=(2015, 2018)),
          E("4.0 TFSI 630", 3996, "petrol", 630, years=(2024, 2025)),
      )),
), body=("saloon", "estate"), segment="exec", excludes=("a6 e-tron", "a6 etron"))

A6_E_TRON = M("A6 e-tron", "a6 etron", "s6 e-tron", "s6 etron", "a6 avant e-tron", gens=(
    G("mk1", "Mk1", (2024, 2027), "ppe"),
), trims=_audi_std("s6 e-tron", "s6 etron") + (
    P("S6 e-tron", "s6 etron", "s6", engines=(E("S6 e-tron 551", None, "electric", 551),)),
), body=("saloon", "estate"), segment="exec", slug="a6-e-tron")

_A7_PERF = ("s7", "rs7", "rs 7")
A7 = M("A7", "a7 sportback", "s7", "rs7", "rs 7", gens=(
    G("4g", "4G", (2010, 2018), "4g", "c7", "mk1", fl=2015),
    G("4k", "4K", (2018, 2025), "4k", "c8", "mk2", fl=2023),
), trims=_audi_std(*_A7_PERF) + (
    P("S7", "s7 sportback", excludes=("rs7", "rs 7"), engines=(
        E("4.0 TFSI 420", 3993, "petrol", 420, years=(2012, 2014)),
        E("4.0 TFSI 450", 3993, "petrol", 450, years=(2015, 2018)),
        E("3.0 TDI 349", 2967, "diesel", 349, years=(2019, 2025)),
    )),
    P("RS7", "rs 7", "rs7 sportback", perf="super", excludes=("rs7 performance", "rs 7 performance"), engines=(
        E("4.0 TFSI 560", 3993, "petrol", 560, years=(2013, 2018)),
        E("4.0 TFSI 600", 3996, "petrol", 600, years=(2020, 2025)),
    )),
    P("RS7 Performance", "rs7 performance", "rs 7 performance", "rs7 sportback performance", perf="super",
      engines=(E("4.0 TFSI 605", 3993, "petrol", 605, years=(2015, 2018)),
               E("4.0 TFSI 630", 3996, "petrol", 630, years=(2024, 2025)))),
), body=("hatchback",), segment="exec")

A8 = M("A8", "a8 l", "a8l", "s8", gens=(
    G("d2", "D2", (1994, 2002), "d2", "4d", fl=1999),
    G("d3", "D3", (2002, 2010), "d3", "4e", fl=2005),
    G("d4", "D4", (2010, 2017), "d4", "4h", fl=2014),
    G("d5", "D5", (2018, 2027), "d5", "4n", fl=2022),
), trims=(
    T("SE", "se executive", tier=2), T("Sport", tier=3), T("Executive", tier=3), T("Vorsprung", tier=4),
    T("Black Edition", tier=4, excludes=("s8",)), T("S line", "s-line", "sline", tier=4, excludes=("s8",)),
    T("L", "a8 l", "a8l", "lwb", "long wheelbase", tier=3, name_alias=False),
    T("Hybrid", "tfsi e", "60 tfsi e", tier=3),
    P("W12", "6.0 w12", "a8 w12", engines=(E("6.0 W12 450", 5998, "petrol", 450, years=(2004, 2010)),
                                           E("6.3 W12 500", 6299, "petrol", 500, years=(2011, 2017)))),
    P("S8", "s8 plus", "s8 quattro", perf="super", engines=(
        E("4.2 V8 340", 4172, "petrol", 340, years=(1996, 2002)),
        E("5.2 V10 450", 5204, "petrol", 450, years=(2006, 2010)),
        E("4.0 TFSI 520", 3993, "petrol", 520, years=(2012, 2017)),
        E("4.0 TFSI 605 Plus", 3993, "petrol", 605, years=(2016, 2017)),
        E("4.0 TFSI 571", 3996, "petrol", 571, years=(2020, 2027)),
    )),
), body=("saloon",), segment="luxury")

Q2 = M("Q2", "sq2", gens=(G("ga", "GA", (2016, 2027), "ga", "mk1", fl=2021),), trims=_audi_std("sq2") + (
    P("SQ2", "sq 2", engines=(E("2.0 TFSI 300", 1984, "petrol", 300),)),
), body=("suv",), segment="suv")

Q3 = M("Q3", "q3 sportback", "rsq3", "rs q3", "rs3 q3", gens=(
    G("8u", "8U", (2011, 2018), "8u", "mk1", fl=2015),
    G("f3", "F3", (2018, 2025), "f3", "mk2"),
    G("mk3", "Mk3", (2025, 2027), "mk3", "3rd gen"),
), trims=_audi_std("rsq3", "rs q3") + (
    T("TFSI e", "45 tfsi e", tier=3, gens=("f3", "mk3"), engines=(E("45 TFSI e", 1395, "plugin-hybrid", 245),)),
    P("RSQ3", "rs q3", "rs-q3", "rsq3 sportback", "rs q3 sportback", perf="super", gens=("8u", "f3"), engines=(
        E("2.5 TFSI 310", 2480, "petrol", 310, years=(2013, 2015)),
        E("2.5 TFSI 340", 2480, "petrol", 340, years=(2015, 2016)),
        E("2.5 TFSI 367", 2480, "petrol", 367, years=(2016, 2018)),
        E("2.5 TFSI 400", 2480, "petrol", 400, years=(2019, 2025)),
    )),
), body=("suv",), segment="suv")

Q4_E_TRON = M("Q4 e-tron", "q4 etron", "q4 sportback e-tron", "q4", gens=(
    G("mk1", "Mk1", (2021, 2027), "fz", fl=2024),
), trims=_audi_std() + (
    T("35", "q4 35", tier=1, name_alias=False), T("40", "q4 40", tier=2, name_alias=False),
    T("45", "q4 45", tier=2, name_alias=False), T("50", "q4 50", "50 quattro", tier=3, name_alias=False),
), body=("suv",), segment="suv", slug="q4-e-tron")

_Q5_PERF = ("sq5",)
Q5 = M("Q5", "q5 sportback", "sq5", gens=(
    G("8r", "8R", (2008, 2017), "8r", "mk1", fl=2012),
    G("fy", "FY", (2017, 2024), "fy", "80a", "mk2", fl=2020),
    G("gu", "GU", (2025, 2027), "gu", "mk3"),
), trims=_audi_std(*_Q5_PERF) + (
    T("Hybrid", "hybrid quattro", tier=3, gens=("8r",)),
    T("TFSI e", "50 tfsi e", "55 tfsi e", tier=3, gens=("fy", "gu"), engines=(
        E("50 TFSI e", 1984, "plugin-hybrid", 299), E("55 TFSI e", 1984, "plugin-hybrid", 367))),
    P("SQ5", "sq 5", "sq5 sportback", "sq5 plus", "sq5 tdi", engines=(
        E("3.0 BiTDI 313", 2967, "diesel", 313, years=(2013, 2016)),
        E("3.0 BiTDI 326 Plus", 2967, "diesel", 340, years=(2016, 2017)),
        E("3.0 TFSI 354", 2995, "petrol", 354, years=(2017, 2019)),
        E("3.0 TDI 347", 2967, "diesel", 347, years=(2019, 2024)),
        E("3.0 TFSI 367", 2995, "petrol", 367, years=(2025, 2027)),
    )),
), body=("suv",), segment="suv")

Q6_E_TRON = M("Q6 e-tron", "q6 etron", "sq6 e-tron", "sq6", "q6 sportback e-tron", gens=(
    G("mk1", "Mk1", (2024, 2027), "ppe"),
), trims=_audi_std("sq6") + (
    P("SQ6 e-tron", "sq6", "sq6 etron", engines=(E("SQ6 e-tron 517", None, "electric", 517),)),
), body=("suv",), segment="suv", slug="q6-e-tron")

Q7 = M("Q7", "sq7", gens=(
    G("4l", "4L", (2006, 2015), "4l", "mk1", fl=2009),
    G("4m", "4M", (2015, 2027), "4m", "mk2", fl=2019),
), trims=_audi_std("sq7", "v12") + (
    T("e-tron", "q7 e-tron", "tfsi e", "55 tfsi e", "60 tfsi e", tier=3, gens=("4m",)),
    P("V12 TDI", "6.0 v12", "v12", perf="super", gens=("4l",), engines=(E("6.0 V12 TDI", 5934, "diesel", 500),)),
    P("SQ7", "sq 7", "sq7 tdi", "sq7 tfsi", perf="super", gens=("4m",), engines=(
        E("4.0 TDI 435", 3956, "diesel", 435, years=(2016, 2020)),
        E("4.0 TFSI 507", 3996, "petrol", 507, years=(2021, 2027)),
    )),
), body=("suv",), segment="suv")

Q8 = M("Q8", "sq8", "rsq8", "rs q8", gens=(G("4m", "4M", (2018, 2027), "4m", "4mn", "mk1", fl=2023),), trims=(
    _audi_std("sq8", "rsq8", "rs q8") + (
        T("TFSI e", "55 tfsi e", "60 tfsi e", tier=3),
        P("SQ8", "sq 8", "sq8 tdi", "sq8 tfsi", perf="super", excludes=("sq8 e-tron", "sq8 etron"), engines=(
            E("4.0 TDI 435", 3956, "diesel", 435, years=(2019, 2020)),
            E("4.0 TFSI 507", 3996, "petrol", 507, years=(2020, 2027)),
        )),
        P("RSQ8", "rs q8", "rs-q8", perf="super", excludes=("rsq8 performance", "rs q8 performance"),
          engines=(E("4.0 TFSI 600", 3996, "petrol", 600),)),
        P("RSQ8 Performance", "rsq8 performance", "rs q8 performance", perf="super", years=(2024, 2027),
          engines=(E("4.0 TFSI 640", 3996, "petrol", 640),)),
    )
), body=("suv",), segment="suv", excludes=("q8 e-tron", "q8 etron", "sq8 e-tron", "sq8 etron"))

E_TRON = M("e-tron", "etron", "e-tron sportback", "q8 e-tron", "q8 etron", "q8 sportback e-tron", "sq8 e-tron", gens=(
    G("ge", "GE", (2019, 2025), "ge", "mk1", fl=2023),
), trims=_audi_std("sq8 e-tron", "sq8 etron") + (
    T("50", "e-tron 50", "50 quattro", tier=2, name_alias=False),
    T("55", "e-tron 55", "55 quattro", tier=3, name_alias=False),
    P("S", "e-tron s", "etron s", "sq8 e-tron", "sq8 etron", name_alias=False,
      excludes=("s line", "s-line", "sline"), engines=(E("e-tron S 503", None, "electric", 503),)),
), body=("suv",), segment="suv",
    excludes=("e-tron gt", "etron gt", "q4 e-tron", "q4 etron", "q6 e-tron", "q6 etron", "a6 e-tron",
              "a6 etron", "a3 e-tron", "sportback e-tron", "q7 e-tron", "s6 e-tron"))

E_TRON_GT = M("e-tron GT", "etron gt", "rs e-tron gt", "rs etron gt", "s e-tron gt", gens=(
    G("mk1", "Mk1", (2021, 2027), "fw", fl=2024),
), trims=(
    T("quattro", "e-tron gt quattro", tier=2, name_alias=False), T("Carbon Black", tier=4),
    T("Vorsprung", tier=4, excludes=("rs e-tron", "rs etron")),
    P("S e-tron GT", "s e-tron gt", "s etron gt", name_alias=False, years=(2024, 2027),
      excludes=("rs e-tron", "rs etron"), engines=(E("S e-tron GT 680", None, "electric", 680),)),
    P("RS e-tron GT", "rs e-tron gt", "rs etron gt", "rs e-tron", perf="super", name_alias=False,
      excludes=("rs e-tron gt performance",), engines=(
          E("RS e-tron GT 646", None, "electric", 646, years=(2021, 2024)),
          E("RS e-tron GT 857", None, "electric", 857, years=(2024, 2027)),
      )),
    P("RS e-tron GT Performance", "rs e-tron gt performance", "rs etron gt performance", perf="super",
      name_alias=False, years=(2024, 2027), engines=(E("RS e-tron GT Performance 925", None, "electric", 925),)),
), body=("saloon",), segment="luxury", slug="e-tron-gt")

TT = M("TT", "tt coupe", "tt roadster", "tts", "tt rs", "ttrs", "tt-rs", gens=(
    G("8n", "8N", (1998, 2006), "8n", "mk1", "mk 1", "mki", "1st gen"),
    G("8j", "8J", (2006, 2014), "8j", "mk2", "mk 2", "mkii", "2nd gen", fl=2010),
    G("8s", "8S", (2014, 2023), "8s", "fv", "mk3", "mk 3", "mkiii", "3rd gen", fl=2019),
), trims=(
    T("Sport", tier=2, gens=("8j", "8s"), excludes=("quattro sport",)),
    T("S line", "s-line", "sline", tier=4, excludes=("tts", "tt rs", "ttrs")),
    T("Black Edition", "black ed", tier=4, excludes=("tts", "tt rs", "ttrs")),
    T("Final Edition", tier=3, excludes=("tts", "tt rs", "ttrs")),
    T("Vorsprung", tier=4, excludes=("tts", "tt rs", "ttrs")),
    T("Competition", tier=4, excludes=("tts", "tt rs", "ttrs")), T("Celebration", tier=3),
    T("Quattro", "1.8t quattro", "225 quattro", tier=3, gens=("8n",), perf="warm", excludes=("quattro sport",)),
    T("V6", "3.2 v6", "tt v6", "3.2 quattro", tier=3, perf="warm", gens=("8n", "8j"),
      engines=(E("3.2 VR6", 3189, "petrol", 250),)),
    P("Quattro Sport", "quattro sport", "tt quattro sport", gens=("8n",),
      engines=(E("1.8T 240", 1781, "petrol", 240),)),
    P("TTS", "tts coupe", "tts roadster", gens=("8j", "8s"), engines=(
        E("2.0 TFSI 272", 1984, "petrol", 272, years=(2008, 2014)),
        E("2.0 TFSI 310", 1984, "petrol", 310, years=(2015, 2018)),
        E("2.0 TFSI 306", 1984, "petrol", 306, years=(2019, 2023)),
    )),
    P("TT RS", "ttrs", "tt-rs", "tt rs plus", "tt rs coupe", "tt rs roadster", perf="super", name_alias=True,
      gens=("8j", "8s"), engines=(
          E("2.5 TFSI 340", 2480, "petrol", 340, years=(2009, 2014)),
          E("2.5 TFSI 360 Plus", 2480, "petrol", 360, years=(2012, 2014)),
          E("2.5 TFSI 400", 2480, "petrol", 400, years=(2016, 2023)),
      )),
), body=("coupe", "convertible"), segment="sports")

R8 = M("R8", "r8 spyder", "r8 coupe", gens=(
    G("42", "Type 42", (2007, 2015), "type 42", "mk1", "1st gen", fl=2012),
    G("4s", "Type 4S", (2015, 2024), "type 4s", "mk2", "2nd gen", fl=2019),
), trims=(
    P("V8", "4.2 v8", "r8 v8", perf="super", gens=("42",), engines=(E("4.2 V8 FSI", 4163, "petrol", 420),)),
    P("V10", "5.2 v10", "r8 v10", perf="super", excludes=("v10 plus", "v10 performance", "rws", "gt"), engines=(
        E("5.2 V10 525", 5204, "petrol", 525, years=(2009, 2015)),
        E("5.2 V10 540", 5204, "petrol", 540, years=(2015, 2018)),
        E("5.2 V10 570", 5204, "petrol", 570, years=(2019, 2024)),
    )),
    P("V10 Plus", "r8 v10 plus", "v10plus", perf="super", engines=(
        E("5.2 V10 550 Plus", 5204, "petrol", 550, years=(2013, 2015)),
        E("5.2 V10 610 Plus", 5204, "petrol", 610, years=(2015, 2018)),
    )),
    P("V10 Performance", "r8 v10 performance", "performance", perf="super", gens=("4s",),
      excludes=("rws",), engines=(E("5.2 V10 620", 5204, "petrol", 620),)),
    P("RWS", "rws", "rwd", "v10 rwd", "v10 rws", "performance rwd", perf="super", gens=("4s",),
      engines=(E("5.2 V10 540 RWD", 5204, "petrol", 540), E("5.2 V10 570 RWD", 5204, "petrol", 570))),
    P("GT", "r8 gt", perf="super", engines=(E("5.2 V10 560 GT", 5204, "petrol", 560, years=(2011, 2012)),
                                           E("5.2 V10 620 GT RWD", 5204, "petrol", 620, years=(2023, 2024)))),
), body=("coupe", "convertible"), segment="sports")

AUDI_CABRIOLET = M("Cabriolet", "audi cabriolet", "80 cabriolet", gens=(
    G("b4", "B4", (1991, 2000), "b4", "8g"),
), body=("convertible",), segment="family", slug="cabriolet",
    excludes=("a3 cabriolet", "a4 cabriolet", "a5 cabriolet", "tt", "s5 cabriolet", "rs4 cabriolet",
              "rs5 cabriolet", "s4 cabriolet", "a3 cabrio", "s3 cabriolet"))

AUDI = Make("Audi", "audi", aliases=("audi",), models=(
    A1, A2, A3, A4, A5, A6, A6_E_TRON, A7, A8, Q2, Q3, Q4_E_TRON, Q5, Q6_E_TRON, Q7, Q8, E_TRON,
    E_TRON_GT, TT, R8, AUDI_CABRIOLET,
))

# ---------------------------------------------------------------------------
# SEAT
# ---------------------------------------------------------------------------

_SEAT_PERF = ("cupra", "cupra r", "bocanegra")
SEAT_S = T("S", "s a/c", "s ac", tier=1, name_alias=False, excludes=("cupra",))
SEAT_E = T("E", "seat e", tier=1, name_alias=False)
SEAT_SE = T("SE", tier=2, excludes=("se technology", "se dynamic", "se lux", "se copa", "se tech"))
SEAT_SE_TECH = T("SE Technology", "se tech", "se technology lux", tier=2)
SEAT_SE_DYN = T("SE Dynamic", "se dynamic technology", tier=2)
SEAT_SE_LUX = T("SE Lux", tier=3)
SEAT_SE_COPA = T("SE Copa", "copa", tier=2)
SEAT_FR = T("FR", "fr technology", "fr tech", "fr-line", "fr line", "fr edition", "fr black", "fr red edition",
            tier=4, excludes=("fr sport",) + _SEAT_PERF)
SEAT_FR_SPORT = T("FR Sport", "fr sport", tier=4, excludes=_SEAT_PERF)
SEAT_XCELLENCE = T("Xcellence", "xcellence technology", tier=3, excludes=("xcellence lux",))
SEAT_XCELLENCE_LUX = T("Xcellence Lux", tier=3)
SEAT_XPERIENCE = T("Xperience", "x-perience", tier=3, excludes=("xperience lux",))
SEAT_REFERENCE = T("Reference", tier=1)
SEAT_STYLANCE = T("Stylance", tier=2)
SEAT_SPORT = T("Sport", tier=3, excludes=("fr sport", "sport coupe", "sportcoupe") + _SEAT_PERF)
SEAT_ECOMOTIVE = T("Ecomotive", tier=2)
SEAT_TOCA = T("Toca", tier=2)
SEAT_CHILL = T("Chill", tier=2)
SEAT_BLACK = T("Black Edition", "black ed", tier=4, excludes=_SEAT_PERF)
SEAT_EHYBRID = T("e-Hybrid", "ehybrid", "e hybrid", tier=3)
SEAT_STD = (SEAT_S, SEAT_E, SEAT_SE, SEAT_SE_TECH, SEAT_SE_DYN, SEAT_FR, SEAT_FR_SPORT, SEAT_XCELLENCE,
            SEAT_XCELLENCE_LUX, SEAT_BLACK)

IBIZA = M("Ibiza", "ibiza sc", "ibiza st", "ibiza sport coupe", gens=(
    G("6k", "Mk2", (1993, 2002), *_mk(2, "6k", "6k1", "6k2", "typ 6k"), fl=1999),
    G("6l", "Mk3", (2002, 2008), *_mk(3, "6l", "typ 6l")),
    G("6j", "Mk4", (2008, 2017), *_mk(4, "6j", "6p", "typ 6j"), fl=2012),
    G("kj", "Mk5", (2017, 2027), *_mk(5, "kj", "kj1", "typ kj"), fl=2021, engines=(
        E("1.0 MPI 80", 999, "petrol", 80), E("1.0 TSI 95", 999, "petrol", 95), E("1.0 TSI 110", 999, "petrol", 110),
        E("1.5 TSI 150", 1498, "petrol", 150), E("1.6 TDI 95", 1598, "diesel", 95),
    )),
), trims=SEAT_STD + (
    SEAT_REFERENCE, SEAT_STYLANCE, SEAT_SPORT, SEAT_TOCA, SEAT_CHILL, SEAT_ECOMOTIVE, SEAT_SE_COPA,
    T("Sport Rider", tier=3), T("Connect", tier=2), T("Anniversary", tier=4), T("Style", tier=2),
    T("Bocanegra", "boca negra", tier=4, gens=("6j",)),
    P("Cupra", "ibiza cupra", "cupra tdi", "cupra 180", "cupra 192", gens=("6k", "6l", "6j"),
      excludes=("cupra r",), engines=(
          E("2.0 16v Cupra", 1984, "petrol", 150, years=(1996, 1999)),
          E("1.8T Cupra 156", 1781, "petrol", 156, years=(2000, 2002)),
          E("1.8T Cupra 180", 1781, "petrol", 180, years=(2004, 2008)),
          E("1.9 TDI Cupra 160", 1896, "diesel", 160, years=(2004, 2008)),
          E("1.4 TSI Cupra 180", 1390, "petrol", 180, years=(2010, 2015)),
          E("1.8 TSI Cupra 192", 1798, "petrol", 192, years=(2016, 2017)),
      )),
    P("Cupra R", "ibiza cupra r", "cupra-r", gens=("6k",), engines=(E("1.8T Cupra R 180", 1781, "petrol", 180),)),
), body=("hatchback", "estate"), segment="supermini")

LEON = M("Leon", "leon st", "leon sc", "leon estate", "leon x-perience", gens=(
    G("1m", "Mk1", (1999, 2006), *_mk(1, "1m", "typ 1m")),
    G("1p", "Mk2", (2005, 2013), *_mk(2, "1p", "typ 1p"), fl=2009),
    G("5f", "Mk3", (2013, 2020), *_mk(3, "5f", "typ 5f"), fl=2017, engines=(
        E("1.2 TSI 110", 1197, "petrol", 110), E("1.4 TSI 125", 1395, "petrol", 125),
        E("1.4 EcoTSI 150", 1395, "petrol", 150, "ecotsi"), E("1.5 EcoTSI 130", 1498, "petrol", 130),
        E("1.5 EcoTSI 150", 1498, "petrol", 150), E("1.8 TSI 180", 1798, "petrol", 180),
        E("1.6 TDI 110", 1598, "diesel", 110), E("2.0 TDI 150", 1968, "diesel", 150),
        E("2.0 TDI 184", 1968, "diesel", 184),
    )),
    G("kl", "Mk4", (2020, 2027), *_mk(4, "kl", "kl1", "typ kl"), fl=2024),
), trims=SEAT_STD + (
    SEAT_REFERENCE, SEAT_STYLANCE, SEAT_SPORT, SEAT_SE_LUX, SEAT_SE_COPA, SEAT_ECOMOTIVE, SEAT_XPERIENCE,
    SEAT_EHYBRID, T("Sport Limited", tier=3),
    P("Cupra", "leon cupra", "cupra 4", "cupra 4drive", "cupra 265", "cupra 280", "cupra 290", "cupra 300",
      "cupra k1", "cupra black", "cupra st", "cupra carbon", gens=("1m", "1p", "5f"), excludes=("cupra r",),
      engines=(
          E("2.8 V6 Cupra 4", 2792, "petrol", 204, years=(2000, 2003)),
          E("1.8T Cupra 180", 1781, "petrol", 180, years=(2000, 2006)),
          E("2.0 TFSI Cupra 240", 1984, "petrol", 240, years=(2007, 2012)),
          E("2.0 TSI Cupra 265", 1984, "petrol", 265, years=(2014, 2015)),
          E("2.0 TSI Cupra 280", 1984, "petrol", 280, years=(2014, 2016)),
          E("2.0 TSI Cupra 290", 1984, "petrol", 290, years=(2016, 2017)),
          E("2.0 TSI Cupra 300", 1984, "petrol", 300, years=(2017, 2020)),
      )),
    P("Cupra R", "leon cupra r", "cupra-r", perf="super", gens=("1m", "1p", "5f"), engines=(
        E("1.8T Cupra R 210", 1781, "petrol", 210, years=(2002, 2003)),
        E("1.8T Cupra R 225", 1781, "petrol", 225, years=(2003, 2006)),
        E("2.0 TFSI Cupra R 265", 1984, "petrol", 265, years=(2010, 2012)),
        E("2.0 TSI Cupra R 310", 1984, "petrol", 310, years=(2018, 2019)),
    )),
), body=("hatchback", "estate"), segment="small-family")

AROSA = M("Arosa", gens=(G("6h", "6H", (1997, 2004), "6h", fl=2000),), trims=(
    SEAT_S, T("SE", tier=2), T("Stella", tier=2), T("Sport", tier=3), T("Condor", tier=2),
), segment="city")

MII = M("Mii", "mii electric", gens=(G("kf", "KF", (2012, 2021), "kf", "aa", fl=2017),), trims=(
    SEAT_S, T("SE", tier=2), T("Toco", tier=2), T("Sport", tier=3), T("FR-Line", "fr line", tier=4),
    T("Design Mii", tier=3), T("Mii by Mango", "by mango", "mango", tier=3), T("Ecomotive", tier=2),
    T("Electric", "mii electric", tier=3, engines=(E("Mii Electric 83", None, "electric", 83),)),
), segment="city")

TOLEDO = M("Toledo", gens=(
    G("1m", "Mk2", (1999, 2004), *_mk(2, "1m")),
    G("5p", "Mk3", (2005, 2009), *_mk(3, "5p")),
    G("nh", "Mk4", (2012, 2019), *_mk(4, "nh", "kg")),
), trims=(SEAT_S, SEAT_SE, SEAT_SE_TECH, SEAT_STYLANCE, SEAT_REFERENCE, SEAT_SPORT, T("Style", tier=2),
          SEAT_FR, SEAT_ECOMOTIVE, T("V5", "2.3 v5", tier=3)),
    body=("hatchback", "saloon"), segment="small-family")

ALTEA = M("Altea", "altea xl", "altea freetrack", gens=(G("5p", "5P", (2004, 2015), "5p", fl=2009),), trims=(
    SEAT_S, SEAT_SE, SEAT_REFERENCE, SEAT_STYLANCE, SEAT_SPORT, SEAT_SE_COPA, SEAT_ECOMOTIVE, SEAT_FR,
    T("Freetrack", "free track", tier=3), T("Style", tier=2), T("I-Tech", "itech", tier=3),
), body=("mpv",), segment="mpv")

EXEO = M("Exeo", "exeo st", gens=(G("3r", "3R", (2009, 2013), "3r"),), trims=(
    SEAT_S, SEAT_SE, SEAT_SE_TECH, SEAT_SPORT, T("CR TDI", tier=2), SEAT_ECOMOTIVE,
), body=("saloon", "estate"), segment="family")

ALHAMBRA = M("Alhambra", gens=(
    G("7ms", "Mk1", (1996, 2010), *_mk(1, "7ms", "7m"), fl=2000),
    G("7n", "Mk2", (2010, 2020), *_mk(2, "7n")),
), trims=(SEAT_S, SEAT_SE, SEAT_SE_LUX, SEAT_REFERENCE, SEAT_STYLANCE, SEAT_ECOMOTIVE, SEAT_XCELLENCE,
          SEAT_SPORT, T("Sport Tech", tier=3)),
    body=("mpv",), segment="mpv")

SEAT_ATECA = M("Ateca", gens=(G("kh", "KH", (2016, 2027), "kh", "mk1", fl=2020),), trims=SEAT_STD + (
    SEAT_XPERIENCE, T("Xperience Lux", tier=3),
), body=("suv",), segment="suv", excludes=("cupra ateca",))

ARONA = M("Arona", gens=(G("kj7", "KJ7", (2017, 2027), "kj7", "mk1", fl=2021),), trims=SEAT_STD + (
    SEAT_XPERIENCE, T("Anniversary", tier=4),
), body=("suv",), segment="suv")

TARRACO = M("Tarraco", gens=(G("kn", "KN", (2019, 2024), "kn", "mk1"),), trims=SEAT_STD + (SEAT_EHYBRID,),
            body=("suv",), segment="suv")

CORDOBA = M("Cordoba", "cordoba vario", gens=(G("6k", "6K", (1994, 2002), "6k", "6k2", fl=1999),), trims=(
    SEAT_S, SEAT_SE, SEAT_SPORT, T("SX", tier=3), T("GTi", "gti", tier=4),
), body=("saloon", "coupe", "estate"), segment="supermini")

INCA = M("Inca", gens=(G("6k9", "6K9", (1995, 2003), "6k9"),), body=("van",), segment="van")

# "seat leon" / "seat ibiza" outrank the Cupra make alias in "SEAT Leon Cupra" titles
# (the decoder prefers the longest make phrase).
SEAT = Make("SEAT", "seat", aliases=("seat", "seat leon", "seat ibiza", "seat ateca"), models=(
    IBIZA, LEON, AROSA, MII, TOLEDO, ALTEA, EXEO, ALHAMBRA, SEAT_ATECA, ARONA, TARRACO, CORDOBA, INCA,
))

# ---------------------------------------------------------------------------
# Cupra (make from 2018; Formentor / Leon from 2020)
# ---------------------------------------------------------------------------

_CUPRA_STD = (
    T("V1", tier=2), T("V2", tier=3), T("V3", tier=3),
    T("e-Hybrid", "ehybrid", "e hybrid", "e-hybrid v1", "e-hybrid v2", tier=3,
      excludes=("vz e-hybrid", "vz ehybrid", "vz1", "vz2", "vz3")),
)

CUPRA_LEON = M("Leon", "cupra leon", "leon estate", gens=(
    G("kl", "Mk4", (2020, 2027), *_mk(4, "kl", "kl1"), fl=2024),
), trims=_CUPRA_STD + (
    P("VZ", "vz1", "vz2", "vz3", "vz edition", "vz cup", "vz e-hybrid", "vz ehybrid", "300 vz",
      "re:\\bvz\\s?[1-3]\\b", engines=(
          E("2.0 TSI 245", 1984, "petrol", 245), E("2.0 TSI 300", 1984, "petrol", 300),
          E("2.0 TSI 310", 1984, "petrol", 310), E("2.0 TSI 333", 1984, "petrol", 333),
          E("1.4 eHybrid 245", 1395, "plugin-hybrid", 245), E("1.5 eHybrid 272", 1498, "plugin-hybrid", 272),
      )),
), body=("hatchback", "estate"), segment="small-family", slug="leon",
    excludes=("seat",))

FORMENTOR = M("Formentor", gens=(G("km", "KM", (2020, 2027), "km", "mk1", fl=2024),), trims=_CUPRA_STD + (
    P("VZ", "vz1", "vz2", "vz3", "vzn", "vz edition", "vz e-hybrid", "vz ehybrid", "re:\\bvz\\s?[1-3]\\b",
      excludes=("vz5",), engines=(
          E("2.0 TSI 245", 1984, "petrol", 245), E("2.0 TSI 310", 1984, "petrol", 310),
          E("2.0 TSI 333", 1984, "petrol", 333), E("1.4 eHybrid 245", 1395, "plugin-hybrid", 245),
          E("1.5 eHybrid 272", 1498, "plugin-hybrid", 272),
      )),
    P("VZ5", "vz 5", "vz5 taiga grey", "2.5 tfsi vz5", perf="super",
      engines=(E("2.5 TFSI 390", 2480, "petrol", 390),)),
), body=("suv",), segment="suv")

CUPRA_ATECA = M("Ateca", "cupra ateca", excludes=("seat",), gens=(G("kh", "KH", (2018, 2024), "kh", "mk1", fl=2020),), trims=(
    P("VZ", "cupra ateca", "vz1", "vz2", "vzn", "comfort & sound", "comfort and sound", "special edition",
      "2.0 tsi 300", engines=(E("2.0 TSI 300", 1984, "petrol", 300),)),
), body=("suv",), segment="suv", slug="ateca")

BORN = M("Born", gens=(G("k1", "K1", (2021, 2027), "k1", "mk1"),), trims=(
    T("V1", tier=2), T("V2", tier=3), T("V3", tier=3), T("e-Boost", "eboost", "e boost", tier=3),
    P("VZ", "born vz", engines=(E("VZ 326", None, "electric", 326),)),
), segment="small-family")

TAVASCAN = M("Tavascan", gens=(G("mk1", "Mk1", (2024, 2027)),), trims=(
    T("Endurance", tier=2), T("V1", tier=2), T("V2", tier=3),
    P("VZ", "tavascan vz", engines=(E("VZ 340", None, "electric", 340),)),
), body=("suv",), segment="suv")

TERRAMAR = M("Terramar", gens=(G("mk1", "Mk1", (2024, 2027)),), trims=_CUPRA_STD + (
    P("VZ", "vz1", "vz2", "vz3", "vz e-hybrid", "re:\\bvz\\s?[1-3]\\b",
      engines=(E("2.0 TSI 265", 1984, "petrol", 265), E("1.5 eHybrid 272", 1498, "plugin-hybrid", 272))),
), body=("suv",), segment="suv")

CUPRA = Make("Cupra", "cupra", aliases=("cupra",), models=(
    CUPRA_LEON, FORMENTOR, CUPRA_ATECA, BORN, TAVASCAN, TERRAMAR,
))

# ---------------------------------------------------------------------------
# Skoda
# ---------------------------------------------------------------------------

_SK_PERF = ("vrs", "v rs", "vrs challenge")
SK_S = T("S", "s", tier=1, name_alias=False, excludes=("se", "s line"))
SK_SE = T("SE", tier=2, excludes=("se l", "sel", "se drive", "se technology", "se tech", "se sport",
                                  "se business"))
SK_SE_DRIVE = T("SE Drive", tier=2)
SK_SE_TECH = T("SE Technology", "se tech", tier=2)
SK_SE_L = T("SE L", "sel", "se-l", "se l executive", "se l first edition", tier=3)
SK_SE_SPORT = T("SE Sport", tier=2)
SK_SPORTLINE = T("Sportline", "sport line", "sportline plus", tier=4, excludes=_SK_PERF)
SK_MONTE = T("Monte Carlo", "montecarlo", "monte-carlo", tier=4, excludes=_SK_PERF)
SK_LK = T("Laurin & Klement", "laurin and klement", "laurin klement", "l&k", "l & k", "lk", tier=4)
SK_EDITION = VW_EDITION
SK_ELEGANCE = T("Elegance", tier=3)
SK_AMBIENTE = T("Ambiente", tier=2)
SK_CLASSIC = T("Classic", tier=1)
SK_COMFORT = T("Comfort", tier=2)
SK_SCOUT = T("Scout", tier=3)
SK_GREENLINE = T("Greenline", "green line", tier=2)
SK_SELECTION = T("Selection", tier=2)
SK_SIGNATURE = T("Signature", tier=3)
SK_BLACK = T("Black Edition", "black ed", tier=4, excludes=_SK_PERF)
SK_COLOUR = T("Colour Edition", "color edition", tier=2)
SK_FIRST = T("First Edition", "1st edition", tier=3, excludes=("se l first edition",))
SK_IV = T("iV", "phev", tier=3, name_alias=False)

FABIA = M("Fabia", "fabia estate", "fabia vrs", gens=(
    G("6y", "Mk1", (2000, 2007), *_mk(1, "6y", "typ 6y"), fl=2004),
    G("5j", "Mk2", (2007, 2014), *_mk(2, "5j", "typ 5j"), fl=2010),
    G("nj", "Mk3", (2015, 2021), *_mk(3, "nj", "typ nj"), fl=2018),
    G("pj", "Mk4", (2021, 2027), *_mk(4, "pj", "typ pj"), fl=2025),
), trims=(
    SK_S, SK_SE, SK_SE_L, SK_SE_TECH, SK_SE_DRIVE, SK_CLASSIC, SK_COMFORT, SK_AMBIENTE, SK_ELEGANCE,
    SK_SCOUT, SK_MONTE, SK_GREENLINE, SK_SELECTION, SK_SIGNATURE, SK_COLOUR, SK_BLACK, SK_EDITION,
    T("Sport", tier=3, excludes=_SK_PERF + ("se sport",)), T("Design Edition", tier=3), T("Matt Edition", tier=3),
    T("Hatch", "hatchback", tier=1, name_alias=False),
    P("vRS", "v rs", "fabia vrs", "rs", gens=("6y", "5j"), engines=(
        E("1.9 TDI PD 130", 1896, "diesel", 130, years=(2003, 2007)),
        E("1.4 TSI 180", 1390, "petrol", 180, years=(2010, 2014)),
    )),
    P("130", "fabia 130", "130 edition", perf="warm", gens=("pj",), years=(2024, 2027),
      engines=(E("1.5 TSI 177", 1498, "petrol", 177),)),
), body=("hatchback", "estate"), segment="supermini")

OCTAVIA = M("Octavia", "octavia estate", "octavia hatch", "octavia vrs", "octavia scout", "octavia tour", gens=(
    G("1u", "Mk1", (1996, 2005), *_mk(1, "1u", "typ 1u", "tour"), fl=2000),  # UK sales ended 2004-5 (the Tour ran on abroad)
    G("1z", "Mk2", (2004, 2013), *_mk(2, "1z", "typ 1z"), fl=2009, engines=(
        E("1.4 TSI 122", 1390, "petrol", 122), E("1.8 TSI 160", 1798, "petrol", 160),
        E("1.6 TDI 105", 1598, "diesel", 105), E("1.9 TDI 105", 1896, "diesel", 105),
        E("2.0 TDI 140", 1968, "diesel", 140),
    )),
    G("5e", "Mk3", (2013, 2020), *_mk(3, "5e", "typ 5e"), fl=2017, engines=(
        E("1.0 TSI 115", 999, "petrol", 115), E("1.2 TSI 105", 1197, "petrol", 105),
        E("1.4 TSI 150", 1395, "petrol", 150), E("1.5 TSI 150", 1498, "petrol", 150),
        E("1.8 TSI 180", 1798, "petrol", 180), E("1.6 TDI 110", 1598, "diesel", 110),
        E("2.0 TDI 150", 1968, "diesel", 150),
    )),
    G("nx", "Mk4", (2020, 2027), *_mk(4, "nx", "typ nx"), fl=2024),
), trims=(
    SK_S, SK_SE, SK_SE_L, SK_SE_TECH, SK_SE_DRIVE, SK_SE_SPORT, SK_CLASSIC, SK_AMBIENTE, SK_ELEGANCE,
    SK_LK, SK_SCOUT, SK_GREENLINE, SK_SPORTLINE, SK_EDITION, SK_FIRST, SK_BLACK, SK_SELECTION, SK_IV,
    T("SE Business", tier=2), T("Design", tier=2),
    P("vRS", "v rs", "octavia vrs", "vrs challenge", "vrs 245", "vrs 230", "vrs estate", "vrs tdi", "rs", "rs 245",
      engines=(
          E("1.8T vRS 180", 1781, "petrol", 180, years=(2001, 2005)),
          E("2.0 TFSI vRS 200", 1984, "petrol", 200, years=(2006, 2013)),
          E("2.0 TDI vRS 170", 1968, "diesel", 170, years=(2006, 2013)),
          E("2.0 TSI vRS 220", 1984, "petrol", 220, years=(2013, 2017)),
          E("2.0 TSI vRS 230", 1984, "petrol", 230, years=(2015, 2017)),
          E("2.0 TSI vRS 245", 1984, "petrol", 245, years=(2017, 2024)),
          E("2.0 TDI vRS 184", 1968, "diesel", 184, years=(2013, 2020)),
          E("2.0 TDI vRS 200", 1968, "diesel", 200, years=(2020, 2027)),
          E("1.4 TSI iV vRS 245", 1395, "plugin-hybrid", 245, years=(2020, 2024)),
          E("2.0 TSI vRS 265", 1984, "petrol", 265, years=(2024, 2027)),
      )),
), body=("hatchback", "estate"), segment="family")

SUPERB = M("Superb", "superb estate", "superb hatch", gens=(
    G("3u", "Mk1", (2002, 2008), *_mk(1, "3u", "typ 3u"), fl=2006),
    G("3t", "Mk2", (2008, 2015), *_mk(2, "3t", "typ 3t"), fl=2013),
    G("3v", "Mk3", (2015, 2023), *_mk(3, "3v", "typ 3v"), fl=2019, engines=(
        E("1.4 TSI 150", 1395, "petrol", 150), E("1.5 TSI 150", 1498, "petrol", 150),
        E("2.0 TSI 220", 1984, "petrol", 220), E("2.0 TSI 272", 1984, "petrol", 272),
        E("2.0 TSI 280", 1984, "petrol", 280), E("1.6 TDI 120", 1598, "diesel", 120),
        E("2.0 TDI 150", 1968, "diesel", 150), E("2.0 TDI 190", 1968, "diesel", 190),
        E("1.4 TSI iV 218", 1395, "plugin-hybrid", 218, "iv"),
    )),
    G("3y", "Mk4", (2024, 2027), *_mk(4, "3y", "b9")),
), trims=(
    SK_S, SK_SE, SK_SE_L, SK_SE_TECH, SK_SE_DRIVE, SK_CLASSIC, SK_COMFORT, SK_ELEGANCE, SK_LK, SK_SPORTLINE,
    SK_GREENLINE, SK_EDITION, SK_SELECTION, SK_IV, SK_BLACK, T("SE Business", tier=2), T("Scout", tier=3),
    T("V6", "3.6 v6", "3.6 fsi", "v6 4x4", tier=3, perf="warm", gens=("3t",),
      engines=(E("3.6 V6 FSI", 3597, "petrol", 260),)),
), body=("hatchback", "estate"), segment="exec")

KODIAQ = M("Kodiaq", gens=(
    G("ns", "Mk1", (2017, 2024), *_mk(1, "ns", "ns7"), fl=2021),
    G("mk2", "Mk2", (2024, 2027), *_mk(2, "ps")),
), trims=(
    SK_S, SK_SE, SK_SE_L, SK_SE_TECH, SK_SE_DRIVE, SK_EDITION, SK_SPORTLINE, SK_LK, SK_SCOUT, SK_SELECTION,
    SK_IV, SK_BLACK,
    P("vRS", "v rs", "kodiaq vrs", "kodiaq rs", "rs", engines=(
        E("2.0 BiTDI 240", 1968, "diesel", 240, "bitdi", years=(2019, 2021)),
        E("2.0 TSI 245", 1984, "petrol", 245, years=(2021, 2023)),
        E("2.0 TSI 265", 1984, "petrol", 265, years=(2025, 2027)),
    )),
), body=("suv",), segment="suv")

KAROQ = M("Karoq", gens=(G("nu", "NU", (2017, 2027), "nu", "nu7", "mk1", fl=2022),), trims=(
    SK_S, SK_SE, SK_SE_L, SK_SE_TECH, SK_SE_DRIVE, SK_EDITION, SK_SPORTLINE, SK_SELECTION, SK_BLACK,
    T("Design", tier=2), SK_SCOUT,
), body=("suv",), segment="suv")

KAMIQ = M("Kamiq", gens=(G("nw4", "NW4", (2019, 2027), "nw4", "mk1", fl=2024),), trims=(
    SK_S, SK_SE, SK_SE_L, SK_SE_TECH, SK_SE_DRIVE, SK_MONTE, SK_EDITION, SK_COLOUR, SK_SELECTION, SK_SIGNATURE,
    SK_FIRST,
), body=("suv",), segment="suv")

SCALA = M("Scala", gens=(G("nw1", "NW1", (2019, 2027), "nw1", "mk1", fl=2024),), trims=(
    SK_S, SK_SE, SK_SE_L, SK_SE_TECH, SK_MONTE, SK_EDITION, SK_SIGNATURE, SK_FIRST, SK_SELECTION,
), segment="small-family")

CITIGO = M("Citigo", "citigo e iv", "citigo-e", gens=(G("nf", "NF", (2012, 2020), "nf", "aa", fl=2017),), trims=(
    SK_S, SK_SE, SK_SE_L, SK_MONTE, SK_COLOUR, T("Sport", tier=3, excludes=("se sport",)),
    T("GreenTech", "green tech", tier=2), VW_EDITION,
    T("e iV", "citigo e iv", "e-iv", "eiv", "citigo-e", tier=3, name_alias=False,
      engines=(E("e iV 83", None, "electric", 83),)),
), segment="city")

YETI = M("Yeti", "yeti outdoor", gens=(G("5l", "5L", (2009, 2017), "5l", "mk1", fl=2014),), trims=(
    SK_S, SK_SE, SK_SE_L, SK_SE_DRIVE, SK_SE_TECH, SK_ELEGANCE, SK_GREENLINE, SK_MONTE, SK_LK,
    T("Outdoor", tier=3), T("Experience", tier=3), T("Urban", tier=2), T("Adventure", tier=3),
    T("Black Edition", tier=4),
), body=("suv",), segment="suv")

RAPID = M("Rapid", "rapid spaceback", gens=(G("nh", "NH", (2013, 2019), "nh", "nh3", "mk1", fl=2017),), trims=(
    SK_S, SK_SE, SK_SE_L, SK_SE_TECH, SK_SE_SPORT, SK_ELEGANCE, SK_MONTE, SK_GREENLINE,
    T("Sport", tier=3, excludes=("se sport",)),
), segment="small-family")

ROOMSTER = M("Roomster", gens=(G("5j7", "5J7", (2006, 2015), "5j7", "mk1", fl=2010),), trims=(
    SK_S, SK_SE, SK_SE_L, SK_SCOUT, SK_COMFORT, SK_AMBIENTE, SK_ELEGANCE, SK_GREENLINE, T("SE Plus", tier=3),
    T("Style", tier=2),
), body=("mpv",), segment="mpv")

FELICIA = M("Felicia", gens=(G("6u", "6U", (1995, 2001), "6u", fl=1998),), trims=(
    T("LX", tier=1), T("GLX", tier=2), T("SLX", tier=3), T("Fun", tier=2),
), body=("hatchback", "estate", "pickup"), segment="supermini")

ENYAQ = M("Enyaq", "enyaq iv", "enyaq coupe", "enyaq coupe iv", gens=(
    G("5a", "Mk1", (2021, 2027), "5a", "mk1", fl=2025),
), trims=(
    T("Loft", tier=2), T("Lodge", tier=3), T("Suite", tier=3, excludes=("ecosuite",)),
    T("ecoSuite", "eco suite", tier=3), SK_SPORTLINE, SK_EDITION, SK_FIRST, SK_LK, T("SE", tier=2),
    T("SE L", "sel", tier=3, name_alias=True),
    T("60", "enyaq 60", tier=1, name_alias=False), T("80", "enyaq 80", tier=2, name_alias=False),
    T("80x", "enyaq 80x", tier=2, name_alias=False), T("85", "enyaq 85", tier=3, name_alias=False),
    T("85x", "enyaq 85x", tier=3, name_alias=False),
    P("vRS", "v rs", "enyaq vrs", "coupe vrs", "rs", engines=(
        E("vRS 299", None, "electric", 299, years=(2022, 2024)),
        E("vRS 340", None, "electric", 340, years=(2024, 2027)),
    )),
), body=("suv",), segment="suv")

ELROQ = M("Elroq", gens=(G("mk1", "Mk1", (2024, 2027)),), trims=(
    T("50", "elroq 50", tier=1, name_alias=False), T("60", "elroq 60", tier=2, name_alias=False),
    T("85", "elroq 85", tier=3, name_alias=False), SK_EDITION, T("SE L", "sel", tier=3), SK_SPORTLINE,
    P("vRS", "v rs", "elroq vrs", "elroq rs", "rs", engines=(E("vRS 340", None, "electric", 340),)),
), body=("suv",), segment="suv")

SKODA = Make("Skoda", "skoda", aliases=("skoda", "škoda", "scoda"), models=(
    FABIA, OCTAVIA, SUPERB, KODIAQ, KAROQ, KAMIQ, SCALA, CITIGO, YETI, RAPID, ROOMSTER, FELICIA, ENYAQ, ELROQ,
))

# ---------------------------------------------------------------------------
# Porsche
# ---------------------------------------------------------------------------

_911_GENS = (
    G("993", "993", (1994, 1998), "993", "type 993"),
    G("996", "996", (1998, 2005), "996", "996.1", "996.2", "996 1", "996 2", "type 996", fl=2002),
    G("997", "997", (2004, 2012), "997", "997.1", "997.2", "997 1", "997 2", "type 997", fl=2008),
    G("991", "991", (2011, 2019), "991", "991.1", "991.2", "991 1", "991 2", "type 991", fl=2016),
    G("992", "992", (2019, 2027), "992", "992.1", "992.2", "992 1", "992 2", "type 992", fl=2024),
)

_911_TURBO_EX = ("turbo", "gt3", "gt2", "gts")

PORSCHE_911 = M("911", "porsche 911", "carrera", "911 carrera", "911 turbo", "911 gt3", "911 targa", gens=_911_GENS,
                trims=(
    P("Carrera", "carrera 2", "c2", "carrera coupe", "carrera cabriolet", engines=(
        E("3.6 Carrera 272", 3600, "petrol", 272, years=(1994, 1995)),
        E("3.6 Carrera 285", 3600, "petrol", 285, years=(1996, 1998)),
        E("3.4 Carrera 300", 3387, "petrol", 300, years=(1998, 2001)),
        E("3.6 Carrera 320", 3596, "petrol", 320, years=(2002, 2005)),
        E("3.6 Carrera 325", 3596, "petrol", 325, years=(2004, 2008)),
        E("3.6 Carrera 345", 3614, "petrol", 345, years=(2008, 2012)),
        E("3.4 Carrera 350", 3436, "petrol", 350, years=(2011, 2015)),
        E("3.0 Carrera 370", 2981, "petrol", 370, years=(2016, 2019)),
        E("3.0 Carrera 385", 2981, "petrol", 385, years=(2019, 2024)),
        E("3.0 Carrera 394", 2981, "petrol", 394, years=(2024, 2027)),
    ), excludes=_911_TURBO_EX + ("carrera s", "carrera 4", "carrera t", "c2s", "c4", "c4s")),
    P("Carrera S", "c2s", "carrera 2s", "carrera s cabriolet", engines=(
        E("3.6 Carrera S 285", 3600, "petrol", 285, years=(1996, 1998)),
        E("3.8 Carrera S 355", 3824, "petrol", 355, years=(2004, 2008)),
        E("3.8 Carrera S 385", 3800, "petrol", 385, years=(2008, 2012)),
        E("3.8 Carrera S 400", 3800, "petrol", 400, years=(2011, 2015)),
        E("3.0 Carrera S 420", 2981, "petrol", 420, years=(2016, 2019)),
        E("3.0 Carrera S 450", 2981, "petrol", 450, years=(2019, 2024)),
        E("3.0 Carrera S 480", 2981, "petrol", 480, years=(2024, 2027)),
    ), excludes=_911_TURBO_EX),
    P("Carrera 4", "c4", "carrera 4 cabriolet", engines=(
        E("3.6 Carrera 4 285", 3600, "petrol", 285, years=(1994, 1998)),
        E("3.4 Carrera 4 300", 3387, "petrol", 300, years=(1998, 2001)),
        E("3.6 Carrera 4 320", 3596, "petrol", 320, years=(2002, 2005)),
        E("3.6 Carrera 4 325", 3596, "petrol", 325, years=(2005, 2008)),
        E("3.6 Carrera 4 345", 3614, "petrol", 345, years=(2008, 2012)),
        E("3.4 Carrera 4 350", 3436, "petrol", 350, years=(2012, 2015)),
        E("3.0 Carrera 4 370", 2981, "petrol", 370, years=(2016, 2019)),
        E("3.0 Carrera 4 385", 2981, "petrol", 385, years=(2019, 2027)),
    ), excludes=_911_TURBO_EX + ("carrera 4s", "c4s")),
    P("Carrera 4S", "c4s", "carrera 4 s", "carrera 4s cabriolet", engines=(
        E("3.6 Carrera 4S 285", 3600, "petrol", 285, years=(1995, 1998)),
        E("3.6 Carrera 4S 320", 3596, "petrol", 320, years=(2001, 2005)),
        E("3.8 Carrera 4S 355", 3824, "petrol", 355, years=(2005, 2008)),
        E("3.8 Carrera 4S 385", 3800, "petrol", 385, years=(2008, 2012)),
        E("3.8 Carrera 4S 400", 3800, "petrol", 400, years=(2012, 2015)),
        E("3.0 Carrera 4S 420", 2981, "petrol", 420, years=(2016, 2019)),
        E("3.0 Carrera 4S 450", 2981, "petrol", 450, years=(2019, 2024)),
        E("3.0 Carrera 4S 480", 2981, "petrol", 480, years=(2024, 2027)),
    ), excludes=_911_TURBO_EX),
    P("Carrera T", "911 t", gens=("991", "992"), engines=(
        E("3.0 Carrera T 370", 2981, "petrol", 370, years=(2017, 2019)),
        E("3.0 Carrera T 385", 2981, "petrol", 385, years=(2022, 2024)),
        E("3.0 Carrera T 394", 2981, "petrol", 394, years=(2025, 2027)),
    )),
    P("Targa", "targa 4", "911 targa", engines=(
        E("3.6 Targa 285", 3600, "petrol", 285, years=(1996, 1998)),
        E("3.6 Targa 320", 3596, "petrol", 320, years=(2002, 2005)),
        E("3.6 Targa 4 325", 3596, "petrol", 325, years=(2006, 2008)),
        E("3.6 Targa 4 345", 3614, "petrol", 345, years=(2009, 2012)),
        E("3.4 Targa 4 350", 3436, "petrol", 350, years=(2014, 2015)),
        E("3.0 Targa 4 370", 2981, "petrol", 370, years=(2016, 2019)),
        E("3.0 Targa 4 385", 2981, "petrol", 385, years=(2020, 2027)),
    ), excludes=("targa 4s", "targa s", "targa gts", "targa 4 gts")),
    P("Targa 4S", "targa s", "targa 4 s", gens=("997", "991", "992"), engines=(
        E("3.8 Targa 4S 355", 3824, "petrol", 355, years=(2006, 2008)),
        E("3.8 Targa 4S 385", 3800, "petrol", 385, years=(2009, 2012)),
        E("3.8 Targa 4S 400", 3800, "petrol", 400, years=(2014, 2015)),
        E("3.0 Targa 4S 420", 2981, "petrol", 420, years=(2016, 2019)),
        E("3.0 Targa 4S 450", 2981, "petrol", 450, years=(2020, 2024)),
    )),
    P("GTS", "carrera gts", "carrera 4 gts", "targa 4 gts", "targa gts", "911 gts", "c4 gts",
      gens=("997", "991", "992"), engines=(
          E("3.8 GTS 408", 3800, "petrol", 408, years=(2010, 2012)),
          E("3.8 GTS 430", 3800, "petrol", 430, years=(2014, 2016)),
          E("3.0 GTS 450", 2981, "petrol", 450, years=(2017, 2019)),
          E("3.0 GTS 480", 2981, "petrol", 480, years=(2021, 2024)),
          E("3.6 T-Hybrid GTS 541", 3591, "hybrid", 541, years=(2024, 2027)),
      )),
    P("Turbo", "911 turbo", "turbo cabriolet", perf="super", excludes=("turbo s",), engines=(
        E("3.6 Turbo 408", 3600, "petrol", 408, years=(1995, 1998)),
        E("3.6 Turbo 420", 3600, "petrol", 420, years=(2000, 2005)),
        E("3.6 Turbo 480", 3600, "petrol", 480, years=(2006, 2009)),
        E("3.8 Turbo 500", 3800, "petrol", 500, years=(2009, 2012)),
        E("3.8 Turbo 520", 3800, "petrol", 520, years=(2013, 2015)),
        E("3.8 Turbo 540", 3800, "petrol", 540, years=(2016, 2019)),
        E("3.8 Turbo 580", 3745, "petrol", 580, years=(2020, 2024)),
    )),
    P("Turbo S", "911 turbo s", "turbo s cabriolet", "turbo s exclusive", perf="super",
      gens=("993", "996", "997", "991", "992"), engines=(
          E("3.6 Turbo S 450 (993)", 3600, "petrol", 450, years=(1997, 1998)),
          E("3.6 Turbo S 450 (996)", 3600, "petrol", 450, years=(2004, 2005)),
          E("3.8 Turbo S 530", 3800, "petrol", 530, years=(2010, 2012)),
          E("3.8 Turbo S 560", 3800, "petrol", 560, years=(2013, 2015)),
          E("3.8 Turbo S 580", 3800, "petrol", 580, years=(2016, 2019)),
          E("3.8 Turbo S 650", 3745, "petrol", 650, years=(2020, 2024)),
          E("3.6 T-Hybrid Turbo S 711", 3591, "hybrid", 711, years=(2025, 2027)),
      )),
    P("GT3", "911 gt3", "gt3 touring", "gt3 clubsport", "gt3 pdk", perf="super", gens=("996", "997", "991", "992"),
      excludes=("gt3 rs", "gt3rs"), engines=(
          E("3.6 GT3 360", 3600, "petrol", 360, years=(1999, 2001)),
          E("3.6 GT3 381", 3600, "petrol", 381, years=(2003, 2005)),
          E("3.6 GT3 415", 3600, "petrol", 415, years=(2006, 2009)),
          E("3.8 GT3 435", 3800, "petrol", 435, years=(2009, 2012)),
          E("3.8 GT3 475", 3800, "petrol", 475, years=(2013, 2016)),
          E("4.0 GT3 500", 3996, "petrol", 500, years=(2017, 2019)),
          E("4.0 GT3 510", 3996, "petrol", 510, years=(2021, 2027)),
      )),
    P("GT3 RS", "gt3rs", "gt3 rs 4.0", "911 gt3 rs", "gt3 rs weissach", perf="super",
      gens=("996", "997", "991", "992"), engines=(
          E("3.6 GT3 RS 381", 3600, "petrol", 381, years=(2003, 2005)),
          E("3.6 GT3 RS 415", 3600, "petrol", 415, years=(2006, 2009)),
          E("3.8 GT3 RS 450", 3800, "petrol", 450, years=(2010, 2011)),
          E("4.0 GT3 RS 500", 3996, "petrol", 500, years=(2011, 2019)),
          E("4.0 GT3 RS 520", 3996, "petrol", 520, years=(2018, 2019)),
          E("4.0 GT3 RS 525", 3996, "petrol", 525, years=(2022, 2027)),
      )),
    P("GT2", "911 gt2", perf="super", gens=("993", "996", "997"), excludes=("gt2 rs", "gt2rs"), engines=(
        E("3.6 GT2 430", 3600, "petrol", 430, years=(1995, 1998)),
        E("3.6 GT2 462", 3600, "petrol", 462, years=(2001, 2003)),
        E("3.6 GT2 483", 3600, "petrol", 483, years=(2004, 2005)),
        E("3.6 GT2 530", 3600, "petrol", 530, years=(2007, 2009)),
    )),
    P("GT2 RS", "gt2rs", "911 gt2 rs", perf="super", gens=("997", "991"), engines=(
        E("3.6 GT2 RS 620", 3600, "petrol", 620, years=(2010, 2011)),
        E("3.8 GT2 RS 700", 3800, "petrol", 700, years=(2017, 2019)),
    )),
    P("Sport Classic", "sport classic", perf="super", gens=("997", "992"), engines=(
        E("3.8 Sport Classic 408", 3800, "petrol", 408, years=(2010, 2010)),
        E("3.8 Sport Classic 550", 3745, "petrol", 550, years=(2022, 2023)),
    )),
    P("Speedster", "911 speedster", perf="super", gens=("997", "991"), engines=(
        E("3.8 Speedster 408", 3800, "petrol", 408, years=(2010, 2011)),
        E("4.0 Speedster 510", 3996, "petrol", 510, years=(2019, 2020)),
    )),
    P("R", "911 r", perf="super", name_alias=False, gens=("991",), engines=(E("4.0 911 R 500", 3996, "petrol", 500),)),
    P("S/T", "911 s/t", "911 st", perf="super", gens=("992",), engines=(E("4.0 S/T 525", 3996, "petrol", 525),)),
    P("Dakar", "911 dakar", perf="super", gens=("992",), engines=(E("3.0 Dakar 480", 2981, "petrol", 480),)),
), body=("coupe", "convertible"), segment="sports", excludes=("carrera gt",))

BOXSTER = M("Boxster", "718 boxster", "boxster s", "boxster spyder", gens=(
    G("986", "986", (1996, 2004), "986", "type 986", fl=2003),
    G("987", "987", (2004, 2012), "987", "987.1", "987.2", "987 1", "987 2", "type 987", fl=2009),
    G("981", "981", (2012, 2016), "981", "type 981"),
    G("718", "718", (2016, 2025), "718", "982", "type 982"),
), trims=(
    T("Black Edition", tier=4, excludes=("boxster s", "gts", "spyder")),
    T("Style Edition", tier=3), T("RS 60 Spyder", "rs60", "rs 60", tier=4, perf="warm"),
    P("S", "boxster s", "3.2 s", "3.4 s", "2.5 s", name_alias=False,
      excludes=("gts", "spyder", "s line", "rs 60"), engines=(
          E("3.2 Boxster S 252", 3179, "petrol", 252, years=(1999, 2002)),
          E("3.2 Boxster S 260", 3179, "petrol", 260, years=(2002, 2004)),
          E("3.2 Boxster S 280", 3179, "petrol", 280, years=(2005, 2006)),
          E("3.4 Boxster S 295", 3387, "petrol", 295, years=(2007, 2008)),
          E("3.4 Boxster S 310", 3436, "petrol", 310, years=(2009, 2012)),
          E("3.4 Boxster S 315", 3436, "petrol", 315, years=(2012, 2016)),
          E("2.5 Boxster S 350", 2497, "petrol", 350, years=(2016, 2025)),
      )),
    P("GTS", "boxster gts", "718 gts", "gts 4.0", gens=("981", "718"), engines=(
        E("3.4 Boxster GTS 330", 3436, "petrol", 330, years=(2014, 2016)),
        E("2.5 Boxster GTS 365", 2497, "petrol", 365, years=(2018, 2019)),
        E("4.0 Boxster GTS 400", 3995, "petrol", 400, years=(2020, 2025)),
    )),
    P("Spyder", "boxster spyder", perf="super", gens=("987", "981", "718"), excludes=("spyder rs", "rs 60"), engines=(
        E("3.4 Spyder 320", 3436, "petrol", 320, years=(2010, 2012)),
        E("3.8 Spyder 375", 3800, "petrol", 375, years=(2015, 2016)),
        E("4.0 Spyder 420", 3995, "petrol", 420, years=(2019, 2025)),
    )),
    P("Spyder RS", "boxster spyder rs", "718 spyder rs", perf="super", gens=("718",),
      engines=(E("4.0 Spyder RS 500", 3996, "petrol", 500),)),
    T("T", "718 t", "boxster t", tier=3, name_alias=False, gens=("718",)),
), body=("convertible",), segment="sports")

CAYMAN = M("Cayman", "718 cayman", "cayman s", "cayman gt4", gens=(
    G("987", "987c", (2005, 2013), "987", "987c", "987.1", "987.2", "type 987", fl=2009),
    G("981", "981c", (2013, 2016), "981", "981c", "type 981"),
    G("718", "718", (2016, 2025), "718", "982", "982c", "type 982"),
), trims=(
    T("Black Edition", tier=4, excludes=("cayman s", "gts", "gt4")), T("Style Edition", tier=3),
    T("T", "718 t", "cayman t", tier=3, name_alias=False, gens=("718",)),
    P("S", "cayman s", "3.4 s", "2.5 s", name_alias=False, excludes=("gts", "gt4", "cayman r"), engines=(
        E("3.4 Cayman S 295", 3387, "petrol", 295, years=(2005, 2008)),
        E("3.4 Cayman S 320", 3436, "petrol", 320, years=(2009, 2013)),
        E("3.4 Cayman S 325", 3436, "petrol", 325, years=(2013, 2016)),
        E("2.5 Cayman S 350", 2497, "petrol", 350, years=(2016, 2025)),
    )),
    P("R", "cayman r", perf="hot", name_alias=False, gens=("987",), engines=(E("3.4 Cayman R 330", 3436, "petrol", 330),)),
    P("GTS", "cayman gts", "718 gts", "gts 4.0", gens=("981", "718"), engines=(
        E("3.4 Cayman GTS 340", 3436, "petrol", 340, years=(2014, 2016)),
        E("2.5 Cayman GTS 365", 2497, "petrol", 365, years=(2018, 2019)),
        E("4.0 Cayman GTS 400", 3995, "petrol", 400, years=(2020, 2025)),
    )),
    P("GT4", "cayman gt4", "718 gt4", perf="super", gens=("981", "718"), excludes=("gt4 rs",), engines=(
        E("3.8 GT4 385", 3800, "petrol", 385, years=(2015, 2016)),
        E("4.0 GT4 420", 3995, "petrol", 420, years=(2019, 2025)),
    )),
    P("GT4 RS", "cayman gt4 rs", "718 gt4 rs", "gt4rs", perf="super", gens=("718",),
      engines=(E("4.0 GT4 RS 500", 3996, "petrol", 500),)),
), body=("coupe",), segment="sports")

CAYENNE = M("Cayenne", "cayenne coupe", gens=(
    G("955", "955/957", (2002, 2010), "955", "957", "9pa", "e1", "mk1", fl=2007),
    G("92a", "92A (958)", (2010, 2017), "92a", "958", "e2", "mk2", fl=2014),
    G("9y0", "9Y0", (2017, 2027), "9y0", "9ya", "e3", "mk3", fl=2023),
), trims=(
    T("Diesel", "cayenne diesel", "v6 diesel", tier=2, excludes=("s diesel",)),
    T("Platinum Edition", "platinum", tier=3), T("E-Hybrid", "e hybrid", "ehybrid", tier=3,
                                                  excludes=("s e-hybrid", "turbo e-hybrid", "turbo s e-hybrid")),
    T("Tiptronic S", "tiptronic", tier=2, name_alias=False),
    P("S", "cayenne s", name_alias=False, perf="warm",
      excludes=("gts", "turbo", "s diesel", "s e-hybrid", "s hybrid", "tiptronic s"), engines=(
          E("4.5 V8 S 340", 4511, "petrol", 340, years=(2002, 2007)),
          E("4.8 V8 S 385", 4806, "petrol", 385, years=(2007, 2010)),
          E("4.8 V8 S 400", 4806, "petrol", 400, years=(2010, 2014)),
          E("3.6 V6 S 420", 3604, "petrol", 420, years=(2014, 2017)),
          E("2.9 V6 S 440", 2894, "petrol", 440, years=(2017, 2023)),
          E("2.9 V6 S 474", 2894, "petrol", 474, years=(2023, 2027)),
      )),
    P("S Diesel", "cayenne s diesel", perf="warm", gens=("92a",), engines=(E("4.2 V8 S Diesel", 4134, "diesel", 382),)),
    P("S E-Hybrid", "s e hybrid", "s hybrid", "s ehybrid", perf="warm", gens=("92a", "9y0"), engines=(
        E("3.0 S Hybrid 380", 2995, "hybrid", 380, years=(2010, 2014)),
        E("3.0 S E-Hybrid 416", 2995, "plugin-hybrid", 416, years=(2014, 2017)),
        E("3.0 S E-Hybrid 519", 2995, "plugin-hybrid", 519, years=(2023, 2027)),
    )),
    P("GTS", "cayenne gts", gens=("955", "92a", "9y0"), engines=(
        E("4.8 V8 GTS 405", 4806, "petrol", 405, years=(2008, 2010)),
        E("4.8 V8 GTS 420", 4806, "petrol", 420, years=(2012, 2014)),
        E("3.6 V6 GTS 440", 3604, "petrol", 440, years=(2015, 2017)),
        E("4.0 V8 GTS 460", 3996, "petrol", 460, years=(2020, 2023)),
        E("4.0 V8 GTS 500", 3996, "petrol", 500, years=(2024, 2027)),
    )),
    P("Turbo", "cayenne turbo", perf="super", excludes=("turbo s", "turbo gt", "turbo e-hybrid"), engines=(
        E("4.5 V8 Turbo 450", 4511, "petrol", 450, years=(2002, 2007)),
        E("4.8 V8 Turbo 500", 4806, "petrol", 500, years=(2007, 2014)),
        E("4.8 V8 Turbo 520", 4806, "petrol", 520, years=(2014, 2017)),
        E("4.0 V8 Turbo 550", 3996, "petrol", 550, years=(2017, 2023)),
    )),
    P("Turbo S", "cayenne turbo s", perf="super", gens=("955", "92a"), excludes=("turbo s e-hybrid",), engines=(
        E("4.5 V8 Turbo S 521", 4511, "petrol", 521, years=(2006, 2007)),
        E("4.8 V8 Turbo S 550", 4806, "petrol", 550, years=(2008, 2014)),
        E("4.8 V8 Turbo S 570", 4806, "petrol", 570, years=(2015, 2017)),
    )),
    P("Turbo E-Hybrid", "turbo e hybrid", "turbo s e-hybrid", "turbo s e hybrid", "turbo ehybrid",
      perf="super", gens=("9y0",), engines=(
          E("4.0 V8 Turbo S E-Hybrid 680", 3996, "plugin-hybrid", 680, years=(2019, 2023)),
          E("4.0 V8 Turbo E-Hybrid 739", 3996, "plugin-hybrid", 739, years=(2023, 2027)),
      )),
    P("Turbo GT", "cayenne turbo gt", perf="super", gens=("9y0",), engines=(E("4.0 V8 Turbo GT 640", 3996, "petrol", 640),)),
), body=("suv",), segment="suv")

MACAN = M("Macan", "macan electric", gens=(
    G("95b", "95B", (2014, 2024), "95b", "mk1", fl=2019),
    G("electric", "Electric", (2024, 2027), "macan electric", "macan ev", "ppe", "mk2"),
), trims=(
    T("Base", "macan 2.0", tier=2, name_alias=False), T("T", "macan t", tier=3, name_alias=False),
    T("4", "macan 4", tier=3, name_alias=False, gens=("electric",), excludes=("4s",)),
    P("S", "macan s", name_alias=False, perf="warm", excludes=("gts", "turbo", "s diesel", "4s"), engines=(
        E("3.0 V6 S 340", 2997, "petrol", 340, years=(2014, 2018)),
        E("3.0 V6 S 354", 2995, "petrol", 354, years=(2019, 2021)),
        E("2.9 V6 S 380", 2894, "petrol", 380, years=(2022, 2024)),
    )),
    P("S Diesel", "macan s diesel", "s diesel", perf="warm", gens=("95b",),
      engines=(E("3.0 V6 S Diesel 258", 2967, "diesel", 258),)),
    P("4S", "macan 4s", perf="warm", gens=("electric",), engines=(E("4S 516", None, "electric", 516),)),
    P("GTS", "macan gts", gens=("95b", "electric"), engines=(
        E("3.0 V6 GTS 360", 2997, "petrol", 360, years=(2016, 2019)),
        E("2.9 V6 GTS 380", 2894, "petrol", 380, years=(2020, 2021)),
        E("2.9 V6 GTS 440", 2894, "petrol", 440, years=(2022, 2024)),
        E("GTS Electric 571", None, "electric", 571, years=(2025, 2027)),
    )),
    P("Turbo", "macan turbo", perf="super", excludes=("turbo performance",), engines=(
        E("3.6 V6 Turbo 400", 3604, "petrol", 400, years=(2014, 2018)),
        E("2.9 V6 Turbo 440", 2894, "petrol", 440, years=(2019, 2021)),
        E("Turbo Electric 639", None, "electric", 639, years=(2024, 2027)),
    )),
    P("Turbo Performance", "turbo performance pack", "macan turbo performance", perf="super", gens=("95b",),
      engines=(E("3.6 V6 Turbo Performance 440", 3604, "petrol", 440),)),
), body=("suv",), segment="suv")

PANAMERA = M("Panamera", "panamera sport turismo", gens=(
    G("970", "970", (2009, 2016), "970", "mk1", fl=2013),
    G("971", "971", (2016, 2023), "971", "mk2", fl=2020),
    G("976", "976", (2024, 2027), "976", "mk3"),
), trims=(
    T("4", "panamera 4", tier=3, name_alias=False, excludes=("4s", "4 e-hybrid")),
    T("Diesel", "panamera diesel", tier=2, excludes=("4s diesel",)),
    T("E-Hybrid", "4 e-hybrid", "e hybrid", "ehybrid", "panamera hybrid", tier=3,
      excludes=("s e-hybrid", "4s e-hybrid", "turbo s e-hybrid", "turbo e-hybrid")),
    T("Platinum Edition", "platinum", tier=3), T("Edition", "panamera edition", tier=3, name_alias=False),
    P("S", "panamera s", name_alias=False, perf="warm", excludes=("gts", "turbo", "4s", "s e-hybrid"), engines=(
        E("4.8 V8 S 400", 4806, "petrol", 400, years=(2009, 2013)),
        E("3.0 V6 S 420", 2997, "petrol", 420, years=(2013, 2016)),
        E("2.9 V6 S 440", 2894, "petrol", 440, years=(2016, 2020)),
    )),
    P("4S", "panamera 4s", "4s sport turismo", perf="warm", excludes=("4s diesel", "4s e-hybrid"), engines=(
        E("4.8 V8 4S 400", 4806, "petrol", 400, years=(2009, 2013)),
        E("3.0 V6 4S 420", 2997, "petrol", 420, years=(2013, 2016)),
        E("2.9 V6 4S 440", 2894, "petrol", 440, years=(2016, 2023)),
    )),
    P("4S Diesel", "panamera 4s diesel", perf="warm", gens=("971",), engines=(E("4.0 V8 4S Diesel", 3956, "diesel", 422),)),
    P("S E-Hybrid", "s e hybrid", "4s e-hybrid", "4s e hybrid", "s hybrid", perf="warm", engines=(
        E("3.0 S Hybrid 380", 2995, "hybrid", 380, years=(2011, 2013)),
        E("3.0 S E-Hybrid 416", 2995, "plugin-hybrid", 416, years=(2013, 2016)),
        E("2.9 4S E-Hybrid 560", 2894, "plugin-hybrid", 560, years=(2020, 2027)),
    )),
    P("GTS", "panamera gts", engines=(
        E("4.8 V8 GTS 430", 4806, "petrol", 430, years=(2011, 2013)),
        E("4.8 V8 GTS 440", 4806, "petrol", 440, years=(2014, 2016)),
        E("4.0 V8 GTS 460", 3996, "petrol", 460, years=(2018, 2020)),
        E("4.0 V8 GTS 480", 3996, "petrol", 480, years=(2020, 2027)),
    )),
    P("Turbo", "panamera turbo", perf="super", excludes=("turbo s", "turbo e-hybrid"), engines=(
        E("4.8 V8 Turbo 500", 4806, "petrol", 500, years=(2009, 2013)),
        E("4.8 V8 Turbo 520", 4806, "petrol", 520, years=(2013, 2016)),
        E("4.0 V8 Turbo 550", 3996, "petrol", 550, years=(2016, 2020)),
    )),
    P("Turbo S", "panamera turbo s", perf="super", excludes=("turbo s e-hybrid", "turbo s e hybrid"), engines=(
        E("4.8 V8 Turbo S 550", 4806, "petrol", 550, years=(2011, 2013)),
        E("4.8 V8 Turbo S 570", 4806, "petrol", 570, years=(2013, 2016)),
        E("4.0 V8 Turbo S 630", 3996, "petrol", 630, years=(2020, 2023)),
    )),
    P("Turbo S E-Hybrid", "turbo s e hybrid", "turbo e-hybrid", "turbo e hybrid", "turbo s ehybrid",
      perf="super", gens=("971", "976"), engines=(
          E("4.0 V8 Turbo S E-Hybrid 680", 3996, "plugin-hybrid", 680, years=(2017, 2020)),
          E("4.0 V8 Turbo S E-Hybrid 700", 3996, "plugin-hybrid", 700, years=(2020, 2023)),
          E("4.0 V8 Turbo E-Hybrid 680", 3996, "plugin-hybrid", 680, years=(2024, 2027)),
          E("4.0 V8 Turbo S E-Hybrid 782", 3996, "plugin-hybrid", 782, years=(2024, 2027)),
      )),
), body=("hatchback", "estate"), segment="luxury")

TAYCAN = M("Taycan", "taycan cross turismo", "taycan sport turismo", gens=(
    G("j1", "J1", (2019, 2027), "j1", "y1a", "mk1", fl=2024),
), trims=(
    T("Base", "taycan rwd", "rwd", tier=2, name_alias=False),
    T("4", "taycan 4", "4 cross turismo", tier=3, name_alias=False, excludes=("4s",)),
    P("4S", "taycan 4s", "4s cross turismo", "4s sport turismo", perf="warm", engines=(
        E("4S 530", None, "electric", 530, years=(2019, 2024)), E("4S 571", None, "electric", 571, years=(2019, 2024)),
        E("4S 598", None, "electric", 598, years=(2024, 2027)),
    )),
    P("GTS", "taycan gts", engines=(E("GTS 598", None, "electric", 598, years=(2021, 2024)),
                                    E("GTS 700", None, "electric", 700, years=(2024, 2027)))),
    P("Turbo", "taycan turbo", "turbo cross turismo", perf="super", excludes=("turbo s", "turbo gt"), engines=(
        E("Turbo 680", None, "electric", 680, years=(2019, 2024)), E("Turbo 884", None, "electric", 884, years=(2024, 2027)),
    )),
    P("Turbo S", "taycan turbo s", perf="super", engines=(
        E("Turbo S 761", None, "electric", 761, years=(2019, 2024)),
        E("Turbo S 952", None, "electric", 952, years=(2024, 2027)),
    )),
    P("Turbo GT", "taycan turbo gt", perf="super", gens=("j1",), years=(2024, 2027),
      engines=(E("Turbo GT 1034", None, "electric", 1034),)),
), body=("saloon", "estate"), segment="luxury")

CARRERA_GT = M("Carrera GT", gens=(G("980", "980", (2004, 2006), "980"),), trims=(
    P("Carrera GT", "carrera gt", perf="super", engines=(E("5.7 V10", 5733, "petrol", 612),)),
), body=("convertible",), segment="sports", excludes=("911",))

SPYDER_918 = M("918 Spyder", "918", gens=(G("918", "918", (2014, 2015), "918"),), trims=(
    P("918 Spyder", "918", perf="super", engines=(E("4.6 V8 Hybrid", 4593, "plugin-hybrid", 887),)),
), body=("convertible",), segment="sports", slug="918-spyder")

PORSCHE = Make("Porsche", "porsche", aliases=("porsche", "porshe", "porche"), models=(
    PORSCHE_911, BOXSTER, CAYMAN, CAYENNE, MACAN, PANAMERA, TAYCAN, CARRERA_GT, SPYDER_918,
))

MAKES = [VOLKSWAGEN, AUDI, SEAT, CUPRA, SKODA, PORSCHE]
