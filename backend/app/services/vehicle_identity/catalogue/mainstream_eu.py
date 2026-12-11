"""
catalogue/mainstream_eu.py

UK catalogue data for the mainstream European makes: Ford, Vauxhall, Peugeot,
Citroen, DS, Renault, Dacia, Fiat, Abarth, Alfa Romeo, Jeep and Volvo.

Pure data (see ../schema.py for the shapes and naming conventions). Generations use
the UK naming (Fiesta Mk6 = 2002-08, Corsa D = 2006-14, Astra H = 2004-10), UK
first-registration years, and the chassis/platform codes that appear in eBay titles.
Performance derivatives (ST, RS, VXR, GSi, GTi, Renaultsport, Abarth, Quadrifoglio,
Polestar...) are perf_badge trims of their parent model with their engines;
badge-borrowing appearance trims (ST-Line, SRi, GS Line, GT Line, RS Line, R-Design,
Veloce...) are std trims listed so they are recognised before the badge they contain.

Choices worth knowing:
- Fiesta Mk7.5 (2013-17) is its own generation ("mk7-5"): UK titles say it and it
  prices apart from the 2008-13 car. Other facelifts are facelift_year with "mk2.5"
  style aliases on the generation.
- Ford ST-2 / ST-3 (and ST150 / ST170 / ST180 / ST225) are aliases of trim "st";
  the generation separates the cars. Special editions (Fiesta ST200, Focus RS500,
  Focus RS Heritage...) are their own perf trims.
- Astra GTC is its own model ("astra-gtc"); Sandero Stepway is its own model
  ("sandero-stepway"); Fiat Punto / Grande Punto / Punto Evo are generations of
  "punto". Abarth (from 2008) is its own make; Fiat models veto "abarth".
- Citroen DS3/DS4/DS5 (2010-15) are Citroen models; from 2015 they are DS models.
"""
from app.services.vehicle_identity.schema import Engine, Generation, Make, Model, Trim

_ROMAN = ("", "i", "ii", "iii", "iv", "v", "vi", "vii", "viii", "ix", "x")


def _mk(n: int, *extra: str) -> tuple[str, ...]:
    """Mark-number aliases: mk6, mk 6, mark 6, mkvi, mk vi (+ extra phrases)."""
    r = _ROMAN[n]
    return (f"mk{n}", f"mk {n}", f"mark {n}", f"mk{r}", f"mk {r}") + extra


def _slugify(text: str) -> str:
    out = []
    for ch in text.lower().replace("+", " plus"):
        out.append(ch if ch.isalnum() else "-")
    slug = "".join(out)
    while "--" in slug:
        slug = slug.replace("--", "-")
    return slug.strip("-")


def _e(label: str, cc: int | None, fuel: str, ps: int | None = None, *aliases: str,
       years: tuple[int, int] | None = None) -> Engine:
    return Engine(label, cc, fuel, ps, tuple(aliases), years)


def _g(slug: str, name: str, start: int, end: int, *aliases: str, fl: int | None = None,
       engines: tuple[Engine, ...] = ()) -> Generation:
    return Generation(slug, name, (start, end), tuple(aliases), fl, tuple(engines))


def _t(name: str, *aliases: str, slug: str | None = None, tier: int = 2, perf: str = "std",
       gens: tuple[str, ...] = (), excludes: tuple[str, ...] = (),
       years: tuple[int, int] | None = None, engines: tuple[Engine, ...] = ()) -> Trim:
    """A std (non perf-badge) trim. Default alias: the lowercased name."""
    return Trim(name, slug or _slugify(name), tuple(aliases) or (name.lower(),), tier, perf,
                False, years, tuple(gens), tuple(engines), tuple(excludes))


def _p(name: str, *aliases: str, slug: str | None = None, perf: str = "hot",
       gens: tuple[str, ...] = (), engines: tuple[Engine, ...] = (),
       excludes: tuple[str, ...] = (), years: tuple[int, int] | None = None) -> Trim:
    """A performance-badge trim (tier 5, never comparable with another trim)."""
    return Trim(name, slug or _slugify(name), tuple(aliases) or (name.lower(),), 5, perf,
                True, years, tuple(gens), tuple(engines), tuple(excludes))


def _m(name: str, slug: str, aliases: tuple[str, ...], gens: tuple[Generation, ...],
       trims: tuple[Trim, ...], bodies: tuple[str, ...], segment: str,
       excludes: tuple[str, ...] = ()) -> Model:
    return Model(name, slug, aliases, gens, trims, bodies, segment, excludes)


def _van(name: str, slug: str, aliases: tuple[str, ...], gens: tuple[Generation, ...],
         trims: tuple[Trim, ...] = (), excludes: tuple[str, ...] = ()) -> Model:
    return Model(name, slug, aliases, gens, trims, ("van",), "van", excludes)


# ---------------------------------------------------------------------------
# Ford
# ---------------------------------------------------------------------------

_ST_LINE_X = ("st-line x", "st line x", "stline x", "st-linex")
_ST_LINE_ALL = ("st-line", "st line", "stline", "st-line x", "st line x", "stline x",
                "st-line edition", "st line edition", "st-line vignale", "st line vignale")

_F_ENCORE = _t("Encore", tier=1)
_F_FINESSE = _t("Finesse", tier=1)
_F_CL = _t("CL", tier=1)
_F_LX = _t("LX", tier=2)
_F_GLX = _t("GLX", tier=3)
_F_GHIA = _t("Ghia", tier=3, excludes=("ghia x",))
_F_GHIA_X = _t("Ghia X", "ghia x", "ghiax", tier=3)
_F_STUDIO = _t("Studio", tier=1)
_F_STYLE = _t("Style", tier=1, excludes=("style climate",))
_F_STYLE_CLIMATE = _t("Style Climate", "style climate", tier=2)
_F_EDGE = _t("Edge", tier=2)
_F_FLAME = _t("Flame", tier=2)
_F_FREESTYLE = _t("Freestyle", tier=2)
_F_TREND = _t("Trend", tier=2)
_F_ZETEC = _t("Zetec", "zetec", tier=2, excludes=("zetec s", "zetec-s", "zetecs", "zetec climate"))
_F_ZETEC_CLIMATE = _t("Zetec Climate", "zetec climate", tier=2)
_F_ZETEC_S = _t("Zetec S", "zetec s", "zetec-s", "zetecs", "zetec s red edition",
                "zetec s black edition", "zetec s white edition", tier=3, perf="warm")
_F_ZETEC_EDITION = _t("Zetec Edition", "zetec edition", "zetec black edition",
                      "zetec red edition", "zetec white edition", tier=2)
_F_SPORT = _t("Sport", tier=3, excludes=("titanium x sport",))
_F_TITANIUM = _t("Titanium", "titanium", "titanium navigation", "titanium nav", tier=3,
                 excludes=("titanium x", "titanium edition", "titanium x sport"))
_F_TITANIUM_X = _t("Titanium X", "titanium x", "titaniumx", "titanium x navigation", tier=3,
                   excludes=("titanium x sport",))
_F_TITANIUM_X_SPORT = _t("Titanium X Sport", "titanium x sport", "titanium sport", tier=4)
_F_TITANIUM_EDITION = _t("Titanium Edition", "titanium edition", tier=3)
_F_ST_LINE = _t("ST-Line", "st-line", "st line", "stline", "st-line nav", "st line nav",
                "st-line edition", "st line edition", tier=4, excludes=_ST_LINE_X + ("st-line vignale",))
_F_ST_LINE_X = _t("ST-Line X", *_ST_LINE_X, tier=4)
_F_ST_LINE_VIGNALE = _t("ST-Line Vignale", "st-line vignale", "st line vignale", tier=4)
_F_VIGNALE = _t("Vignale", tier=3, excludes=("st-line vignale", "st line vignale"))
_F_ACTIVE = _t("Active", "active", "active x", "active 1", "active 2", "active edition", tier=3)
_F_ECONETIC = _t("Econetic", "econetic", "eco netic", tier=2)
_F_GRAPHITE = _t("Graphite", tier=4)
_F_LIMITED = _t("Limited", tier=3)
_F_TITANIUM_HYBRID = _t("Titanium First Edition", "first edition", tier=3)

_ST_EXCL = _ST_LINE_ALL + ("st-line vignale",)

# Fiesta engines
_FIESTA_MK4_E = (
    _e("1.25 Zetec-SE", 1242, "petrol", 75, "1.25 16v"), _e("1.4 Zetec-SE", 1388, "petrol", 90, "1.4 16v"),
    _e("1.3 Endura-E", 1299, "petrol", 60, "1.3 endura"), _e("1.6 Zetec-SE", 1596, "petrol", 103, "1.6 16v"),
    _e("1.8 D", 1753, "diesel", 60, "1.8d"), _e("1.8 TDDi", 1753, "diesel", 75, "tddi"),
)
_FIESTA_MK6_E = (
    _e("1.25 Duratec", 1242, "petrol", 75, "1.25"), _e("1.4 Duratec", 1388, "petrol", 80, "1.4"),
    _e("1.6 Duratec", 1596, "petrol", 100, "1.6 16v"), _e("1.4 TDCi", 1399, "diesel", 68, "1.4 tdci"),
    _e("1.6 TDCi", 1560, "diesel", 90, "1.6 tdci"),
)
_FIESTA_MK7_E = (
    _e("1.25 Duratec", 1242, "petrol", 82, "1.25"), _e("1.4 Duratec", 1388, "petrol", 96, "1.4"),
    _e("1.6 Ti-VCT", 1596, "petrol", 120, "1.6 ti-vct", "1.6 tivct"),
    _e("1.4 TDCi", 1399, "diesel", 70, "1.4 tdci"), _e("1.6 TDCi", 1560, "diesel", 95, "1.6 tdci"),
)
_FIESTA_MK75_E = (
    _e("1.0 EcoBoost 100", 999, "petrol", 100, "1.0 ecoboost", "1.0t", years=(2013, 2017)),
    _e("1.0 EcoBoost 125", 999, "petrol", 125, "ecoboost 125"),
    _e("1.0 EcoBoost 140", 999, "petrol", 140, "ecoboost 140"),
    _e("1.0 Ti-VCT", 998, "petrol", 80, "1.0 ti-vct"), _e("1.25 Duratec", 1242, "petrol", 82, "1.25"),
    _e("1.5 TDCi", 1499, "diesel", 95, "1.5 tdci"), _e("1.6 TDCi", 1560, "diesel", 95, "1.6 tdci"),
)
_FIESTA_MK8_E = (
    _e("1.1 Ti-VCT", 1084, "petrol", 85, "1.1", "1.1 ti-vct"),
    _e("1.0 EcoBoost 100", 999, "petrol", 100, "1.0 ecoboost", "1.0t"),
    _e("1.0 EcoBoost 125", 999, "petrol", 125, "ecoboost 125", "mhev 125"),
    _e("1.0 EcoBoost 140", 999, "petrol", 140, "ecoboost 140"),
    _e("1.0 EcoBoost mHEV 155", 999, "hybrid", 155, "mhev 155", "ecoboost hybrid"),
    _e("1.5 TDCi", 1499, "diesel", 85, "1.5 tdci"), _e("1.5 EcoBlue", 1499, "diesel", 120, "ecoblue"),
)

FIESTA = _m(
    "Fiesta", "fiesta", ("fiesta",),
    (
        _g("mk3", "Mk3", 1989, 1997, *_mk(3), engines=(
            _e("1.1", 1118, "petrol", 55), _e("1.3", 1297, "petrol", 60), _e("1.4 CVH", 1392, "petrol", 75),
            _e("1.8 D", 1753, "diesel", 60))),
        _g("mk4", "Mk4", 1995, 1999, *_mk(4), engines=_FIESTA_MK4_E),
        _g("mk5", "Mk5", 1999, 2002, *_mk(5), engines=_FIESTA_MK4_E),
        _g("mk6", "Mk6", 2002, 2008, *_mk(6), "mk6.5", "mk 6.5", fl=2005, engines=_FIESTA_MK6_E),
        _g("mk7", "Mk7", 2008, 2013, *_mk(7), "b299", engines=_FIESTA_MK7_E),
        _g("mk7-5", "Mk7.5", 2013, 2017, "mk7.5", "mk 7.5", "mk7-5", "mk 7 5", "mk7 facelift",
           "mk7 fl", engines=_FIESTA_MK75_E),
        _g("mk8", "Mk8", 2017, 2023, *_mk(8), "mk8.5", "mk 8.5", "b479", fl=2022, engines=_FIESTA_MK8_E),
    ),
    (
        _F_ENCORE, _F_FINESSE, _F_LX, _F_GHIA, _F_STUDIO, _F_STYLE, _F_STYLE_CLIMATE, _F_EDGE, _F_FLAME,
        _F_FREESTYLE, _F_ZETEC, _F_ZETEC_CLIMATE, _F_ZETEC_S, _F_ZETEC_EDITION, _F_TITANIUM, _F_TITANIUM_X,
        _F_ST_LINE, _F_ST_LINE_X, _F_ST_LINE_VIGNALE, _F_VIGNALE, _F_ACTIVE, _F_ECONETIC, _F_TREND,
        _t("Si", "si", tier=3, gens=("mk3",)), _F_GHIA_X,
        _t("Metal", tier=3, perf="warm", gens=("mk6",)),
        _p("XR2i", "xr2i", "xr2 i", "xr2", gens=("mk3",), engines=(
            _e("1.6 CVH EFi", 1596, "petrol", 110, "1.6i"), _e("1.8 Zeta 16v", 1796, "petrol", 130, "1.8 16v"))),
        _p("RS Turbo", "rs turbo", "rsturbo", gens=("mk3",), engines=(
            _e("1.6 CVH Turbo", 1596, "petrol", 133, "1.6 turbo"),)),
        _p("RS1800", "rs1800", "rs 1800", gens=("mk3",), engines=(
            _e("1.8 Zeta 16v RS", 1796, "petrol", 130, "zeta"),)),
        _p("ST", "st", "st-2", "st2", "st 2", "st-3", "st3", "st 3", "st-1", "st1", "st150", "st 150",
           "st180", "st 180", "st-180", "st mountune", "fiesta st", "st edition", "st 200ps",
           gens=("mk6", "mk7-5", "mk8"), excludes=_ST_EXCL + ("st200", "st 200", "st-200",
                                                               "performance edition"),
           engines=(
               _e("2.0 Duratec ST", 1999, "petrol", 150, "2.0 st", "st150", years=(2005, 2008)),
               _e("1.6 EcoBoost ST", 1596, "petrol", 182, "1.6 ecoboost", "st180", years=(2013, 2017)),
               _e("1.5 EcoBoost ST", 1497, "petrol", 200, "1.5 ecoboost", "1.5 st", years=(2018, 2023)))),
        _p("ST200", "st200", "st 200", "st-200", gens=("mk7-5",), engines=(
            _e("1.6 EcoBoost ST200", 1596, "petrol", 200, "200ps"),)),
        _p("ST Performance Edition", "st performance edition", "performance edition", gens=("mk8",),
           engines=(_e("1.5 EcoBoost ST", 1497, "petrol", 200, "1.5 ecoboost"),)),
    ),
    ("hatchback",), "supermini", excludes=("fiesta van", "fiestavan"),
)

FIESTA_VAN = _van("Fiesta Van", "fiesta-van", ("fiesta van", "fiestavan", "fiesta sport van"), (
    _g("mk6", "Mk6", 2002, 2008, *_mk(6)), _g("mk7", "Mk7", 2009, 2017, *_mk(7), "mk7.5"),
    _g("mk8", "Mk8", 2018, 2023, *_mk(8))),
    (_t("Base", "base", tier=1), _t("Trend", tier=2), _t("Sport Van", "sport van", "sport", tier=4)))

KA = _m(
    "Ka", "ka", ("ka",),
    (
        _g("mk1", "Mk1", 1996, 2008, *_mk(1), engines=(
            _e("1.3 Endura-E", 1299, "petrol", 60, "1.3", "duratec 1.3"), _e("1.6 Duratec SportKa", 1597, "petrol", 95, "1.6"))),
        _g("mk2", "Mk2", 2008, 2016, *_mk(2), engines=(
            _e("1.2 Duratec", 1242, "petrol", 69, "1.2"), _e("1.3 TDCi", 1248, "diesel", 75, "1.3 tdci"))),
    ),
    (
        _t("Ka", "base", tier=1, slug="base"), _t("Collection", tier=2), _t("Luxury", tier=3),
        _t("Style", tier=1, excludes=("style+", "style plus")), _t("Style+", "style+", "style plus", tier=2),
        _t("Studio", tier=1), _t("Edge", tier=2), _t("Zetec", tier=2, excludes=("zetec black",)),
        _t("Zetec Black", "zetec black", "black edition", tier=3), _t("Titanium", tier=3),
        _t("Grand Prix", "grand prix", tier=3), _t("Digital", tier=2), _t("Metal", tier=3),
        _t("SportKa", "sportka", "sport ka", "sportka se", tier=3, perf="warm", gens=("mk1",)),
    ),
    ("hatchback",), "city", excludes=("ka+", "ka plus", "kaplus", "ka-plus", "streetka", "street ka"),
)

KA_PLUS = _m(
    "Ka+", "ka-plus", ("ka+", "ka plus", "kaplus", "ka-plus"),
    (_g("mk3", "Mk3", 2016, 2020, *_mk(3), fl=2018, engines=(
        _e("1.2 Ti-VCT", 1198, "petrol", 85, "1.2"), _e("1.5 TDCi", 1499, "diesel", 95, "1.5 tdci"))),),
    (_t("Studio", tier=1), _t("Zetec", tier=2), _t("Active", tier=3), _t("Black Edition", tier=3),
     _t("White Edition", tier=3)),
    ("hatchback",), "city",
)

STREETKA = _m("StreetKa", "streetka", ("streetka", "street ka"),
              (_g("mk1", "Mk1", 2003, 2005, *_mk(1), engines=(_e("1.6 Duratec", 1597, "petrol", 95, "1.6"),)),),
              (_t("Luxury", tier=2), _t("Winter", tier=2), _t("Elegance", tier=3)), ("convertible",), "sports")

_FOCUS_MK1_E = (
    _e("1.4 Zetec-SE", 1388, "petrol", 75, "1.4"), _e("1.6 Zetec-SE", 1596, "petrol", 100, "1.6"),
    _e("1.8 Zetec-E", 1796, "petrol", 115, "1.8"), _e("2.0 Zetec-E", 1989, "petrol", 130, "2.0"),
    _e("1.8 TDDi", 1753, "diesel", 90, "tddi"), _e("1.8 TDCi", 1753, "diesel", 115, "1.8 tdci"),
)
_FOCUS_MK2_E = (
    _e("1.4 Duratec", 1388, "petrol", 80, "1.4"), _e("1.6 Duratec", 1596, "petrol", 100, "1.6"),
    _e("1.6 Ti-VCT", 1596, "petrol", 115, "ti-vct"), _e("1.8 Duratec", 1798, "petrol", 125, "1.8"),
    _e("2.0 Duratec", 1999, "petrol", 145, "2.0"), _e("1.6 TDCi", 1560, "diesel", 109, "1.6 tdci"),
    _e("1.8 TDCi", 1753, "diesel", 115, "1.8 tdci"), _e("2.0 TDCi", 1997, "diesel", 136, "2.0 tdci"),
)
_FOCUS_MK3_E = (
    _e("1.0 EcoBoost 100", 999, "petrol", 100, "1.0 ecoboost"), _e("1.0 EcoBoost 125", 999, "petrol", 125, "ecoboost 125"),
    _e("1.6 Ti-VCT", 1596, "petrol", 105, "1.6 ti-vct"), _e("1.6 EcoBoost", 1596, "petrol", 150, "1.6 ecoboost"),
    _e("1.5 EcoBoost", 1499, "petrol", 150, "1.5 ecoboost"), _e("1.5 EcoBoost 182", 1499, "petrol", 182),
    _e("1.6 TDCi", 1560, "diesel", 115, "1.6 tdci"), _e("1.5 TDCi", 1499, "diesel", 120, "1.5 tdci"),
    _e("2.0 TDCi", 1997, "diesel", 150, "2.0 tdci"), _e("Focus Electric", None, "electric", 145, "focus electric"),
)
_FOCUS_MK4_E = (
    _e("1.0 EcoBoost 100", 999, "petrol", 100, "1.0 ecoboost"), _e("1.0 EcoBoost 125", 999, "petrol", 125, "ecoboost 125"),
    _e("1.0 EcoBoost mHEV 155", 999, "hybrid", 155, "mhev", "ecoboost hybrid"),
    _e("1.5 EcoBoost", 1497, "petrol", 182, "1.5 ecoboost"), _e("1.5 EcoBlue", 1499, "diesel", 120, "1.5 ecoblue"),
    _e("2.0 EcoBlue", 1995, "diesel", 150, "2.0 ecoblue"),
)

FOCUS = _m(
    "Focus", "focus", ("focus",),
    (
        _g("mk1", "Mk1", 1998, 2005, *_mk(1), "mk1.5", "mk 1.5", fl=2001, engines=_FOCUS_MK1_E),
        _g("mk2", "Mk2", 2004, 2011, *_mk(2), "mk2.5", "mk 2.5", "mk2 facelift", "c307", fl=2008, engines=_FOCUS_MK2_E),
        _g("mk3", "Mk3", 2011, 2018, *_mk(3), "mk3.5", "mk 3.5", "mk3 facelift", "c346", fl=2014, engines=_FOCUS_MK3_E),
        _g("mk4", "Mk4", 2018, 2025, *_mk(4), "mk4.5", "mk 4.5", "c519", fl=2022, engines=_FOCUS_MK4_E),
    ),
    (
        _F_CL, _F_LX, _F_GHIA, _F_STUDIO, _F_STYLE, _F_EDGE, _F_FLAME, _F_FREESTYLE, _F_TREND, _F_SPORT,
        _F_ZETEC, _F_ZETEC_CLIMATE, _F_ZETEC_S, _F_ZETEC_EDITION, _F_TITANIUM, _F_TITANIUM_X,
        _F_TITANIUM_EDITION, _F_ST_LINE, _F_ST_LINE_X, _F_ST_LINE_VIGNALE, _F_VIGNALE, _F_ACTIVE,
        _F_ECONETIC, _t("Ghia X", "ghia x", tier=3),
        _t("Titanium X Sport", "titanium x sport", tier=4),
        _p("ST", "st", "st-2", "st2", "st 2", "st-3", "st3", "st 3", "st-1", "st1", "st170", "st 170",
           "st-170", "st225", "st 225", "st-225", "st250", "st 250", "st280", "st 280", "st mountune",
           "focus st", "st tdci", "st diesel", "st-x", "st x",
           gens=("mk1", "mk2", "mk3", "mk4"), excludes=_ST_EXCL + ("st edition",),
           engines=(
               _e("2.0 Duratec ST170", 1989, "petrol", 173, "st170", years=(2002, 2004)),
               _e("2.5 Duratec ST T5", 2522, "petrol", 225, "2.5 t5", "2.5t", "volvo t5", years=(2005, 2010)),
               _e("2.0 EcoBoost ST", 1999, "petrol", 250, "2.0 ecoboost", years=(2012, 2018)),
               _e("2.0 TDCi ST", 1997, "diesel", 185, "2.0 tdci", years=(2014, 2018)),
               _e("2.3 EcoBoost ST", 2261, "petrol", 280, "2.3 ecoboost", years=(2019, 2025)),
               _e("2.0 EcoBlue ST", 1995, "diesel", 190, "2.0 ecoblue", years=(2019, 2022)))),
        _p("ST Edition", "st edition", gens=("mk4",), engines=(
            _e("2.3 EcoBoost ST", 2261, "petrol", 280, "2.3 ecoboost"),)),
        _p("RS", "rs", "focus rs", "rs mk1", "rs mk2", "rs mk3", "rs 4x4", "rs awd",
           gens=("mk1", "mk2", "mk3"), perf="super",
           excludes=("rs500", "rs 500", "heritage", "rs red edition", "rs black edition"),
           engines=(
               _e("2.0 Duratec RS Turbo", 1988, "petrol", 215, "2.0 turbo", years=(2002, 2003)),
               _e("2.5 Duratec RS T5", 2522, "petrol", 305, "2.5 t5", "2.5t", years=(2009, 2011)),
               _e("2.3 EcoBoost RS", 2261, "petrol", 350, "2.3 ecoboost", years=(2016, 2018)))),
        _p("RS500", "rs500", "rs 500", "rs-500", gens=("mk2",), perf="super", engines=(
            _e("2.5 Duratec RS500", 2522, "petrol", 350, "350ps"),)),
        _p("RS Red / Black Edition", "rs red edition", "rs black edition", "rs red", "rs black",
           slug="rs-edition", gens=("mk3",), perf="super", engines=(
               _e("2.3 EcoBoost RS", 2261, "petrol", 350, "2.3 ecoboost"),)),
        _p("RS Heritage Edition", "rs heritage", "heritage edition", "heritage", slug="rs-heritage",
           gens=("mk3",), perf="super", engines=(_e("2.3 EcoBoost RS Mountune", 2261, "petrol", 375, "375ps"),)),
    ),
    ("hatchback", "estate", "saloon", "convertible"), "small-family",
    excludes=("c-max", "c max", "cmax", "focus c-max", "grand c-max", "focus van"),
)

MONDEO = _m(
    "Mondeo", "mondeo", ("mondeo",),
    (
        _g("mk1", "Mk1", 1993, 1996, *_mk(1), engines=(_e("2.5 V6 24v", 2544, "petrol", 170, "2.5 v6"),)),
        _g("mk2", "Mk2", 1996, 2000, *_mk(2), engines=(
            _e("1.8 Zetec", 1796, "petrol", 115, "1.8"), _e("2.0 Zetec", 1988, "petrol", 130, "2.0"),
            _e("2.5 Duratec V6", 2544, "petrol", 170, "2.5 v6"), _e("1.8 TD", 1753, "diesel", 90, "1.8 td"))),
        _g("mk3", "Mk3", 2000, 2007, *_mk(3), fl=2003, engines=(
            _e("1.8 Duratec", 1798, "petrol", 125, "1.8"), _e("2.0 Duratec", 1999, "petrol", 145, "2.0"),
            _e("2.5 V6", 2495, "petrol", 170, "2.5 v6"), _e("2.0 TDCi", 1998, "diesel", 130, "2.0 tdci"),
            _e("2.2 TDCi", 2198, "diesel", 155, "2.2 tdci"))),
        _g("mk4", "Mk4", 2007, 2014, *_mk(4), fl=2010, engines=(
            _e("1.6 EcoBoost", 1596, "petrol", 160, "1.6 ecoboost"), _e("2.0 EcoBoost", 1999, "petrol", 240, "2.0 ecoboost"),
            _e("2.0 Duratec", 1999, "petrol", 145, "2.0"), _e("2.3 Duratec", 2261, "petrol", 161, "2.3"),
            _e("2.5 Duratec T5", 2522, "petrol", 220, "2.5t"), _e("1.6 TDCi", 1560, "diesel", 115, "1.6 tdci"),
            _e("1.8 TDCi", 1753, "diesel", 125, "1.8 tdci"), _e("2.0 TDCi", 1997, "diesel", 140, "2.0 tdci"),
            _e("2.2 TDCi", 2179, "diesel", 200, "2.2 tdci"))),
        _g("mk5", "Mk5", 2015, 2022, *_mk(5), "cd391", fl=2019, engines=(
            _e("1.5 EcoBoost", 1498, "petrol", 160, "1.5 ecoboost"), _e("2.0 EcoBoost", 1999, "petrol", 240, "2.0 ecoboost"),
            _e("1.5 TDCi", 1499, "diesel", 120, "1.5 tdci"), _e("2.0 TDCi", 1997, "diesel", 150, "2.0 tdci"),
            _e("2.0 EcoBlue", 1995, "diesel", 190, "ecoblue"), _e("2.0 Hybrid", 1999, "hybrid", 187, "hybrid"))),
    ),
    (
        _F_LX, _F_GLX, _F_GHIA, _F_GHIA_X, _F_EDGE, _F_STYLE, _F_ZETEC, _F_ZETEC_S, _F_TITANIUM,
        _F_TITANIUM_X, _F_TITANIUM_X_SPORT, _F_TITANIUM_EDITION, _F_ST_LINE, _F_ST_LINE_X,
        _F_VIGNALE, _F_SPORT, _F_ECONETIC,
        _t("Verona", tier=2), _t("Aspen", tier=2), _t("Si", tier=3, gens=("mk1", "mk2")),
        _t("Executive", tier=3),
        _p("ST24", "st24", "st 24", gens=("mk2",), perf="warm", engines=(
            _e("2.5 Duratec V6 ST24", 2544, "petrol", 170, "2.5 v6"),)),
        _p("ST200", "st200", "st 200", gens=("mk2",), engines=(
            _e("2.5 Duratec V6 ST200", 2544, "petrol", 205, "2.5 v6"),)),
        _p("ST220", "st220", "st 220", "st-220", "mondeo st", "st", gens=("mk3",), engines=(
            _e("3.0 Duratec V6 ST220", 2967, "petrol", 226, "3.0 v6"),)),
        _p("ST TDCi", "st tdci", "st diesel", "st 2.2 tdci", slug="st-tdci", gens=("mk3",), perf="warm",
           engines=(_e("2.2 TDCi ST", 2198, "diesel", 155, "2.2 tdci"),)),
    ),
    ("saloon", "hatchback", "estate"), "family",
)

KUGA = _m(
    "Kuga", "kuga", ("kuga",),
    (
        _g("mk1", "Mk1", 2008, 2012, *_mk(1), engines=(
            _e("2.0 TDCi", 1997, "diesel", 136, "2.0 tdci"), _e("2.5 T5", 2522, "petrol", 200, "2.5t"))),
        _g("mk2", "Mk2", 2013, 2019, *_mk(2), "mk2.5", "mk 2.5", fl=2016, engines=(
            _e("1.5 EcoBoost", 1498, "petrol", 150, "1.5 ecoboost"), _e("1.6 EcoBoost", 1596, "petrol", 182, "1.6 ecoboost"),
            _e("2.0 TDCi", 1997, "diesel", 150, "2.0 tdci"), _e("1.5 TDCi", 1499, "diesel", 120, "1.5 tdci"))),
        _g("mk3", "Mk3", 2020, 2026, *_mk(3), fl=2024, engines=(
            _e("1.5 EcoBoost", 1497, "petrol", 150, "1.5 ecoboost"), _e("1.5 EcoBlue", 1499, "diesel", 120, "ecoblue"),
            _e("2.0 EcoBlue mHEV", 1995, "diesel", 150, "mhev"), _e("2.5 FHEV", 2488, "hybrid", 190, "hybrid", "fhev"),
            _e("2.5 PHEV", 2488, "plugin-hybrid", 225, "phev", "plug-in hybrid"))),
    ),
    (
        _F_ZETEC, _F_TITANIUM, _F_TITANIUM_X, _F_TITANIUM_X_SPORT, _F_TITANIUM_EDITION, _F_ST_LINE,
        _F_ST_LINE_X, _F_ST_LINE_VIGNALE, _F_VIGNALE, _F_GRAPHITE, _t("Titanium First Edition", "first edition", tier=3),
        _t("Active", tier=3), _t("Trend", tier=1),
    ),
    ("suv",), "suv",
)

PUMA = _m(
    "Puma", "puma", ("puma",),
    (
        _g("mk1", "Mk1 (coupe)", 1997, 2002, *_mk(1), "coupe", engines=(
            _e("1.4 Zetec-SE", 1388, "petrol", 90, "1.4"), _e("1.6 Zetec-SE", 1596, "petrol", 103, "1.6"),
            _e("1.7 Zetec-SE VCT", 1679, "petrol", 125, "1.7"))),
        _g("mk2", "Mk2 (crossover)", 2019, 2026, *_mk(2), "crossover", fl=2024, engines=(
            _e("1.0 EcoBoost", 999, "petrol", 125, "1.0 ecoboost"), _e("1.0 EcoBoost mHEV 125", 999, "hybrid", 125, "mhev"),
            _e("1.0 EcoBoost mHEV 155", 999, "hybrid", 155, "mhev 155"), _e("1.5 EcoBlue", 1499, "diesel", 120, "ecoblue"),
            _e("Gen-E", None, "electric", 168, "gen-e", "gen e", "electric"))),
    ),
    (
        _t("Puma", "1.7 puma", slug="base", tier=2, gens=("mk1",)), _F_TITANIUM, _F_ST_LINE, _F_ST_LINE_X,
        _F_ST_LINE_VIGNALE, _F_VIGNALE, _t("Titanium X", tier=3), _t("Thunder", tier=4), _t("Graphite", tier=4),
        _t("Active", tier=3),
        _p("Racing", "puma racing", "racing", gens=("mk1",), engines=(_e("1.7 Zetec-SE Racing", 1679, "petrol", 155),)),
        _p("ST", "st", "puma st", "st powershift", "st x", gens=("mk2",), excludes=_ST_EXCL, engines=(
            _e("1.5 EcoBoost ST", 1497, "petrol", 200, "1.5 ecoboost"), _e("1.0 EcoBoost ST Powershift", 999, "hybrid", 170, "1.0 st"))),
    ),
    ("coupe", "suv"), "suv",
)

ECOSPORT = _m(
    "EcoSport", "ecosport", ("ecosport", "eco sport"),
    (_g("mk2", "Mk2", 2014, 2022, *_mk(2), fl=2018, engines=(
        _e("1.0 EcoBoost", 999, "petrol", 125, "1.0 ecoboost"), _e("1.5 Ti-VCT", 1498, "petrol", 112, "1.5"),
        _e("1.5 TDCi", 1499, "diesel", 95, "1.5 tdci"), _e("1.5 EcoBlue", 1499, "diesel", 100, "ecoblue"))),),
    (_F_ZETEC, _F_TITANIUM, _F_ST_LINE, _t("Titanium S", "titanium s", tier=3), _t("Active", tier=3),
     _t("Titanium X", tier=3)),
    ("suv",), "suv",
)

_MPV_TRIMS = (_F_LX, _F_GHIA, _F_EDGE, _F_STYLE, _F_STUDIO, _F_ZETEC, _F_TITANIUM, _F_TITANIUM_X,
              _F_TITANIUM_X_SPORT, _F_ST_LINE, _F_VIGNALE)

S_MAX = _m(
    "S-Max", "s-max", ("s-max", "s max", "smax"),
    (_g("mk1", "Mk1", 2006, 2015, *_mk(1), fl=2010, engines=(
        _e("2.0 TDCi", 1997, "diesel", 140, "2.0 tdci"), _e("2.2 TDCi", 2179, "diesel", 200, "2.2 tdci"),
        _e("2.5 T5", 2522, "petrol", 220, "2.5t"), _e("2.0 EcoBoost", 1999, "petrol", 203, "2.0 ecoboost"))),
     _g("mk2", "Mk2", 2015, 2023, *_mk(2), fl=2019, engines=(
         _e("2.0 TDCi", 1997, "diesel", 150, "2.0 tdci"), _e("2.0 EcoBlue", 1995, "diesel", 190, "ecoblue"),
         _e("2.5 FHEV", 2488, "hybrid", 190, "hybrid")))),
    _MPV_TRIMS, ("mpv",), "mpv",
)

GALAXY = _m(
    "Galaxy", "galaxy", ("galaxy",),
    (_g("mk1", "Mk1", 1995, 2006, *_mk(1), fl=2000), _g("mk2", "Mk2", 2006, 2015, *_mk(2), fl=2010),
     _g("mk3", "Mk3", 2015, 2023, *_mk(3))),
    _MPV_TRIMS + (_t("Aspen", tier=2),), ("mpv",), "mpv",
)

C_MAX = _m(
    "C-Max", "c-max", ("c-max", "c max", "cmax", "focus c-max", "grand c-max", "grand c max", "grand cmax"),
    (_g("mk1", "Mk1", 2003, 2010, *_mk(1), fl=2007), _g("mk2", "Mk2", 2010, 2019, *_mk(2), fl=2015, engines=(
        _e("1.0 EcoBoost", 999, "petrol", 125, "1.0 ecoboost"), _e("1.6 TDCi", 1560, "diesel", 115, "1.6 tdci"),
        _e("1.5 TDCi", 1499, "diesel", 120, "1.5 tdci"), _e("2.0 TDCi", 1997, "diesel", 150, "2.0 tdci")))),
    _MPV_TRIMS + (_F_ZETEC_S,), ("mpv",), "mpv",
)

B_MAX = _m(
    "B-Max", "b-max", ("b-max", "b max", "bmax"),
    (_g("mk1", "Mk1", 2012, 2017, *_mk(1), engines=(
        _e("1.0 EcoBoost", 999, "petrol", 120, "1.0 ecoboost"), _e("1.4 Duratec", 1388, "petrol", 90, "1.4"),
        _e("1.6 TDCi", 1560, "diesel", 95, "1.6 tdci"))),),
    (_F_STUDIO, _F_STYLE, _F_ZETEC, _F_TITANIUM, _F_TITANIUM_X), ("mpv",), "mpv",
)

FUSION = _m(
    "Fusion", "fusion", ("fusion",),
    (_g("mk1", "Mk1", 2002, 2012, *_mk(1), fl=2005, engines=(
        _e("1.4 Duratec", 1388, "petrol", 80, "1.4"), _e("1.6 Duratec", 1596, "petrol", 100, "1.6"),
        _e("1.4 TDCi", 1399, "diesel", 68, "1.4 tdci"), _e("1.6 TDCi", 1560, "diesel", 90, "1.6 tdci"))),),
    (_t("Fusion 1", "fusion 1", tier=1), _t("Fusion 2", "fusion 2", tier=2), _t("Fusion 3", "fusion 3", tier=3),
     _t("Plus", "fusion+", "fusion plus", tier=2), _F_ZETEC, _F_GHIA, _F_STYLE, _F_STYLE_CLIMATE, _F_TITANIUM,
     _F_STUDIO, _t("Urban", tier=2)),
    ("mpv", "hatchback"), "supermini",
)

MUSTANG = _m(
    "Mustang", "mustang", ("mustang",),
    (
        _g("sn95", "SN95", 1994, 2004, "sn95", "new edge"),
        _g("s197", "S197", 2005, 2014, "s197"),
        _g("s550", "S550", 2015, 2023, "s550", "mk6", "mk 6", "6th gen", fl=2018),
        _g("s650", "S650", 2024, 2026, "s650", "mk7", "mk 7", "7th gen"),
    ),
    (
        _t("EcoBoost", "ecoboost", "2.3 ecoboost", tier=3, perf="warm", engines=(
            _e("2.3 EcoBoost", 2261, "petrol", 317, "2.3"),)),
        _t("Premium", tier=3),
        _p("GT", "gt", "5.0 gt", "5.0 v8 gt", "v8 gt", "gt fastback",
           excludes=("gt350", "gt 350", "gt500", "gt 500", "bullitt", "mach 1", "mach-e", "mach e", "dark horse"),
           engines=(
               _e("4.6 V8", 4601, "petrol", 304, "4.6 v8", years=(2005, 2010)),
               _e("5.0 V8 Coyote", 4951, "petrol", 421, "5.0 v8", "coyote", years=(2011, 2023)),
               _e("5.0 V8 Coyote Gen4", 4951, "petrol", 446, "5.0 v8", years=(2024, 2026)))),
        _p("Bullitt", "bullitt", gens=("s550",), engines=(_e("5.0 V8 Bullitt", 4951, "petrol", 460),)),
        _p("Mach 1", "mach 1", "mach1", "mach-1", gens=("s550",), engines=(_e("5.0 V8 Mach 1", 4951, "petrol", 460),)),
        _p("Dark Horse", "dark horse", gens=("s650",), perf="super", engines=(_e("5.0 V8 Dark Horse", 4951, "petrol", 454),)),
        _p("Shelby GT350", "gt350", "gt 350", "shelby gt350", gens=("s550",), perf="super", engines=(
            _e("5.2 V8 Voodoo", 5163, "petrol", 533),)),
        _p("Shelby GT500", "gt500", "gt 500", "shelby gt500", gens=("s197", "s550"), perf="super", engines=(
            _e("5.4 V8 Supercharged", 5408, "petrol", 558, years=(2007, 2014)), _e("5.2 V8 Predator", 5163, "petrol", 771, years=(2020, 2022)))),
    ),
    ("coupe", "convertible"), "sports", excludes=("mach-e", "mach e", "mache"),
)

MUSTANG_MACH_E = _m(
    "Mustang Mach-E", "mustang-mach-e", ("mach-e", "mach e", "mache", "mustang mach-e"),
    (_g("mk1", "Mk1", 2021, 2026, *_mk(1), engines=(
        _e("Standard Range RWD", None, "electric", 269, "standard range"), _e("Extended Range RWD", None, "electric", 294, "extended range"),
        _e("Extended Range AWD", None, "electric", 351, "awd"))),),
    (_t("Standard Range", "standard range", tier=2), _t("Extended Range", "extended range", tier=3),
     _t("Premium", tier=3), _t("Select", tier=2), _t("First Edition", tier=3),
     _p("GT", "gt", "mach-e gt", engines=(_e("GT AWD", None, "electric", 487, "gt awd"),)),
     _p("Rally", "rally", engines=(_e("Rally AWD", None, "electric", 487),))),
    ("suv",), "suv",
)

_TRANSIT_TRIMS = (
    _t("Base", "base", tier=1), _t("Leader", tier=1), _t("Trend", tier=2), _t("Limited", tier=3),
    _t("Sport", tier=4), _t("Trail", tier=4), _t("Wildtrak", tier=4), _t("Active", tier=3),
    _t("MS-RT", "ms-rt", "msrt", "ms rt", tier=4), _t("Double Cab", "double cab", "dcab", "dciv", tier=2),
    _t("Titanium", tier=3),
)

TRANSIT = _van(
    "Transit", "transit", ("transit",),
    (_g("mk5", "Mk5", 1994, 2000, *_mk(5), "smiley"), _g("mk6", "Mk6", 2000, 2006, *_mk(6)),
     _g("mk7", "Mk7", 2006, 2014, *_mk(7), fl=2011), _g("mk8", "Mk8", 2014, 2026, *_mk(8), fl=2019)),
    _TRANSIT_TRIMS,
    excludes=("transit custom", "transit connect", "transit courier", "tourneo", "e-transit custom"),
)

TRANSIT_CUSTOM = _van(
    "Transit Custom", "transit-custom", ("transit custom", "transitcustom"),
    (_g("mk1", "Mk1", 2012, 2023, *_mk(1), fl=2018), _g("mk2", "Mk2", 2023, 2026, *_mk(2))),
    _TRANSIT_TRIMS, excludes=("tourneo custom",),
)

TRANSIT_CONNECT = _van(
    "Transit Connect", "transit-connect", ("transit connect", "transitconnect"),
    (_g("mk1", "Mk1", 2002, 2013, *_mk(1)), _g("mk2", "Mk2", 2013, 2022, *_mk(2)), _g("mk3", "Mk3", 2022, 2026, *_mk(3))),
    _TRANSIT_TRIMS, excludes=("tourneo connect",),
)

TRANSIT_COURIER = _van(
    "Transit Courier", "transit-courier", ("transit courier",),
    (_g("mk1", "Mk1", 2014, 2023, *_mk(1)), _g("mk2", "Mk2", 2024, 2026, *_mk(2))),
    _TRANSIT_TRIMS, excludes=("tourneo courier",),
)

TOURNEO_CUSTOM = _m("Tourneo Custom", "tourneo-custom", ("tourneo custom",),
                    (_g("mk1", "Mk1", 2013, 2023, *_mk(1), fl=2018), _g("mk2", "Mk2", 2023, 2026, *_mk(2))),
                    (_t("Zetec", tier=2), _F_TITANIUM, _t("Titanium X", tier=3), _F_ACTIVE, _t("Sport", tier=4),
                     _t("Limited", tier=3)), ("mpv",), "mpv")
TOURNEO_CONNECT = _m("Tourneo Connect", "tourneo-connect", ("tourneo connect", "grand tourneo connect"),
                     (_g("mk1", "Mk1", 2002, 2013, *_mk(1)), _g("mk2", "Mk2", 2014, 2022, *_mk(2)),
                      _g("mk3", "Mk3", 2022, 2026, *_mk(3))),
                     (_F_ZETEC, _F_TITANIUM, _F_ACTIVE, _t("Trend", tier=2)), ("mpv",), "mpv")
TOURNEO_COURIER = _m("Tourneo Courier", "tourneo-courier", ("tourneo courier",),
                     (_g("mk1", "Mk1", 2014, 2023, *_mk(1)), _g("mk2", "Mk2", 2024, 2026, *_mk(2))),
                     (_F_ZETEC, _F_TITANIUM, _F_ACTIVE, _t("Trend", tier=2)), ("mpv",), "mpv")

RANGER = _m(
    "Ranger", "ranger", ("ranger",),
    (
        _g("mk1", "Mk1", 1999, 2006, *_mk(1), engines=(_e("2.5 TD", 2499, "diesel", 109, "2.5 td"),)),
        _g("mk2", "Mk2", 2006, 2011, *_mk(2), "pj", "pk", engines=(
            _e("2.5 TDCi", 2499, "diesel", 143, "2.5 tdci"), _e("3.0 TDCi", 2953, "diesel", 156, "3.0 tdci"))),
        _g("t6", "T6", 2011, 2022, "t6", "mk3", "mk 3", "px", "px2", "px3", "mk3.5", fl=2016, engines=(
            _e("2.2 TDCi", 2198, "diesel", 160, "2.2 tdci"), _e("3.2 TDCi", 3198, "diesel", 200, "3.2 tdci"),
            _e("2.0 EcoBlue", 1996, "diesel", 213, "2.0 ecoblue", "bi-turbo", "biturbo"))),
        _g("mk4", "Mk4 (P703)", 2023, 2026, "mk4", "mk 4", "p703", "next gen", engines=(
            _e("2.0 EcoBlue", 1996, "diesel", 205, "2.0 ecoblue"), _e("3.0 V6 EcoBlue", 2993, "diesel", 240, "3.0 v6"),
            _e("2.3 PHEV", 2261, "plugin-hybrid", 281, "phev"))),
    ),
    (
        _t("XL", tier=1), _t("XLT", tier=2), _t("Limited", tier=3, excludes=("limited 2",)),
        _t("Limited 2", "limited 2", tier=3), _t("Wildtrak", "wildtrak", "wild trak", tier=4),
        _t("Thunder", tier=4), _t("Black Edition", tier=4), _t("Stormtrak", tier=4), _t("Platinum", tier=3),
        _t("Tremor", tier=4), _t("MS-RT", "ms-rt", "msrt", "ms rt", tier=4), _t("Regular Cab", "regular cab", tier=1),
        _t("Super Cab", "super cab", "supercab", tier=1),
        _p("Raptor", "raptor", gens=("t6", "mk4"), engines=(
            _e("2.0 EcoBlue Bi-Turbo", 1996, "diesel", 213, "2.0 ecoblue", years=(2019, 2022)),
            _e("3.0 V6 EcoBoost", 2956, "petrol", 292, "3.0 ecoboost", years=(2023, 2026)))),
    ),
    ("pickup",), "van",
)

ESCORT = _m(
    "Escort", "escort", ("escort",),
    (
        _g("mk3", "Mk3", 1985, 1986, *_mk(3)),
        _g("mk4", "Mk4", 1986, 1990, *_mk(4)),
        _g("mk5", "Mk5", 1990, 1992, *_mk(5)),
        _g("mk6", "Mk6", 1992, 1995, *_mk(6)),
        _g("mk7", "Mk7", 1995, 2000, *_mk(7), engines=(
            _e("1.3", 1299, "petrol", 60), _e("1.6 Zetec", 1597, "petrol", 90, "1.6"),
            _e("1.8 Zetec", 1796, "petrol", 115, "1.8"), _e("1.8 TD", 1753, "diesel", 90, "1.8 td"))),
    ),
    (
        _t("L", "escort l", tier=1), _t("GL", tier=2), _t("LX", tier=2), _t("Ghia", tier=3), _t("Finesse", tier=1),
        _t("Encore", tier=1), _t("Si", tier=3), _t("Cabriolet", "cabriolet", "cabrio", tier=3),
        _t("Mexico", tier=4), _t("Flight", tier=1), _t("Zetec", tier=2), _t("GTi", "gti", tier=3, perf="warm"),
        _p("XR3i", "xr3i", "xr3 i", "xr3", gens=("mk3", "mk4", "mk5"), engines=(
            _e("1.6 CVH EFi", 1596, "petrol", 105, "1.6i"), _e("1.8 Zetec XR3i", 1796, "petrol", 130, "1.8 16v"))),
        _p("RS Turbo", "rs turbo", "rsturbo", "rs turbo s1", "rs turbo s2", gens=("mk3", "mk4"), engines=(
            _e("1.6 CVH Turbo", 1596, "petrol", 132, "1.6 turbo"),)),
        _p("RS2000", "rs2000", "rs 2000", gens=("mk5", "mk6"), engines=(
            _e("2.0 DOHC 16v", 1998, "petrol", 150, "2.0 16v"),)),
        _p("RS Cosworth", "rs cosworth", "cosworth", "cossie", "escos", gens=("mk5", "mk6"), perf="super",
           engines=(_e("2.0 YB Cosworth Turbo", 1993, "petrol", 227, "yb", "2.0 turbo"),)),
    ),
    ("hatchback", "estate", "convertible", "van"), "small-family",
)

SIERRA = _m(
    "Sierra", "sierra", ("sierra", "sapphire"),
    (_g("mk1", "Mk1", 1985, 1987, *_mk(1)), _g("mk2", "Mk2", 1987, 1993, *_mk(2), "sapphire")),
    (
        _t("L", "sierra l", tier=1), _t("GL", tier=2), _t("LX", tier=2), _t("Ghia", tier=3),
        _t("Azura", tier=2),
        _p("XR4i", "xr4i", "xr4 i", gens=("mk1",), perf="warm", engines=(_e("2.8 V6", 2792, "petrol", 150),)),
        _p("XR4x4", "xr4x4", "xr 4x4", "xr4 x4", perf="warm", engines=(
            _e("2.8 V6", 2792, "petrol", 150, years=(1985, 1989)), _e("2.9 V6", 2933, "petrol", 150, years=(1989, 1993)))),
        _p("RS Cosworth", "rs cosworth", "cosworth", "cossie", "sapphire cosworth", "4x4 cosworth",
           perf="super", excludes=("rs500", "rs 500"), engines=(
               _e("2.0 YB Cosworth Turbo", 1993, "petrol", 204, "yb", "2.0 turbo"),
               _e("2.0 YB Cosworth 4x4", 1993, "petrol", 220, "4x4"))),
        _p("RS500 Cosworth", "rs500", "rs 500", gens=("mk1",), perf="super", engines=(
            _e("2.0 YB Cosworth RS500", 1993, "petrol", 224, "yb"),)),
    ),
    ("hatchback", "saloon", "estate"), "family",
)

COUGAR = _m("Cougar", "cougar", ("cougar",),
            (_g("mk1", "Mk1", 1998, 2002, *_mk(1), engines=(
                _e("2.0 Zetec", 1988, "petrol", 130, "2.0"), _e("2.5 V6", 2544, "petrol", 170, "2.5 v6"))),),
            (_t("Cougar", "cougar x", slug="base", tier=2), _t("Sport", tier=3)), ("coupe",), "sports")

CAPRI = _m("Capri", "capri", ("capri",),
           (_g("mk3", "Mk3", 1985, 1987, *_mk(3)),
            _g("ev", "Capri (electric)", 2024, 2026, "electric", "ev", engines=(
                _e("Extended Range RWD", None, "electric", 286, "extended range"), _e("Extended Range AWD", None, "electric", 340, "awd")))),
           (_t("Laser", tier=2), _t("Select", tier=2), _t("Premium", tier=3),
            _p("2.8 Injection", "2.8i", "2.8 injection", "280 brooklands", "brooklands", slug="2-8i", gens=("mk3",),
               engines=(_e("2.8 V6 Cologne", 2792, "petrol", 160, "2.8 v6"),))),
           ("coupe", "suv"), "sports")

EXPLORER = _m("Explorer", "explorer", ("explorer",),
              (_g("mk2", "Mk2", 1995, 2001, *_mk(2)), _g("ev", "Explorer (electric)", 2024, 2026, "electric", "ev")),
              (_t("XLT", tier=2), _t("Select", tier=2), _t("Premium", tier=3), _t("Limited", tier=3)),
              ("suv",), "suv")

EDGE = _m("Edge", "edge", ("edge",),
          (_g("mk2", "Mk2", 2016, 2019, *_mk(2), engines=(_e("2.0 TDCi", 1997, "diesel", 210, "2.0 tdci", "bi-turbo"),)),),
          (_t("Zetec", tier=2), _t("Titanium", tier=3), _F_ST_LINE, _t("Sport", tier=4), _t("Vignale", tier=3)),
          ("suv",), "suv")

SCORPIO = _m("Scorpio", "scorpio", ("scorpio", "granada"),
             (_g("mk1", "Mk1", 1985, 1994, *_mk(1)), _g("mk2", "Mk2", 1994, 1998, *_mk(2))),
             (_t("Ghia", tier=3), _t("Ultima", tier=3), _t("Executive", tier=3), _t("24v", "24v", "cosworth 24v", tier=3)),
             ("saloon", "estate"), "exec")

PROBE = _m("Probe", "probe", ("probe",), (_g("mk2", "Mk2", 1994, 1998, *_mk(2)),),
           (_t("16v", tier=2), _t("24v", "24v", "v6", tier=3, perf="warm")), ("coupe",), "sports")

FORD_GT = _m("GT", "gt", ("ford gt",),
             (_g("mk1", "GT (2005)", 2005, 2006, "2005"), _g("mk2", "GT (2017)", 2017, 2022, "2017")),
             (_p("GT", "ford gt", slug="gt", perf="super", engines=(
                 _e("5.4 V8 Supercharged", 5409, "petrol", 558, years=(2005, 2006)),
                 _e("3.5 V6 EcoBoost", 3497, "petrol", 656, years=(2017, 2022)))),),
             ("coupe",), "sports")

FORD = Make("Ford", "ford", ("ford", "ford uk"), (
    FIESTA, FIESTA_VAN, KA, KA_PLUS, STREETKA, FOCUS, MONDEO, KUGA, PUMA, ECOSPORT, S_MAX, GALAXY, C_MAX,
    B_MAX, FUSION, MUSTANG, MUSTANG_MACH_E, TRANSIT, TRANSIT_CUSTOM, TRANSIT_CONNECT, TRANSIT_COURIER,
    TOURNEO_CUSTOM, TOURNEO_CONNECT, TOURNEO_COURIER, RANGER, ESCORT, SIERRA, COUGAR, CAPRI, EXPLORER,
    EDGE, SCORPIO, PROBE, FORD_GT,
))


# ---------------------------------------------------------------------------
# Vauxhall
# ---------------------------------------------------------------------------

_VX_LINE = ("vx-line", "vx line", "vxline", "sri vx-line", "sri vx line", "sri vxline", "vx-line nav")
_GS_LINE = ("gs line", "gs-line", "gsline")

_V_MERIT = _t("Merit", tier=1)
_V_LS = _t("LS", tier=1)
_V_GLS = _t("GLS", tier=2)
_V_CD = _t("CD", tier=3)
_V_CDX = _t("CDX", tier=3)
_V_ENVOY = _t("Envoy", tier=1)
_V_CLUB = _t("Club", tier=2)
_V_LIFE = _t("Life", tier=1)
_V_BREEZE = _t("Breeze", tier=1)
_V_ENJOY = _t("Enjoy", tier=2)
_V_COMFORT = _t("Comfort", tier=2)
_V_ELEGANCE = _t("Elegance", tier=3)
_V_EXPRESSION = _t("Expression", tier=1)
_V_ACTIVE = _t("Active", tier=2)
_V_ENERGY = _t("Energy", tier=2)
_V_DESIGN = _t("Design", "design", "design nav", tier=2)
_V_EXCLUSIV = _t("Exclusiv", "exclusiv", "exclusive", tier=2)
_V_EXCITE = _t("Excite", tier=2)
_V_STING = _t("Sting", "sting", tier=2, excludes=("sting r",))
_V_STING_R = _t("Sting R", "sting r", "sting-r", tier=4)
_V_SXI = _t("SXi", "sxi", tier=3)
_V_SRI = _t("SRi", "sri", "sri nav", "sri turbo", tier=4, excludes=_VX_LINE)
_V_SRI_VX = _t("SRi VX-Line", *_VX_LINE, slug="sri-vx-line", tier=4)
_V_SPORT = _t("Sport", tier=3)
_V_SE = _t("SE", "se", "se nav", tier=3)
_V_ELITE = _t("Elite", "elite", "elite nav", tier=3)
_V_TECH_LINE = _t("Tech Line", "tech line", "techline", "tech line nav", tier=2)
_V_LIMITED = _t("Limited Edition", "limited edition", "ltd edition", tier=3)
_V_GRIFFIN = _t("Griffin", tier=2)
_V_ULTIMATE = _t("Ultimate", "ultimate", "ultimate nav", tier=3)
_V_GS_LINE = _t("GS Line", *_GS_LINE, tier=4)
_V_GS = _t("GS", "gs", tier=4, excludes=_GS_LINE + ("gsi",))
_V_BLACK = _t("Black Edition", "black edition", tier=4)
_V_RED = _t("Red Edition", "red edition", tier=4)
_V_BUSINESS = _t("Business Edition", "business edition", "business edition nav", tier=2)
_V_YES = _t("YES", "yes edition", "yes", tier=2)

CORSA = _m(
    "Corsa", "corsa", ("corsa",),
    (
        _g("b", "Corsa B", 1993, 2000, "corsa b", "corsa-b", *_mk(1), fl=1997, engines=(
            _e("1.0 12v", 973, "petrol", 54, "1.0"), _e("1.2", 1199, "petrol", 45, "1.2"), _e("1.4", 1389, "petrol", 60, "1.4"),
            _e("1.4 16v", 1389, "petrol", 90, "1.4 16v"), _e("1.5 TD", 1488, "diesel", 67, "1.5 td"),
            _e("1.7 D", 1686, "diesel", 60, "1.7d"))),
        _g("c", "Corsa C", 2000, 2006, "corsa c", "corsa-c", *_mk(2), fl=2003, engines=(
            _e("1.0 12v", 973, "petrol", 60, "1.0"), _e("1.2 16v", 1199, "petrol", 75, "1.2"),
            _e("1.4 16v", 1364, "petrol", 90, "1.4"), _e("1.8 16v", 1796, "petrol", 125, "1.8"),
            _e("1.3 CDTi", 1248, "diesel", 70, "1.3 cdti"), _e("1.7 Di/DTi", 1686, "diesel", 75, "1.7 dti"))),
        _g("d", "Corsa D", 2006, 2014, "corsa d", "corsa-d", *_mk(3), fl=2010, engines=(
            _e("1.0", 998, "petrol", 65, "1.0"), _e("1.2", 1229, "petrol", 85, "1.2"), _e("1.4", 1364, "petrol", 100, "1.4"),
            _e("1.4 Turbo", 1364, "petrol", 120, "1.4t", "1.4 turbo"), _e("1.6 Turbo", 1598, "petrol", 150, "1.6t"),
            _e("1.3 CDTi", 1248, "diesel", 95, "1.3 cdti"), _e("1.7 CDTi", 1686, "diesel", 130, "1.7 cdti"))),
        _g("e", "Corsa E", 2014, 2019, "corsa e", "corsa-e", *_mk(4), engines=(
            _e("1.2", 1229, "petrol", 70, "1.2"), _e("1.4", 1398, "petrol", 90, "1.4"),
            _e("1.4 Turbo", 1364, "petrol", 100, "1.4t", "1.4 turbo"), _e("1.0 Turbo", 999, "petrol", 115, "1.0t", "1.0 turbo"),
            _e("1.3 CDTi", 1248, "diesel", 95, "1.3 cdti"))),
        _g("f", "Corsa F", 2019, 2026, "corsa f", "corsa-f", *_mk(5), fl=2023, engines=(
            _e("1.2", 1199, "petrol", 75, "1.2"), _e("1.2 Turbo", 1199, "petrol", 100, "1.2t", "1.2 turbo"),
            _e("1.2 Turbo 130", 1199, "petrol", 130, "turbo 130"), _e("1.5 Turbo D", 1499, "diesel", 100, "1.5d", "1.5 turbo d"),
            _e("Corsa Electric", None, "electric", 136, "corsa-e electric", "corsa electric", "corsa e electric", "electric"))),
    ),
    (
        _V_MERIT, _V_LS, _V_GLS, _V_CLUB, _V_LIFE, _V_BREEZE, _V_ENVOY, _V_ELEGANCE, _V_COMFORT,
        _V_EXPRESSION, _V_ACTIVE, _V_ENERGY, _V_DESIGN, _V_EXCLUSIV, _V_EXCITE, _V_STING, _V_STING_R,
        _V_SXI, _V_SRI, _V_SRI_VX, _V_SE, _V_ELITE, _V_LIMITED, _V_GRIFFIN, _V_ULTIMATE, _V_GS_LINE, _V_GS,
        _V_BLACK, _V_RED, _V_YES, _t("Sport", tier=3), _t("Gypsy", tier=1), _t("Silverline", tier=2),
        _t("Edition", tier=2),
        _p("GSi", "gsi", "gsi 16v", gens=("b", "e"), excludes=_GS_LINE, engines=(
            _e("1.6 16v GSi", 1598, "petrol", 109, "1.6 16v", years=(1993, 1998)),
            _e("1.4 Turbo GSi", 1364, "petrol", 150, "1.4 turbo", years=(2018, 2019)))),
        _p("VXR", "vxr", "vxr performance pack", "vxr blue", "vxr arctic", gens=("d", "e"),
           excludes=("nurburgring", "clubsport"), engines=(
               _e("1.6 Turbo VXR", 1598, "petrol", 192, "1.6t", "1.6 turbo", years=(2007, 2014)),
               _e("1.6 Turbo VXR", 1598, "petrol", 205, "1.6t", "1.6 turbo", years=(2015, 2018)))),
        _p("VXR Nurburgring", "nurburgring", "nürburgring", "nurburgring edition", "vxr nurburgring",
           slug="nurburgring", gens=("d",), engines=(_e("1.6 Turbo VXR Nurburgring", 1598, "petrol", 205, "205ps"),)),
        _p("VXR Clubsport", "vxr clubsport", "clubsport", slug="vxr-clubsport", gens=("d",), engines=(
            _e("1.6 Turbo VXR Clubsport", 1598, "petrol", 205, "205ps"),)),
    ),
    ("hatchback",), "supermini",
    excludes=("corsa van", "corsavan", "combo"),
)

CORSA_VAN = _van("Corsa Van", "corsa-van", ("corsa van", "corsavan"),
                 (_g("c", "Corsa C", 2000, 2006, "corsa c"), _g("d", "Corsa D", 2007, 2014, "corsa d"),
                  _g("e", "Corsa E", 2015, 2019, "corsa e")),
                 (_t("Base", tier=1), _t("Sportive", tier=4), _t("Limited Edition", tier=3)))

_ASTRA_TRIMS = (
    _V_MERIT, _V_LS, _V_GLS, _V_CD, _V_ENVOY, _V_CLUB, _V_LIFE, _V_BREEZE, _V_ENJOY, _V_COMFORT,
    _V_ELEGANCE, _V_EXPRESSION, _V_ACTIVE, _V_ENERGY, _V_DESIGN, _V_EXCLUSIV, _V_EXCITE, _V_SXI, _V_SRI,
    _V_SRI_VX, _V_SPORT, _V_SE, _V_ELITE, _V_TECH_LINE, _V_LIMITED, _V_GRIFFIN, _V_ULTIMATE, _V_GS_LINE,
    _V_GS, _V_BLACK, _V_BUSINESS, _t("Starlight", tier=1), _t("Arctic", tier=2), _t("Sportive", tier=3),
    _t("Twin Top", "twin top", "twintop", tier=3),
)
_ASTRA_VXR_E = (
    _e("2.0 Turbo VXR", 1998, "petrol", 240, "2.0t", "2.0 turbo", "z20leh", years=(2005, 2010)),
    _e("2.0 Turbo VXR", 1998, "petrol", 280, "2.0t", "2.0 turbo", "a20nft", years=(2012, 2018)),
)

ASTRA = _m(
    "Astra", "astra", ("astra",),
    (
        _g("f", "Astra F", 1991, 1998, "astra f", "astra-f", *_mk(3), fl=1994),
        _g("g", "Astra G", 1998, 2004, "astra g", "astra-g", *_mk(4), engines=(
            _e("1.4 16v", 1389, "petrol", 90, "1.4"), _e("1.6 16v", 1598, "petrol", 100, "1.6"),
            _e("1.8 16v", 1796, "petrol", 125, "1.8"), _e("2.0 16v", 1998, "petrol", 136, "2.0"),
            _e("2.0 Turbo", 1998, "petrol", 190, "2.0 turbo"), _e("1.7 DTi", 1686, "diesel", 75, "dti"),
            _e("2.0 DTi", 1995, "diesel", 100, "2.0 dti"))),
        _g("h", "Astra H", 2004, 2010, "astra h", "astra-h", *_mk(5), "a04", fl=2007, engines=(
            _e("1.4", 1364, "petrol", 90, "1.4"), _e("1.6", 1598, "petrol", 115, "1.6"), _e("1.8", 1796, "petrol", 140, "1.8"),
            _e("1.6 Turbo", 1598, "petrol", 180, "1.6t"), _e("1.3 CDTi", 1248, "diesel", 90, "1.3 cdti"),
            _e("1.7 CDTi", 1686, "diesel", 100, "1.7 cdti"), _e("1.9 CDTi", 1910, "diesel", 150, "1.9 cdti"))),
        _g("j", "Astra J", 2009, 2015, "astra j", "astra-j", *_mk(6), "p10", fl=2012, engines=(
            _e("1.4", 1398, "petrol", 100, "1.4"), _e("1.4 Turbo", 1364, "petrol", 140, "1.4t", "1.4 turbo"),
            _e("1.6", 1598, "petrol", 115, "1.6"), _e("1.6 Turbo", 1598, "petrol", 180, "1.6t"),
            _e("1.7 CDTi", 1686, "diesel", 125, "1.7 cdti"), _e("2.0 CDTi", 1956, "diesel", 165, "2.0 cdti"),
            _e("1.6 CDTi", 1598, "diesel", 136, "1.6 cdti"))),
        _g("k", "Astra K", 2015, 2021, "astra k", "astra-k", *_mk(7), fl=2019, engines=(
            _e("1.0 Turbo", 999, "petrol", 105, "1.0t"), _e("1.4 Turbo", 1399, "petrol", 150, "1.4t", "1.4 turbo"),
            _e("1.6 Turbo", 1598, "petrol", 200, "1.6t"), _e("1.2 Turbo", 1199, "petrol", 130, "1.2t"),
            _e("1.6 CDTi", 1598, "diesel", 136, "1.6 cdti"), _e("1.5 Turbo D", 1496, "diesel", 122, "1.5d"))),
        _g("l", "Astra L", 2021, 2026, "astra l", "astra-l", *_mk(8), engines=(
            _e("1.2 Turbo", 1199, "petrol", 130, "1.2t"), _e("1.5 Turbo D", 1499, "diesel", 130, "1.5d"),
            _e("1.6 Hybrid", 1598, "plugin-hybrid", 180, "hybrid", "phev"),
            _e("Astra Electric", None, "electric", 156, "astra electric", "electric"))),
    ),
    _ASTRA_TRIMS + (
        _p("GSi", "gsi", "gsi 16v", gens=("f",), excludes=_GS_LINE, engines=(
            _e("2.0 16v GSi", 1998, "petrol", 150, "c20xe", "2.0 16v"),)),
        _p("Coupe Turbo", "coupe turbo", "astra turbo", "2.0 turbo coupe", gens=("g",), engines=(
            _e("2.0 Turbo", 1998, "petrol", 190, "2.0 turbo", "z20let"),)),
        _p("VXR", "vxr", "vxr arctic", "vxr nurburgring", gens=("h", "j"), engines=_ASTRA_VXR_E),
    ),
    ("hatchback", "estate", "saloon", "convertible", "coupe"), "small-family",
    excludes=("astra van", "astravan", "gtc", "astra gtc", "astra-gtc", "sportive van"),
)

ASTRA_GTC = _m(
    "Astra GTC", "astra-gtc", ("astra gtc", "astra-gtc", "gtc"),
    (_g("h", "Astra H Sport Hatch", 2005, 2010, "astra h", "sport hatch", "sporthatch", *_mk(5)),
     _g("j", "Astra J GTC", 2011, 2018, "astra j", *_mk(6))),
    (_V_DESIGN, _V_SPORT, _V_SRI, _V_SRI_VX, _V_EXCLUSIV, _V_LIMITED, _V_ENERGY, _V_BLACK,
     _t("Sport S/S", "sport s/s", tier=3),
     _p("VXR", "vxr", "gtc vxr", gens=("h", "j"), engines=_ASTRA_VXR_E)),
    ("hatchback", "coupe"), "small-family",
)

ASTRA_VAN = _van("Astra Van", "astra-van", ("astra van", "astravan", "astra sportive van"),
                 (_g("g", "Astra G", 1999, 2005, "astra g"), _g("h", "Astra H", 2006, 2013, "astra h")),
                 (_t("Club", tier=2), _t("Sportive", tier=4), _t("Envoy", tier=1)))

INSIGNIA = _m(
    "Insignia", "insignia", ("insignia",),
    (
        _g("a", "Insignia A", 2008, 2017, "insignia a", "mk1", "mk 1", fl=2013, engines=(
            _e("1.4 Turbo", 1364, "petrol", 140, "1.4t"), _e("1.6 Turbo", 1598, "petrol", 180, "1.6t"),
            _e("1.8", 1796, "petrol", 140, "1.8"), _e("2.0 Turbo", 1998, "petrol", 250, "2.0t"),
            _e("2.0 CDTi", 1956, "diesel", 160, "2.0 cdti"), _e("2.0 BiTurbo CDTi", 1956, "diesel", 195, "biturbo"),
            _e("1.6 CDTi", 1598, "diesel", 136, "1.6 cdti"))),
        _g("b", "Insignia B", 2017, 2022, "insignia b", "grand sport", "mk2", "mk 2", "z18", fl=2020, engines=(
            _e("1.5 Turbo", 1490, "petrol", 165, "1.5t"), _e("2.0 Turbo", 1998, "petrol", 200, "2.0t"),
            _e("1.6 Turbo D", 1598, "diesel", 136, "1.6d"), _e("2.0 Turbo D", 1956, "diesel", 170, "2.0d"),
            _e("1.5 Turbo D", 1496, "diesel", 122, "1.5d"))),
    ),
    (
        _V_EXCLUSIV, _V_ELITE, _V_DESIGN, _V_TECH_LINE, _V_SE, _V_SRI, _V_SRI_VX, _V_LIMITED, _V_BUSINESS,
        _V_ULTIMATE, _V_GS_LINE, _V_GRIFFIN, _t("S", "insignia s", tier=1), _t("Country Tourer", "country tourer", tier=3),
        _p("VXR", "vxr", "vxr supersport", "supersport", gens=("a",), engines=(
            _e("2.8 V6 Turbo VXR", 2792, "petrol", 325, "2.8 v6", "2.8t"),)),
        _p("GSi", "gsi", gens=("b",), excludes=_GS_LINE, engines=(
            _e("2.0 Turbo GSi", 1998, "petrol", 260, "2.0t"), _e("2.0 BiTurbo D GSi", 1956, "diesel", 210, "biturbo"))),
    ),
    ("hatchback", "saloon", "estate"), "family",
)

VECTRA = _m(
    "Vectra", "vectra", ("vectra",),
    (
        _g("b", "Vectra B", 1995, 2002, "vectra b", *_mk(1), fl=1999, engines=(
            _e("1.8 16v", 1796, "petrol", 115, "1.8"), _e("2.0 16v", 1998, "petrol", 136, "2.0"),
            _e("2.5 V6", 2498, "petrol", 170, "2.5 v6"), _e("2.0 DTi", 1995, "diesel", 100, "dti"))),
        _g("c", "Vectra C", 2002, 2008, "vectra c", *_mk(2), fl=2005, engines=(
            _e("1.8", 1796, "petrol", 140, "1.8"), _e("2.2", 2198, "petrol", 155, "2.2"),
            _e("1.9 CDTi", 1910, "diesel", 150, "1.9 cdti"), _e("3.0 V6 CDTi", 2958, "diesel", 184, "3.0 cdti"))),
    ),
    (
        _V_LS, _V_GLS, _V_CD, _V_CDX, _V_ENVOY, _V_CLUB, _V_LIFE, _V_ELEGANCE, _V_DESIGN, _V_EXCLUSIV, _V_SXI,
        _V_SRI, _V_ELITE, _V_ACTIVE, _V_EXPRESSION, _V_BREEZE, _V_TECH_LINE, _V_SPORT,
        _p("GSi", "gsi", gens=("b", "c"), engines=(
            _e("2.5 V6 GSi", 2498, "petrol", 195, "2.5 v6", years=(2000, 2002)),
            _e("3.2 V6 GSi", 3175, "petrol", 211, "3.2 v6", years=(2002, 2005)))),
        _p("VXR", "vxr", gens=("c",), engines=(_e("2.8 V6 Turbo VXR", 2792, "petrol", 255, "2.8 v6", "2.8t"),)),
    ),
    ("saloon", "hatchback", "estate"), "family",
)

SIGNUM = _m("Signum", "signum", ("signum",), (_g("mk1", "Mk1", 2003, 2008, *_mk(1), fl=2005),),
            (_V_DESIGN, _V_ELITE, _V_EXCLUSIV, _V_SRI, _V_LIFE, _V_ELEGANCE), ("hatchback",), "family")

CAVALIER = _m("Cavalier", "cavalier", ("cavalier",), (_g("mk3", "Mk3", 1988, 1995, *_mk(3)),),
              (_V_LS, _V_GLS, _V_CD, _V_SRI, _V_ENVOY,
               _p("GSi 2000", "gsi", "gsi 2000", "4x4 turbo", "turbo 4x4", slug="gsi", engines=(
                   _e("2.0 16v", 1998, "petrol", 150, "c20xe"), _e("2.0 Turbo 4x4", 1998, "petrol", 204, "c20let"))),
               _t("V6", "v6", "2.5 v6", tier=3, perf="warm")),
              ("saloon", "hatchback"), "family")

CALIBRA = _m("Calibra", "calibra", ("calibra",), (_g("mk1", "Mk1", 1990, 1997, *_mk(1)),),
             (_t("8v", "8v", tier=1), _t("16v", "16v", tier=2), _t("V6", "v6", tier=3, perf="warm"),
              _p("Turbo 4x4", "turbo 4x4", "4x4 turbo", "calibra turbo", slug="turbo", engines=(
                  _e("2.0 Turbo 4x4", 1998, "petrol", 204, "c20let"),))),
             ("coupe",), "sports")

ZAFIRA = _m(
    "Zafira", "zafira", ("zafira", "zafira tourer"),
    (
        _g("a", "Zafira A", 1999, 2005, "zafira a", *_mk(1)),
        _g("b", "Zafira B", 2005, 2014, "zafira b", *_mk(2), fl=2008),
        _g("c", "Zafira C (Tourer)", 2011, 2019, "zafira c", "tourer", *_mk(3), fl=2016),
    ),
    (
        _V_CLUB, _V_COMFORT, _V_ELEGANCE, _V_DESIGN, _V_LIFE, _V_ELITE, _V_EXCLUSIV, _V_ENERGY, _V_SRI,
        _V_SXI, _V_ACTIVE, _V_BREEZE, _V_EXPRESSION, _V_TECH_LINE, _V_EXCITE, _V_SE, _V_LIMITED,
        _p("GSi", "gsi", gens=("a",), engines=(_e("2.0 Turbo GSi", 1998, "petrol", 192, "2.0 turbo"),)),
        _p("VXR", "vxr", gens=("b",), engines=(_e("2.0 Turbo VXR", 1998, "petrol", 240, "2.0t"),)),
    ),
    ("mpv",), "mpv", excludes=("zafira life",),
)

ZAFIRA_LIFE = _m("Zafira Life", "zafira-life", ("zafira life",), (_g("mk1", "Mk1", 2019, 2026, *_mk(1)),),
                 (_t("Edition", tier=2), _V_ELITE), ("mpv",), "mpv")

MERIVA = _m(
    "Meriva", "meriva", ("meriva",),
    (_g("a", "Meriva A", 2003, 2010, "meriva a", *_mk(1), fl=2006), _g("b", "Meriva B", 2010, 2017, "meriva b", *_mk(2), fl=2014)),
    (_V_LIFE, _V_CLUB, _V_ENJOY, _V_DESIGN, _V_BREEZE, _V_ACTIVE, _V_EXPRESSION, _V_ENERGY, _V_EXCLUSIV,
     _V_SE, _V_TECH_LINE, _V_ELITE, _V_LIMITED,
     _p("VXR", "vxr", gens=("a",), engines=(_e("1.6 Turbo VXR", 1598, "petrol", 180, "1.6t"),))),
    ("mpv",), "mpv",
)

MOKKA = _m(
    "Mokka", "mokka", ("mokka", "mokka x", "mokka-x", "mokkax"),
    (
        _g("mk1", "Mokka / Mokka X", 2012, 2019, *_mk(1), "mokka x", fl=2016, engines=(
            _e("1.6", 1598, "petrol", 115, "1.6"), _e("1.4 Turbo", 1364, "petrol", 140, "1.4t"),
            _e("1.7 CDTi", 1686, "diesel", 130, "1.7 cdti"), _e("1.6 CDTi", 1598, "diesel", 136, "1.6 cdti"))),
        _g("mk2", "Mokka (2021)", 2021, 2026, *_mk(2), engines=(
            _e("1.2 Turbo", 1199, "petrol", 130, "1.2t"), _e("1.5 Turbo D", 1499, "diesel", 110, "1.5d"),
            _e("Mokka Electric", None, "electric", 136, "mokka-e", "mokka e", "mokka electric", "electric"))),
    ),
    (_t("S", "mokka s", tier=1), _V_EXCLUSIV, _V_SE, _V_TECH_LINE, _V_ELITE, _V_DESIGN, _V_ACTIVE, _V_GRIFFIN,
     _V_SRI, _V_ULTIMATE, _V_GS_LINE, _V_GS, _t("Launch Edition", "launch edition", tier=3), _V_BUSINESS),
    ("suv",), "suv",
)

CROSSLAND = _m("Crossland", "crossland", ("crossland", "crossland x", "crosslandx"),
               (_g("mk1", "Mk1", 2017, 2024, *_mk(1), "crossland x", fl=2021, engines=(
                   _e("1.2", 1199, "petrol", 83, "1.2"), _e("1.2 Turbo", 1199, "petrol", 110, "1.2t"),
                   _e("1.5 Turbo D", 1499, "diesel", 110, "1.5d"), _e("1.6 Turbo D", 1560, "diesel", 99, "1.6d"))),),
               (_V_SE, _V_TECH_LINE, _V_ELITE, _V_GRIFFIN, _V_SRI, _V_ULTIMATE, _V_DESIGN, _V_BUSINESS,
                _t("Sport", tier=3)),
               ("suv",), "suv")

GRANDLAND = _m("Grandland", "grandland", ("grandland", "grandland x", "grandlandx"),
               (_g("mk1", "Mk1", 2017, 2024, *_mk(1), "grandland x", fl=2021, engines=(
                   _e("1.2 Turbo", 1199, "petrol", 130, "1.2t"), _e("1.5 Turbo D", 1499, "diesel", 130, "1.5d"),
                   _e("1.6 Hybrid", 1598, "plugin-hybrid", 225, "hybrid", "phev"),
                   _e("1.6 Hybrid4", 1598, "plugin-hybrid", 300, "hybrid4"))),
                _g("mk2", "Mk2", 2024, 2026, *_mk(2), engines=(
                    _e("1.2 Hybrid", 1199, "hybrid", 136, "1.2 hybrid"),
                    _e("Grandland Electric", None, "electric", 213, "grandland electric", "electric")))),
               (_t("Sport", tier=2), _V_SE, _V_TECH_LINE, _V_ELITE, _V_ULTIMATE, _V_SRI, _V_DESIGN, _V_GS_LINE, _V_GS,
                _V_BUSINESS, _V_GRIFFIN),
               ("suv",), "suv")

ADAM = _m("Adam", "adam", ("adam",),
          (_g("mk1", "Mk1", 2013, 2019, *_mk(1), engines=(
              _e("1.2", 1229, "petrol", 70, "1.2"), _e("1.4", 1398, "petrol", 87, "1.4"),
              _e("1.0 Turbo", 999, "petrol", 115, "1.0t"))),),
          (_t("Jam", tier=1), _t("Glam", tier=3), _t("Slam", tier=4), _t("Energised", tier=2), _t("Rocks", tier=3,
           excludes=("rocks air",)), _t("Rocks Air", "rocks air", tier=3), _t("Unlimited", tier=3), _t("Griffin", tier=2),
           _p("Adam S", "adam s", "grand slam", slug="s", perf="warm", engines=(
               _e("1.4 Turbo S", 1364, "petrol", 150, "1.4t"),))),
          ("hatchback",), "city")

VIVA = _m("Viva", "viva", ("viva",), (_g("mk3", "Mk3", 2015, 2019, *_mk(3), engines=(_e("1.0", 999, "petrol", 75, "1.0"),)),),
          (_t("SE", "se", "se a/c", tier=2), _t("SL", tier=3), _t("Rocks", tier=3)), ("hatchback",), "city")

AGILA = _m("Agila", "agila", ("agila",),
           (_g("a", "Agila A", 2000, 2007, "agila a", *_mk(1)), _g("b", "Agila B", 2008, 2014, "agila b", *_mk(2))),
           (_V_CLUB, _V_DESIGN, _V_EXPRESSION, _V_BREEZE, _V_ACTIVE, _t("S", "agila s", tier=1), _V_SE, _V_ENERGY),
           ("hatchback",), "city")

TIGRA = _m("Tigra", "tigra", ("tigra",),
           (_g("a", "Tigra A (coupe)", 1994, 2001, "tigra a", *_mk(1)), _g("b", "Tigra B (TwinTop)", 2004, 2009, "tigra b", "twintop", "twin top", *_mk(2))),
           (_t("16v", tier=2), _V_SPORT, _V_EXCLUSIV, _V_STING, _V_DESIGN, _V_SXI, _V_LIMITED),
           ("coupe", "convertible"), "sports")

CASCADA = _m("Cascada", "cascada", ("cascada",), (_g("mk1", "Mk1", 2013, 2018, *_mk(1)),),
             (_V_SE, _V_ELITE, _V_DESIGN),
             ("convertible",), "family")

ANTARA = _m("Antara", "antara", ("antara",), (_g("mk1", "Mk1", 2007, 2015, *_mk(1), fl=2011),),
            (_t("E", "antara e", tier=1), _t("S", "antara s", tier=1), _V_SE, _V_EXCLUSIV, _t("Diamond", tier=3)),
            ("suv",), "suv")

FRONTERA = _m("Frontera", "frontera", ("frontera",),
              (_g("b", "Frontera B", 1998, 2004, "frontera b", *_mk(2)), _g("mk3", "Frontera (2025)", 2025, 2026, *_mk(3))),
              (_t("Sport", tier=2), _t("Limited", tier=3), _t("Olympus", tier=3), _V_DESIGN, _V_GS),
              ("suv",), "suv")

AMPERA = _m("Ampera", "ampera", ("ampera",), (_g("mk1", "Mk1", 2012, 2015, *_mk(1), engines=(
    _e("1.4 E-REV", 1398, "plugin-hybrid", 150, "e-rev"),)),), (_t("Positiv", tier=2), _t("Electron", tier=3)),
    ("hatchback",), "family")

OMEGA = _m("Omega", "omega", ("omega",), (_g("b", "Omega B", 1994, 2003, "omega b", fl=1999),),
           (_V_GLS, _V_CD, _V_CDX, _V_ELITE, _V_ELEGANCE, _V_DESIGN, _V_SPORT,
            _t("MV6", "mv6", "3.0 mv6", tier=3, perf="warm")), ("saloon", "estate"), "exec")

VX220 = _m("VX220", "vx220", ("vx220", "vx 220", "speedster"), (_g("mk1", "Mk1", 2000, 2005, *_mk(1)),),
           (_t("VX220", "2.2", slug="base", tier=2, perf="warm", engines=(_e("2.2 16v", 2198, "petrol", 147),)),
            _p("Turbo", "vx220 turbo", "turbo", "2.0 turbo", engines=(_e("2.0 Turbo", 1998, "petrol", 200, "z20let"),)),
            _p("VXR220", "vxr220", "vxr 220", engines=(_e("2.0 Turbo VXR220", 1998, "petrol", 220),))),
           ("convertible",), "sports")

MONARO = _m("Monaro", "monaro", ("monaro",), (_g("mk1", "Mk1", 2004, 2006, *_mk(1)),),
            (_p("CV8", "cv8", "cv8-r", perf="hot", engines=(_e("5.7 V8", 5665, "petrol", 333, "ls1"),)),
             _p("VXR", "vxr", "vxr 500", perf="super", engines=(_e("6.0 V8 VXR", 5967, "petrol", 405, "ls2"),
                                                                 _e("6.0 V8 VXR500", 5967, "petrol", 507, "vxr500")))),
            ("coupe",), "sports")

VXR8 = _m("VXR8", "vxr8", ("vxr8", "vxr 8"),
          (_g("e", "VE", 2007, 2013, "ve"), _g("f", "VF", 2013, 2017, "vf", "gts")),
          (_p("VXR8", "vxr8", slug="base", engines=(_e("6.0 V8", 5967, "petrol", 425, "6.0 v8"), _e("6.2 V8", 6162, "petrol", 431, "6.2 v8"))),
           _p("GTS", "gts", "vxr8 gts", perf="super", engines=(_e("6.2 V8 Supercharged", 6162, "petrol", 585, "lsa"),))),
          ("saloon", "estate"), "exec")

SINTRA = _m("Sintra", "sintra", ("sintra",), (_g("mk1", "Mk1", 1997, 1999, *_mk(1)),), (_V_GLS, _V_CD, _V_CDX),
            ("mpv",), "mpv")

COMBO = _van("Combo", "combo", ("combo", "combo cargo"),
             (_g("b", "Combo B", 1994, 2001, "combo b"), _g("c", "Combo C", 2001, 2011, "combo c"),
              _g("d", "Combo D", 2012, 2018, "combo d"), _g("e", "Combo E", 2018, 2026, "combo e")),
             (_t("Base", tier=1), _t("Sportive", tier=4), _t("Edition", tier=2),
              _t("Pro", tier=2), _t("Prime", tier=2), _V_LIMITED, _t("2000", "2000", tier=2)),
             excludes=("combo life", "combo tour"))

COMBO_LIFE = _m("Combo Life", "combo-life", ("combo life", "combo tour"),
                (_g("c", "Combo Tour", 2001, 2011, "combo c"), _g("e", "Combo Life", 2018, 2026, "combo e")),
                (_V_DESIGN, _V_ENERGY, _V_SE, _V_ELITE), ("mpv",), "mpv")

VIVARO = _van("Vivaro", "vivaro", ("vivaro",),
              (_g("a", "Vivaro A", 2001, 2014, "vivaro a", fl=2006), _g("b", "Vivaro B", 2014, 2019, "vivaro b"),
               _g("c", "Vivaro C", 2019, 2026, "vivaro c", "vivaro-e")),
              (_t("Base", tier=1), _t("Sportive", tier=4), _t("Edition", tier=2), _t("Dynamic", tier=3),
               _t("Pro", tier=2), _t("Prime", tier=2), _t("Elite", tier=3), _t("Limited Edition", "limited edition", tier=3),
               _t("Griffin", tier=4)),
              excludes=("vivaro life",))

VIVARO_LIFE = _m("Vivaro Life", "vivaro-life", ("vivaro life",), (_g("mk1", "Mk1", 2019, 2026, *_mk(1)),),
                 (_t("Edition", tier=2), _V_ELITE), ("mpv",), "mpv")

MOVANO = _van("Movano", "movano", ("movano",),
              (_g("a", "Movano A", 1998, 2010, "movano a"), _g("b", "Movano B", 2010, 2021, "movano b"),
               _g("c", "Movano C", 2021, 2026, "movano c")),
              (_t("Base", tier=1), _t("Edition", tier=2), _t("Prime", tier=2), _t("Pro", tier=2)))

VAUXHALL = Make("Vauxhall", "vauxhall", ("vauxhall", "opel", "vauxhal", "vaux"), (
    CORSA, CORSA_VAN, ASTRA, ASTRA_GTC, ASTRA_VAN, INSIGNIA, VECTRA, SIGNUM, CAVALIER, CALIBRA, ZAFIRA,
    ZAFIRA_LIFE, MERIVA, MOKKA, CROSSLAND, GRANDLAND, ADAM, VIVA, AGILA, TIGRA, CASCADA, ANTARA, FRONTERA,
    AMPERA, OMEGA, VX220, MONARO, VXR8, SINTRA, COMBO, COMBO_LIFE, VIVARO, VIVARO_LIFE, MOVANO,
))


# ---------------------------------------------------------------------------
# Peugeot
# ---------------------------------------------------------------------------

_GT_LINE = ("gt line", "gt-line", "gtline", "gt line premium")
_GT_EXCL = _GT_LINE + ("gti",)

_P_XN = _t("XN", tier=1)
_P_XL = _t("XL", tier=1)
_P_XR = _t("XR", tier=2)
_P_XT = _t("XT", tier=3)
_P_XS = _t("XS", tier=3)
_P_LX = _t("LX", tier=1)
_P_GLX = _t("GLX", tier=2)
_P_GL = _t("GL", tier=1)
_P_GR = _t("GR", tier=2)
_P_GTX = _t("GTX", tier=3)
_P_ZEST = _t("Zest", tier=1)
_P_STYLE = _t("Style", tier=2)
_P_URBAN = _t("Urban", tier=1, excludes=("urban move", "urban cross"))
_P_S = _t("S", "peugeot s", tier=1)
_P_SE = _t("SE", tier=3)
_P_SPORT = _t("Sport", tier=3)
_P_SPORTIUM = _t("Sportium", tier=3)
_P_VERVE = _t("Verve", tier=2)
_P_ENVY = _t("Envy", tier=2)
_P_ACCESS = _t("Access", "access", "access a/c", tier=1)
_P_ACTIVE = _t("Active", "active", "active premium", "active pack", tier=2)
_P_ALLURE = _t("Allure", "allure", "allure premium", "allure premium+", "allure pack", tier=3)
_P_FELINE = _t("Feline", "feline", "féline", tier=3)
_P_GT_LINE = _t("GT Line", *_GT_LINE, tier=4)
_P_TECH = _t("Tech Edition", "tech edition", tier=3)
_P_SIGNATURE = _t("Signature", tier=2)
_P_BLACK = _t("Black Edition", "black edition", tier=3)
_P_QUIKSILVER = _t("Quiksilver", "quiksilver", "quicksilver", tier=4)
_P_ROLAND = _t("Roland Garros", "roland garros", tier=3)
_P_EXECUTIVE = _t("Executive", tier=3)
_P_BUSINESS = _t("Business Line", "business line", "business", tier=2)
_P_STD_GT = _t("GT", "gt", "gt premium", "gt pack", tier=3, excludes=_GT_EXCL)
_P_WARM_GT = _t("GT", "gt", "gt thp", "gt hdi", tier=3, perf="warm", excludes=_GT_EXCL)
_P_COLLECTION = _t("Collection", tier=3)
_P_FIRST = _t("First Edition", "first edition", tier=3)


def _pnum(name: str, gens: tuple[Generation, ...], trims: tuple[Trim, ...], bodies: tuple[str, ...], segment: str,
          extra_aliases: tuple[str, ...] = (), excludes: tuple[str, ...] = ()) -> Model:
    """A numbered Peugeot model: '208' → slug '208', aliases '208', 'e-208' etc."""
    return _m(name, name, (name,) + extra_aliases, gens, trims, bodies, segment, excludes)


P106 = _pnum("106", (
    _g("mk1", "Mk1", 1991, 1996, *_mk(1)), _g("mk2", "Mk2", 1996, 2003, *_mk(2), "phase 2", engines=(
        _e("1.1", 1124, "petrol", 60, "1.1"), _e("1.4", 1360, "petrol", 75, "1.4"), _e("1.5 D", 1527, "diesel", 57, "1.5d")))),
    (_P_XN, _P_XL, _P_XR, _P_XT, _P_ZEST, _t("Independence", tier=1), _P_QUIKSILVER, _t("Look", tier=1),
     _t("Sport", tier=3), _t("XSi", "xsi", tier=3, perf="warm", gens=("mk1",)),
     _p("Rallye", "rallye", gens=("mk1", "mk2"), engines=(
         _e("1.3 Rallye", 1294, "petrol", 100, "1.3", years=(1994, 1996)), _e("1.6 8v Rallye", 1587, "petrol", 103, "1.6 8v", years=(1997, 1998)))),
     _p("GTi", "gti", "gti 16v", gens=("mk2",), engines=(_e("1.6 16v GTi", 1587, "petrol", 120, "1.6 16v"),))),
    ("hatchback",), "supermini")

P107 = _pnum("107", (_g("mk1", "Mk1", 2005, 2014, *_mk(1), fl=2012, engines=(_e("1.0", 998, "petrol", 68, "1.0"),)),),
             (_P_URBAN, _t("Urban Move", "urban move", tier=2), _P_SPORTIUM, _P_ENVY, _P_ALLURE, _P_ACTIVE, _P_VERVE,
              _P_ACCESS, _t("Millesim", "millesim", tier=2), _t("Urban Lite", "urban lite", tier=1)),
             ("hatchback",), "city")

P108 = _pnum("108", (_g("mk1", "Mk1", 2014, 2021, *_mk(1), engines=(
    _e("1.0 VTi", 998, "petrol", 68, "1.0"), _e("1.2 PureTech", 1199, "petrol", 82, "1.2"))),),
    (_P_ACCESS, _P_ACTIVE, _P_ALLURE, _P_COLLECTION, _P_FELINE, _P_ROLAND, _t("Top!", "top!", "top", tier=3),
     _t("Envy", tier=2), _t("Dimension", tier=3), _t("Style", tier=2)),
    ("hatchback",), "city")

P205 = _pnum("205", (_g("mk1", "Mk1", 1985, 1998, *_mk(1)),),
             (_P_GL, _P_GR, _P_XL, _P_XS, _P_XR, _t("Junior", tier=1), _t("Look", tier=1), _t("Lacoste", tier=3),
              _t("Mardi Gras", "mardi gras", tier=2), _t("Dimension", tier=2), _t("Sceptre", tier=2), _t("Green", tier=1),
              _t("CJ", tier=2), _t("CTi", "cti", tier=3, perf="warm"),
              _p("Rallye", "rallye", engines=(_e("1.3 Rallye", 1294, "petrol", 103, "1.3"),)),
              _p("GTi", "gti", "gti 1.6", "gti 1.9", "1.9 gti", "1.6 gti", engines=(
                  _e("1.6 GTi", 1580, "petrol", 115, "1.6"), _e("1.9 GTi", 1905, "petrol", 130, "1.9")))),
             ("hatchback", "convertible"), "supermini")

P206 = _pnum("206", (
    _g("mk1", "206", 1998, 2009, *_mk(1), "t1", fl=2003, engines=(
        _e("1.1", 1124, "petrol", 60, "1.1"), _e("1.4", 1360, "petrol", 75, "1.4"), _e("1.4 16v", 1360, "petrol", 90, "1.4 16v"),
        _e("1.6 16v", 1587, "petrol", 110, "1.6 16v"), _e("2.0 16v", 1997, "petrol", 136, "2.0"),
        _e("1.4 HDi", 1398, "diesel", 68, "1.4 hdi"), _e("1.6 HDi", 1560, "diesel", 110, "1.6 hdi"),
        _e("2.0 HDi", 1997, "diesel", 90, "2.0 hdi"))),
    _g("plus", "206+", 2009, 2013, "206+", "206 plus", "206plus")),
    (_P_LX, _P_GLX, _P_XS, _P_XT, _P_ZEST, _P_STYLE, _P_SPORT, _P_VERVE, _P_QUIKSILVER, _P_S, _P_SE, _P_URBAN,
     _t("Look", tier=1), _t("Allure", tier=3), _t("Envy", tier=2), _t("Roland Garros", "roland garros", tier=3),
     _t("XSi", "xsi", tier=3, perf="warm"), _t("Coupe Cabriolet", "cc", "coupe cabriolet", slug="cc", tier=3),
     _t("Instinct", tier=2), _t("Urban Move", "urban move", tier=2),
     _p("GTi", "gti", "gti 2.0", gens=("mk1",), excludes=("gti 180", "gti180"), engines=(
         _e("2.0 16v GTi", 1997, "petrol", 136, "2.0 16v"),)),
     _p("GTi 180", "gti 180", "gti180", "rc", gens=("mk1",), slug="gti-180", engines=(
         _e("2.0 16v GTi 180", 1997, "petrol", 177, "180"),))),
    ("hatchback", "estate", "convertible", "saloon"), "supermini")

P207 = _pnum("207", (_g("mk1", "207", 2006, 2012, *_mk(1), "a7", fl=2009, engines=(
    _e("1.4", 1360, "petrol", 75, "1.4"), _e("1.4 VTi", 1397, "petrol", 95, "1.4 vti"), _e("1.6 VTi", 1598, "petrol", 120, "1.6 vti"),
    _e("1.6 THP 150", 1598, "petrol", 150, "thp 150", "1.6 thp"), _e("1.4 HDi", 1398, "diesel", 68, "1.4 hdi"),
    _e("1.6 HDi", 1560, "diesel", 110, "1.6 hdi"))),),
    (_P_S, _P_URBAN, _t("M-Play", "m-play", "m play", tier=2), _P_SPORT, _P_SE, _P_ENVY, _P_ACTIVE, _P_ALLURE, _P_SPORTIUM,
     _P_VERVE, _t("Signature", tier=3),
     _t("Coupe Cabriolet", "cc", "coupe cabriolet", slug="cc", tier=3), _t("Outdoor", tier=3),
     _P_WARM_GT,
     _p("GTi", "gti", "rc", "gti thp", gens=("mk1",), engines=(_e("1.6 THP GTi", 1598, "petrol", 175, "thp 175"),))),
    ("hatchback", "estate", "convertible"), "supermini")

P208 = _pnum("208", (
    _g("mk1", "Mk1", 2012, 2019, *_mk(1), "a9", fl=2015, engines=(
        _e("1.0 VTi", 999, "petrol", 68, "1.0"), _e("1.2 VTi", 1199, "petrol", 82, "1.2 vti"),
        _e("1.2 PureTech 110", 1199, "petrol", 110, "puretech 110"), _e("1.6 VTi", 1598, "petrol", 120, "1.6 vti"),
        _e("1.6 THP 155", 1598, "petrol", 155, "thp 155"), _e("1.4 HDi", 1398, "diesel", 68, "1.4 hdi"),
        _e("1.6 e-HDi", 1560, "diesel", 92, "1.6 hdi"), _e("1.6 BlueHDi", 1560, "diesel", 100, "bluehdi"))),
    _g("mk2", "Mk2", 2019, 2026, *_mk(2), "p21", fl=2023, engines=(
        _e("1.2 PureTech 75", 1199, "petrol", 75, "puretech 75"), _e("1.2 PureTech 100", 1199, "petrol", 100, "puretech 100"),
        _e("1.2 PureTech 130", 1199, "petrol", 130, "puretech 130"), _e("1.5 BlueHDi", 1499, "diesel", 100, "1.5 bluehdi"),
        _e("e-208", None, "electric", 136, "e-208", "e208", "electric"),
        _e("1.2 Hybrid", 1199, "hybrid", 100, "hybrid 100"))),
), (_P_ACCESS, _P_ACTIVE, _P_ALLURE, _P_FELINE, _P_GT_LINE, _P_STYLE, _P_SIGNATURE, _P_TECH, _P_BLACK, _P_ROLAND,
    _t("XY", tier=3), _t("Urban Cross", "urban cross", tier=3), _P_BUSINESS, _P_STD_GT,
    _p("GTi", "gti", gens=("mk1",), excludes=("by peugeot sport", "peugeot sport", "30th"), engines=(
        _e("1.6 THP GTi", 1598, "petrol", 200, "thp 200", years=(2013, 2015)),
        _e("1.6 THP GTi", 1598, "petrol", 208, "thp 208", years=(2015, 2019)))),
    _p("GTi by Peugeot Sport", "gti by peugeot sport", "by peugeot sport", "peugeot sport", "gti 30th",
       "30th anniversary", slug="gti-by-peugeot-sport", gens=("mk1",), engines=(
           _e("1.6 THP GTi PS", 1598, "petrol", 208, "thp 208"),))),
    ("hatchback",), "supermini", extra_aliases=("e-208", "e208"))

P306 = _pnum("306", (_g("mk1", "306", 1993, 2002, *_mk(1), "phase 2", "phase 3", fl=1997),),
             (_t("L", "306 l", tier=1), _P_LX, _P_GLX, _P_XL, _P_XR, _P_XN, _P_XS, _P_XT,
              _t("XSi", "xsi", tier=3, perf="warm"), _t("Meridian", tier=2), _P_STYLE, _t("Equinox", tier=2),
              _t("Graduate", tier=2), _t("Rapier", tier=3), _t("Escapade", tier=2), _t("Cabriolet", "cabriolet", "cabrio", tier=3),
              _t("D-Turbo", "dturbo", "d-turbo", "d turbo", tier=3, perf="warm"), _t("Sport", tier=3),
              _p("S16", "s16", engines=(_e("2.0 16v S16", 1998, "petrol", 155, "2.0 16v"),)),
              _p("GTi-6", "gti-6", "gti 6", "gti6", "gti", slug="gti-6", engines=(_e("2.0 16v GTi-6", 1998, "petrol", 167, "2.0 16v"),)),
              _p("Rallye", "rallye", engines=(_e("2.0 16v Rallye", 1998, "petrol", 167, "2.0 16v"),))),
             ("hatchback", "saloon", "estate", "convertible"), "small-family")

P307 = _pnum("307", (_g("mk1", "307", 2001, 2008, *_mk(1), fl=2005, engines=(
    _e("1.4", 1360, "petrol", 75, "1.4"), _e("1.6 16v", 1587, "petrol", 110, "1.6"), _e("2.0 16v", 1997, "petrol", 138, "2.0"),
    _e("2.0 16v 180", 1997, "petrol", 177, "180"), _e("1.6 HDi", 1560, "diesel", 110, "1.6 hdi"),
    _e("2.0 HDi", 1997, "diesel", 136, "2.0 hdi"))),),
    (_P_LX, _P_GLX, _P_XS, _P_XT, _P_S, _P_SE, _P_SPORT, _P_STYLE, _P_URBAN, _P_QUIKSILVER, _t("Rapier", tier=3),
     _t("Oxygo", tier=2), _t("Ozone", tier=2), _t("Allure", tier=3), _t("Feline", tier=3),
     _t("XSi", "xsi", "xsi 180", tier=3, perf="warm"), _t("Coupe Cabriolet", "cc", "coupe cabriolet", slug="cc", tier=3),
     _t("Envy", tier=2)),
    ("hatchback", "estate", "convertible"), "small-family")

P308 = _pnum("308", (
    _g("mk1", "Mk1 (T7)", 2007, 2013, *_mk(1), "t7", fl=2011, engines=(
        _e("1.4 VTi", 1397, "petrol", 95, "1.4 vti"), _e("1.6 VTi", 1598, "petrol", 120, "1.6 vti"),
        _e("1.6 THP 150", 1598, "petrol", 150, "thp 150"), _e("1.6 THP 175", 1598, "petrol", 175, "thp 175"),
        _e("1.6 HDi", 1560, "diesel", 110, "1.6 hdi"), _e("2.0 HDi", 1997, "diesel", 163, "2.0 hdi"))),
    _g("mk2", "Mk2 (T9)", 2014, 2021, *_mk(2), "t9", fl=2017, engines=(
        _e("1.2 PureTech 130", 1199, "petrol", 130, "puretech 130"), _e("1.6 THP 205", 1598, "petrol", 205, "thp 205"),
        _e("1.6 BlueHDi", 1560, "diesel", 120, "1.6 bluehdi"), _e("1.5 BlueHDi", 1499, "diesel", 130, "1.5 bluehdi"),
        _e("2.0 BlueHDi", 1997, "diesel", 180, "2.0 bluehdi"))),
    _g("mk3", "Mk3 (P5)", 2021, 2026, *_mk(3), "p51", "p5", engines=(
        _e("1.2 PureTech 130", 1199, "petrol", 130, "puretech 130"), _e("1.5 BlueHDi", 1499, "diesel", 130, "1.5 bluehdi"),
        _e("1.6 Hybrid 180", 1598, "plugin-hybrid", 180, "hybrid 180"), _e("1.6 Hybrid 225", 1598, "plugin-hybrid", 225, "hybrid 225"),
        _e("e-308", None, "electric", 156, "e-308", "e308", "electric"))),
), (_P_ACCESS, _P_ACTIVE, _P_ALLURE, _P_FELINE, _P_GT_LINE, _P_S, _P_SE, _P_SPORT, _P_SPORTIUM, _P_TECH, _P_ENVY,
    _P_STYLE, _P_BUSINESS, _P_SIGNATURE, _P_BLACK, _t("Coupe Cabriolet", "cc", "coupe cabriolet", slug="cc", tier=3),
    _P_WARM_GT,
    _p("GTi", "gti", "gti 250", "gti 270", "gti by peugeot sport", gens=("mk1", "mk2"), engines=(
        _e("1.6 THP GTi", 1598, "petrol", 200, "thp 200", years=(2011, 2013)),
        _e("1.6 THP GTi 250", 1598, "petrol", 250, "thp 250", years=(2015, 2021)),
        _e("1.6 THP GTi 270", 1598, "petrol", 270, "thp 270", years=(2015, 2021))))),
    ("hatchback", "estate", "convertible"), "small-family", extra_aliases=("e-308", "e308"))

P405 = _pnum("405", (_g("mk1", "405", 1988, 1997, *_mk(1), fl=1993),),
             (_P_GL, _P_GR, _t("GLX", tier=2), _P_GTX, _t("SRi", "sri", tier=3), _t("Style", tier=2),
              _p("Mi16", "mi16", "mi 16", engines=(_e("1.9 16v Mi16", 1905, "petrol", 160, "1.9 16v"),))),
             ("saloon", "estate"), "family")

P406 = _pnum("406", (_g("mk1", "406", 1996, 2004, *_mk(1), fl=1999, engines=(
    _e("1.8 16v", 1749, "petrol", 112, "1.8"), _e("2.0 16v", 1998, "petrol", 136, "2.0"), _e("3.0 V6", 2946, "petrol", 210, "3.0 v6"),
    _e("2.0 HDi", 1997, "diesel", 110, "2.0 hdi"), _e("2.2 HDi", 2179, "diesel", 133, "2.2 hdi"))),),
    (_t("L", "406 l", tier=1), _P_LX, _P_GLX, _P_GTX, _P_SE, _P_EXECUTIVE, _t("Rapier", tier=3), _P_QUIKSILVER,
     _t("Ultima", tier=3), _P_SPORT, _t("Coupe", "406 coupe", "coupe se", tier=3)),
    ("saloon", "estate", "coupe"), "family")

P407 = _pnum("407", (_g("mk1", "407", 2004, 2011, *_mk(1), fl=2008),),
             (_P_S, _P_SE, _P_SPORT, _P_EXECUTIVE, _t("Zenith", tier=3), _P_ALLURE, _t("Coupe", "407 coupe", tier=3),
              _P_WARM_GT, _t("Sport HDi", "sport hdi", tier=3)),
             ("saloon", "estate", "coupe"), "family")

P508 = _pnum("508", (
    _g("mk1", "Mk1", 2011, 2018, *_mk(1), "w2", fl=2014),
    _g("mk2", "Mk2", 2018, 2026, *_mk(2), "r8", fl=2023, engines=(
        _e("1.6 PureTech 180", 1598, "petrol", 180, "puretech 180"), _e("1.5 BlueHDi", 1499, "diesel", 130, "1.5 bluehdi"),
        _e("2.0 BlueHDi", 1997, "diesel", 160, "2.0 bluehdi"), _e("1.6 Hybrid", 1598, "plugin-hybrid", 225, "hybrid"))),
), (_P_ACCESS, _P_ACTIVE, _P_ALLURE, _P_FELINE, _P_GT_LINE, _P_SE, _P_SPORT, _P_BUSINESS, _P_FIRST,
    _t("RXH", "rxh", tier=3), _P_WARM_GT,
    _p("Peugeot Sport Engineered", "peugeot sport engineered", "pse", "sport engineered", slug="pse", gens=("mk2",),
       engines=(_e("1.6 Hybrid4 PSE", 1598, "plugin-hybrid", 360, "hybrid4"),))),
    ("saloon", "estate"), "family")

P2008 = _pnum("2008", (
    _g("mk1", "Mk1", 2013, 2019, *_mk(1), "a94", fl=2016),
    _g("mk2", "Mk2", 2020, 2026, *_mk(2), "p24", fl=2023, engines=(
        _e("1.2 PureTech", 1199, "petrol", 130, "puretech 130"), _e("1.5 BlueHDi", 1499, "diesel", 110, "bluehdi"),
        _e("e-2008", None, "electric", 136, "e-2008", "e2008", "electric"))),
), (_P_ACCESS, _P_ACTIVE, _P_ALLURE, _P_FELINE, _P_GT_LINE, _P_SIGNATURE, _P_BLACK, _t("Crossway", tier=3),
    _P_STD_GT, _P_BUSINESS),
    ("suv",), "suv", extra_aliases=("e-2008", "e2008", "2008 suv"))

P3008 = _pnum("3008", (
    _g("mk1", "Mk1", 2009, 2016, *_mk(1), fl=2013),
    _g("mk2", "Mk2", 2016, 2023, *_mk(2), "p84", fl=2020, engines=(
        _e("1.2 PureTech", 1199, "petrol", 130, "puretech 130"), _e("1.6 THP", 1598, "petrol", 165, "thp"),
        _e("1.5 BlueHDi", 1499, "diesel", 130, "1.5 bluehdi"), _e("2.0 BlueHDi", 1997, "diesel", 180, "2.0 bluehdi"),
        _e("Hybrid4 300", 1598, "plugin-hybrid", 300, "hybrid4"))),
    _g("mk3", "Mk3", 2024, 2026, *_mk(3), engines=(_e("e-3008", None, "electric", 210, "e-3008", "electric"),)),
), (_P_ACCESS, _P_ACTIVE, _P_ALLURE, _P_SPORT, _t("Exclusive", tier=3), _P_FELINE, _P_GT_LINE, _P_STD_GT, _P_BLACK, _P_TECH,
    _P_BUSINESS),
    ("suv", "mpv"), "suv", extra_aliases=("e-3008",))

P5008 = _pnum("5008", (
    _g("mk1", "Mk1 (MPV)", 2009, 2017, *_mk(1)), _g("mk2", "Mk2 (SUV)", 2017, 2024, *_mk(2), fl=2020),
    _g("mk3", "Mk3", 2025, 2026, *_mk(3))),
    (_P_ACCESS, _P_ACTIVE, _P_ALLURE, _t("Exclusive", tier=3), _P_FELINE, _P_GT_LINE, _P_STD_GT, _P_BUSINESS, _P_SPORT),
    ("suv", "mpv"), "suv", extra_aliases=("e-5008",))

RCZ = _m("RCZ", "rcz", ("rcz",), (_g("mk1", "RCZ", 2010, 2015, *_mk(1), fl=2013, engines=(
    _e("1.6 THP 156", 1598, "petrol", 156, "thp 156"), _e("1.6 THP 200", 1598, "petrol", 200, "thp 200"),
    _e("2.0 HDi", 1997, "diesel", 163, "2.0 hdi"))),),
    (_t("Sport", tier=2), _t("GT", "gt", tier=3, excludes=("gt line",)), _t("GT Line", *_GT_LINE, tier=4),
     _t("Asphalt", tier=4), _t("Magnetic", tier=3), _t("Brownstone", tier=3),
     _p("RCZ R", "rcz r", "rcz-r", "rczr", slug="rcz-r", engines=(_e("1.6 THP RCZ R", 1598, "petrol", 270, "thp 270"),))),
    ("coupe",), "sports")

P1007 = _pnum("1007", (_g("mk1", "1007", 2005, 2009, *_mk(1)),), (_t("Dolce", tier=2), _t("Sport", tier=3), _t("Urban", tier=1)),
              ("hatchback",), "supermini")
P4007 = _pnum("4007", (_g("mk1", "4007", 2008, 2012, *_mk(1)),), (_P_SE, _P_SPORT, _P_EXECUTIVE), ("suv",), "suv")
P4008 = _pnum("4008", (_g("mk1", "4008", 2012, 2017, *_mk(1)),), (_P_ACTIVE, _P_ALLURE), ("suv",), "suv")
P408 = _pnum("408", (_g("mk1", "408", 2023, 2026, *_mk(1)),), (_P_ALLURE, _P_STD_GT, _P_FIRST), ("hatchback",), "family")
P607 = _pnum("607", (_g("mk1", "607", 2000, 2010, *_mk(1), fl=2004),), (_P_SE, _P_EXECUTIVE, _t("Sport", tier=3)),
             ("saloon",), "exec")
P807 = _pnum("807", (_g("mk1", "807", 2002, 2010, *_mk(1)),), (_P_SE, _P_EXECUTIVE, _P_S), ("mpv",), "mpv",
             extra_aliases=("806",))

PARTNER = _van("Partner", "partner", ("partner",),
               (_g("mk1", "Mk1", 1996, 2008, *_mk(1)), _g("mk2", "Mk2", 2008, 2018, *_mk(2)), _g("mk3", "Mk3", 2018, 2026, *_mk(3))),
               (_t("S", "partner s", tier=1), _t("SE", tier=2), _t("Professional", tier=2), _t("Asphalt", tier=4),
                _t("Crew Van", "crew van", tier=2), _t("Grip", tier=3), _t("Sport", tier=4)),
               excludes=("partner tepee", "tepee", "rifter"))
PARTNER_TEPEE = _m("Partner Tepee", "partner-tepee", ("partner tepee", "tepee", "partner combi"),
                   (_g("mk1", "Combi", 1998, 2008, "combi"), _g("mk2", "Tepee", 2008, 2018, *_mk(2))),
                   (_P_S, _P_SE, _P_ACTIVE, _P_ALLURE, _t("Outdoor", tier=3)), ("mpv",), "mpv")
RIFTER = _m("Rifter", "rifter", ("rifter",), (_g("mk1", "Rifter", 2019, 2026, *_mk(1)),),
            (_P_ACTIVE, _P_ALLURE, _P_STD_GT, _P_GT_LINE), ("mpv",), "mpv")
EXPERT = _van("Expert", "expert", ("expert",),
              (_g("mk1", "Mk1", 1996, 2007, *_mk(1)), _g("mk2", "Mk2", 2007, 2016, *_mk(2)), _g("mk3", "Mk3", 2016, 2026, *_mk(3))),
              (_t("S", "expert s", tier=1), _t("Professional", tier=2), _t("Asphalt", tier=4), _t("Sport", tier=4)),
              excludes=("expert tepee",))
BOXER = _van("Boxer", "boxer", ("boxer",),
             (_g("mk1", "Mk1", 1994, 2006, *_mk(1)), _g("mk2", "Mk2", 2006, 2026, *_mk(2), fl=2014)),
             (_t("S", "boxer s", tier=1), _t("Professional", tier=2), _t("Asphalt", tier=4)))
TRAVELLER = _m("Traveller", "traveller", ("traveller", "expert tepee"), (_g("mk1", "Traveller", 2016, 2026, *_mk(1)),),
               (_t("Active", tier=2), _t("Allure", tier=3), _t("Business", tier=2)), ("mpv",), "mpv")
BIPPER = _van("Bipper", "bipper", ("bipper",), (_g("mk1", "Bipper", 2008, 2017, *_mk(1)),),
              (_t("S", "bipper s", tier=1), _t("SE", tier=2), _t("Tepee", tier=3)))
ION = _m("iOn", "ion", ("ion", "i-on"), (_g("mk1", "iOn", 2011, 2020, *_mk(1), engines=(_e("iOn", None, "electric", 67),)),),
         (_t("iOn", "base", slug="base", tier=2),), ("hatchback",), "city")

PEUGEOT = Make("Peugeot", "peugeot", ("peugeot", "peugot", "peugeot sport", "puegeot", "peuguot", "pugeot", "peugeut"), (
    P106, P107, P108, P205, P206, P207, P208, P306, P307, P308, P405, P406, P407, P508, P2008, P3008, P5008, RCZ,
    P1007, P4007, P4008, P408, P607, P807, PARTNER, PARTNER_TEPEE, RIFTER, EXPERT, BOXER, TRAVELLER, BIPPER, ION,
))


# ---------------------------------------------------------------------------
# Citroen
# ---------------------------------------------------------------------------

_C_LX = _t("LX", tier=1)
_C_SX = _t("SX", tier=2)
_C_VSX = _t("VSX", tier=3)
_C_DESIRE = _t("Desire", tier=1)
_C_FORTE = _t("Forte", tier=2)
_C_FURIO = _t("Furio", tier=4)
_C_EXCLUSIVE = _t("Exclusive", tier=3)
_C_PLATINUM = _t("Platinum", tier=3)
_C_VT = _t("VT", tier=1)
_C_VTR_STD = _t("VTR", "vtr", tier=2, excludes=("vtr+", "vtr plus"))
_C_VTR_PLUS = _t("VTR+", "vtr+", "vtr plus", slug="vtr-plus", tier=3)
_C_VTX = _t("VTX", tier=3)
_C_RHYTHM = _t("Rhythm", tier=1)
_C_CODE = _t("Code", tier=2)
_C_DESIGN = _t("Design", tier=2)
_C_COOL = _t("Cool", tier=2)
_C_AIRPLAY = _t("Airplay", tier=2)
_C_SELECTION = _t("Selection", tier=3)
_C_EDITION = _t("Edition", tier=2)
_C_FEEL = _t("Feel", "feel", "feel plus", tier=2)
_C_FLAIR = _t("Flair", "flair", "flair plus", tier=3)
_C_TOUCH = _t("Touch", tier=1)
_C_SHINE = _t("Shine", "shine", "shine plus", "shine+", tier=3)
_C_SENSE = _t("Sense", "sense", "sense plus", tier=2)
_C_ORIGINS = _t("Origins", tier=3)
_C_C_SERIES = _t("C-Series", "c-series", "c series", "cseries", tier=3)
_C_YOU = _t("You", "you!", "you", tier=1)
_C_PLUS = _t("Plus", "plus", tier=2, excludes=("vtr plus", "shine plus", "feel plus", "flair plus", "sense plus"))
_C_MAX = _t("Max", "max", tier=3)
_C_BLACK = _t("Black Edition", "black edition", tier=3)

SAXO = _m("Saxo", "saxo", ("saxo",), (_g("mk1", "Saxo", 1996, 2004, *_mk(1), "phase 2", fl=1999, engines=(
    _e("1.1", 1124, "petrol", 60, "1.1"), _e("1.4", 1360, "petrol", 75, "1.4"), _e("1.5 D", 1527, "diesel", 57, "1.5d"))),),
    (_C_DESIRE, _C_FORTE, _C_FURIO, _C_EXCLUSIVE, _t("West Coast", "west coast", tier=2), _t("East Coast", "east coast", tier=2),
     _t("Open", tier=1), _t("Image", tier=1), _t("Spree", tier=1), _t("Debut", tier=1), _t("Ice", tier=2),
     _t("Equinox", tier=2), _t("SX", tier=2),
     _p("VTR", "vtr", perf="warm", excludes=("vts",), engines=(_e("1.6 8v VTR", 1587, "petrol", 100, "1.6 8v"),)),
     _p("VTS", "vts", "vts 16v", engines=(_e("1.6 16v VTS", 1587, "petrol", 120, "1.6 16v"),))),
    ("hatchback",), "supermini")

XSARA = _m("Xsara", "xsara", ("xsara",), (_g("mk1", "Xsara", 1997, 2005, *_mk(1), fl=2000, engines=(
    _e("1.4", 1360, "petrol", 75, "1.4"), _e("1.6 16v", 1587, "petrol", 110, "1.6"), _e("2.0 HDi", 1997, "diesel", 90, "2.0 hdi"))),),
    (_C_LX, _C_SX, _C_DESIRE, _C_FORTE, _C_FURIO, _C_EXCLUSIVE, _t("Graduate", tier=2), _t("Icon", tier=2),
     _t("Elation", tier=2), _t("Equinox", tier=2),
     _p("VTR", "vtr", perf="warm", excludes=("vts",), engines=(_e("1.6 VTR", 1587, "petrol", 110, "1.6"), _e("2.0 8v VTR", 1998, "petrol", 136, "2.0"))),
     _p("VTS", "vts", "vts 16v", engines=(_e("2.0 16v VTS", 1998, "petrol", 167, "2.0 16v"),))),
    ("hatchback", "coupe", "estate"), "small-family", excludes=("xsara picasso", "picasso"))

XSARA_PICASSO = _m("Xsara Picasso", "xsara-picasso", ("xsara picasso", "picasso"),
                   (_g("mk1", "Xsara Picasso", 1999, 2010, *_mk(1), fl=2004),),
                   (_C_LX, _C_SX, _C_DESIRE, _C_FORTE, _C_EXCLUSIVE, _C_VTX, _C_VTR_STD, _C_PLATINUM, _t("Elation", tier=2)),
                   ("mpv",), "mpv")

C1 = _m("C1", "c1", ("c1",), (
    _g("mk1", "Mk1", 2005, 2014, *_mk(1), fl=2012, engines=(_e("1.0", 998, "petrol", 68, "1.0"), _e("1.4 HDi", 1398, "diesel", 54, "1.4 hdi"))),
    _g("mk2", "Mk2", 2014, 2022, *_mk(2), engines=(_e("1.0 VTi", 998, "petrol", 72, "1.0"), _e("1.2 PureTech", 1199, "petrol", 82, "1.2")))),
    (_t("Vibe", tier=1), _C_RHYTHM, _C_CODE, _C_EDITION, _t("Splash", tier=2), _C_VTR_STD, _C_VTR_PLUS, _C_FEEL, _C_FLAIR,
     _C_FURIO, _t("Airscape", tier=3), _C_SHINE, _C_PLATINUM, _t("Urban Ride", "urban ride", tier=3), _C_ORIGINS, _C_TOUCH,
     _t("Air", "c1 air", tier=2)),
    ("hatchback",), "city")

C2 = _m("C2", "c2", ("c2",), (_g("mk1", "C2", 2003, 2009, *_mk(1), fl=2008, engines=(
    _e("1.1", 1124, "petrol", 60, "1.1"), _e("1.4", 1360, "petrol", 75, "1.4"), _e("1.4 HDi", 1398, "diesel", 68, "1.4 hdi"))),),
    (_t("L", "c2 l", tier=1), _t("LX", tier=1), _C_CODE, _C_DESIGN, _C_FURIO, _C_RHYTHM, _C_COOL,
     _t("Loop", tier=2), _t("Zenith", tier=2), _t("Stop & Start", "stop & start", "stop and start", tier=2),
     _t("GT", "c2 gt", tier=3),
     _p("VTR", "vtr", perf="warm", excludes=("vts",), engines=(_e("1.6 16v VTR", 1587, "petrol", 110, "1.6"),)),
     _p("VTS", "vts", engines=(_e("1.6 16v VTS", 1587, "petrol", 125, "1.6 16v"),))),
    ("hatchback",), "supermini")

C3 = _m("C3", "c3", ("c3",), (
    _g("mk1", "Mk1", 2002, 2009, *_mk(1), fl=2005, engines=(
        _e("1.1", 1124, "petrol", 60, "1.1"), _e("1.4", 1360, "petrol", 75, "1.4"), _e("1.6 16v", 1587, "petrol", 110, "1.6"),
        _e("1.4 HDi", 1398, "diesel", 68, "1.4 hdi"))),
    _g("mk2", "Mk2", 2009, 2016, *_mk(2), fl=2013, engines=(
        _e("1.0 VTi", 999, "petrol", 68, "1.0"), _e("1.2 PureTech", 1199, "petrol", 82, "1.2"), _e("1.4 VTi", 1397, "petrol", 95, "1.4"),
        _e("1.6 VTi", 1598, "petrol", 120, "1.6"), _e("1.4 HDi", 1398, "diesel", 70, "1.4 hdi"), _e("1.6 e-HDi", 1560, "diesel", 92, "1.6 hdi"))),
    _g("mk3", "Mk3", 2017, 2024, *_mk(3), fl=2020, engines=(
        _e("1.2 PureTech 82", 1199, "petrol", 82, "puretech 82"), _e("1.2 PureTech 110", 1199, "petrol", 110, "puretech 110"),
        _e("1.5 BlueHDi", 1499, "diesel", 100, "1.5 bluehdi"), _e("1.6 BlueHDi", 1560, "diesel", 100, "1.6 bluehdi"))),
    _g("mk4", "Mk4", 2024, 2026, *_mk(4), engines=(_e("e-C3", None, "electric", 113, "e-c3", "electric"),
                                                  _e("1.2 Hybrid", 1199, "hybrid", 110, "hybrid")))),
    (_C_LX, _C_SX, _C_DESIRE, _C_EXCLUSIVE, _C_RHYTHM, _C_COOL, _C_CODE, _C_DESIGN, _C_VT, _C_VTR_STD, _C_VTR_PLUS,
     _C_AIRPLAY, _C_FURIO, _C_PLATINUM, _C_SELECTION, _C_EDITION, _C_FEEL, _C_FLAIR, _C_SHINE, _C_TOUCH, _C_ORIGINS,
     _C_BLACK, _C_MAX, _C_PLUS, _C_YOU, _C_C_SERIES, _C_SENSE, _t("Exclusive Plus", "exclusive plus", tier=3)),
    ("hatchback",), "supermini",
    excludes=("c3 aircross", "c3 picasso", "c3 pluriel", "aircross", "picasso", "pluriel"))

C3_PLURIEL = _m("C3 Pluriel", "c3-pluriel", ("c3 pluriel", "pluriel"), (_g("mk1", "Pluriel", 2003, 2010, *_mk(1)),),
                (_C_LX, _C_CODE, _t("Charleston", tier=3)), ("convertible",), "supermini")
C3_PICASSO = _m("C3 Picasso", "c3-picasso", ("c3 picasso",), (_g("mk1", "C3 Picasso", 2009, 2017, *_mk(1), fl=2013),),
                (_C_VT, _C_VTR_STD, _C_VTR_PLUS, _C_EXCLUSIVE, _C_PLATINUM, _C_SELECTION, _C_EDITION, _C_FEEL, _C_FLAIR,
                 _t("Code", tier=2)), ("mpv",), "mpv")
C3_AIRCROSS = _m("C3 Aircross", "c3-aircross", ("c3 aircross",),
                 (_g("mk1", "Mk1", 2017, 2024, *_mk(1), fl=2021), _g("mk2", "Mk2", 2024, 2026, *_mk(2))),
                 (_C_TOUCH, _C_FEEL, _C_FLAIR, _C_SENSE, _C_SHINE, _C_ORIGINS, _C_C_SERIES, _C_MAX, _C_PLUS, _C_YOU,
                  _t("Rip Curl", "rip curl", tier=3)), ("suv",), "suv")

C4 = _m("C4", "c4", ("c4", "e-c4"), (
    _g("mk1", "Mk1", 2004, 2010, *_mk(1), fl=2008, engines=(
        _e("1.4 16v", 1360, "petrol", 90, "1.4"), _e("1.6 16v", 1587, "petrol", 110, "1.6"), _e("2.0 16v", 1997, "petrol", 143, "2.0"),
        _e("1.6 HDi", 1560, "diesel", 110, "1.6 hdi"), _e("2.0 HDi", 1997, "diesel", 136, "2.0 hdi"))),
    _g("mk2", "Mk2", 2010, 2018, *_mk(2), fl=2015, engines=(
        _e("1.6 VTi", 1598, "petrol", 120, "1.6 vti"), _e("1.6 THP", 1598, "petrol", 156, "thp"),
        _e("1.2 PureTech", 1199, "petrol", 130, "1.2"), _e("1.6 HDi", 1560, "diesel", 110, "1.6 hdi"),
        _e("2.0 HDi", 1997, "diesel", 150, "2.0 hdi"))),
    _g("mk3", "Mk3", 2020, 2026, *_mk(3), fl=2024, engines=(
        _e("1.2 PureTech", 1199, "petrol", 130, "1.2"), _e("1.5 BlueHDi", 1499, "diesel", 130, "bluehdi"),
        _e("e-C4", None, "electric", 136, "e-c4", "electric")))),
    (_C_LX, _C_SX, _C_VT, _C_VTR_STD, _C_VTR_PLUS, _C_EXCLUSIVE, _C_PLATINUM, _C_SELECTION, _C_EDITION, _C_FEEL, _C_FLAIR,
     _C_SENSE, _C_SHINE, _C_BLACK, _t("Coupe", "c4 coupe", tier=3), _t("Code", tier=2), _t("By Loeb", "by loeb", "loeb", tier=4),
     _p("VTS", "vts", gens=("mk1",), engines=(_e("2.0 16v VTS", 1997, "petrol", 180, "2.0 16v"), _e("2.0 HDi VTS", 1997, "diesel", 136, "2.0 hdi")))),
    ("hatchback", "coupe"), "small-family",
    excludes=("c4 picasso", "grand c4", "c4 cactus", "cactus", "c4 aircross", "spacetourer", "c4 x", "c4x", "picasso"))

C4_PICASSO = _m("C4 Picasso", "c4-picasso", ("c4 picasso", "grand c4 picasso", "c4 spacetourer", "grand c4 spacetourer", "grand picasso"),
                (_g("mk1", "Mk1", 2006, 2013, *_mk(1), fl=2010), _g("mk2", "Mk2", 2013, 2018, *_mk(2), fl=2016),
                 _g("spacetourer", "SpaceTourer", 2018, 2022, "spacetourer")),
                (_C_VTR_STD, _C_VTR_PLUS, _C_EXCLUSIVE, _C_PLATINUM, _C_SELECTION, _C_EDITION, _C_FEEL, _C_FLAIR, _C_TOUCH,
                 _C_SHINE, _t("Exclusive+", "exclusive+", "exclusive plus", tier=3)), ("mpv",), "mpv")
C4_CACTUS = _m("C4 Cactus", "c4-cactus", ("c4 cactus", "cactus"), (_g("mk1", "Cactus", 2014, 2020, *_mk(1), fl=2018),),
               (_C_TOUCH, _C_FEEL, _C_FLAIR, _C_SENSE, _C_SHINE, _t("Rip Curl", "rip curl", tier=3), _C_ORIGINS),
               ("hatchback",), "small-family")
C4_AIRCROSS = _m("C4 Aircross", "c4-aircross", ("c4 aircross",), (_g("mk1", "C4 Aircross", 2012, 2017, *_mk(1)),),
                 (_C_VTR_PLUS, _C_EXCLUSIVE, _C_SELECTION), ("suv",), "suv")
C4_X = _m("C4 X", "c4-x", ("c4 x", "c4x", "e-c4 x"), (_g("mk1", "C4 X", 2023, 2026, *_mk(1)),),
          (_C_SENSE, _C_SHINE, _C_FEEL), ("saloon",), "small-family")

C5 = _m("C5", "c5", ("c5",), (
    _g("mk1", "Mk1", 2001, 2008, *_mk(1), fl=2004), _g("mk2", "Mk2", 2008, 2017, *_mk(2), engines=(
        _e("2.0 HDi", 1997, "diesel", 163, "2.0 hdi"), _e("2.2 HDi", 2179, "diesel", 200, "2.2 hdi"),
        _e("3.0 V6 HDi", 2993, "diesel", 240, "3.0 hdi"), _e("1.6 THP", 1598, "petrol", 156, "thp")))),
    (_C_LX, _C_SX, _C_DESIRE, _C_VTR_STD, _C_VTR_PLUS, _C_VTX, _C_EXCLUSIVE, _C_PLATINUM, _C_SELECTION, _C_EDITION,
     _t("Tourer", "tourer", "crosstourer", tier=3)),
    ("saloon", "hatchback", "estate"), "family", excludes=("c5 aircross", "aircross", "c5 x", "c5x"))
C5_AIRCROSS = _m("C5 Aircross", "c5-aircross", ("c5 aircross",), (_g("mk1", "Mk1", 2019, 2026, *_mk(1), fl=2022),),
                 (_C_FEEL, _C_FLAIR, _C_SENSE, _C_SHINE, _C_ORIGINS, _C_C_SERIES, _C_MAX, _C_PLUS, _C_YOU),
                 ("suv",), "suv")
C5_X = _m("C5 X", "c5-x", ("c5 x", "c5x"), (_g("mk1", "C5 X", 2022, 2026, *_mk(1)),),
          (_C_SENSE, _C_SHINE, _C_FLAIR), ("estate",), "family")
C6 = _m("C6", "c6", ("c6",), (_g("mk1", "C6", 2006, 2012, *_mk(1)),),
        (_t("Lignage", tier=3), _C_EXCLUSIVE, _C_PLATINUM), ("saloon",), "exec")
C8 = _m("C8", "c8", ("c8",), (_g("mk1", "C8", 2002, 2008, *_mk(1)),), (_C_LX, _C_SX, _C_EXCLUSIVE, _C_VTX), ("mpv",), "mpv")
XANTIA = _m("Xantia", "xantia", ("xantia",), (_g("mk1", "Xantia", 1993, 2001, *_mk(1), fl=1998),),
            (_C_LX, _C_SX, _C_VSX, _C_EXCLUSIVE, _C_DESIRE, _C_FORTE, _t("Dimension", tier=2),
             _p("Activa", "activa", perf="warm", engines=(_e("2.0 16v Activa", 1998, "petrol", 150, "2.0 16v"),
                                                          _e("3.0 V6 Activa", 2946, "petrol", 190, "3.0 v6")))),
            ("hatchback", "estate"), "family")
ZX = _m("ZX", "zx", ("zx",), (_g("mk1", "ZX", 1991, 1998, *_mk(1)),),
        (_t("Reflex", tier=1), _t("Aura", tier=2), _t("Avantage", tier=1), _t("Furio", tier=4),
         _p("Volcane", "volcane", perf="warm", engines=(_e("1.9 Volcane", 1905, "petrol", 122),)),
         _p("16v", "zx 16v", slug="16v", engines=(_e("2.0 16v", 1998, "petrol", 155),))),
        ("hatchback",), "small-family")
AX = _m("AX", "ax", ("ax",), (_g("mk1", "AX", 1987, 1998, *_mk(1)),),
        (_t("10E", "10e", tier=1), _t("Forte", tier=2), _t("Debut", tier=1), _t("Spree", tier=1),
         _p("GT", "gt", "ax gt", engines=(_e("1.4 GT", 1360, "petrol", 85),)),
         _p("GTi", "gti", "ax gti", engines=(_e("1.4 GTi", 1360, "petrol", 100),))),
        ("hatchback",), "supermini")
BX = _m("BX", "bx", ("bx",), (_g("mk1", "BX", 1985, 1994, *_mk(1)),),
        (_t("TGE", tier=1), _t("TZD", tier=2), _t("TZI", tier=2),
         _p("GTi", "gti", "gti 16v", engines=(_e("1.9 GTi", 1905, "petrol", 125), _e("1.9 16v", 1905, "petrol", 160)))),
        ("hatchback", "estate"), "family")

_DS_CLASSIC_TRIMS = (
    _t("DStyle", "dstyle", "d style", "dstyle plus", "dstyle nav", tier=2),
    _t("DSport", "dsport", "d sport", "dsport plus", "dsport nav", tier=3),
    _t("DSign", "dsign", "d sign", tier=1), _t("Elle", tier=3),
    _t("Prestige", tier=3), _t("Black Lezard", "black lezard", tier=3), _t("Ultra Prestige", "ultra prestige", tier=3),
)

CIT_DS3 = _m("DS3", "ds3", ("ds3", "ds 3"), (_g("mk1", "DS3 (Citroen)", 2010, 2015, *_mk(1), fl=2014, engines=(
    _e("1.6 VTi", 1598, "petrol", 120, "1.6 vti"), _e("1.6 THP", 1598, "petrol", 156, "thp 155", "1.6 thp"),
    _e("1.2 PureTech", 1199, "petrol", 82, "1.2"), _e("1.6 e-HDi", 1560, "diesel", 92, "1.6 hdi"))),),
    _DS_CLASSIC_TRIMS + (
        _t("Cabrio", "cabrio", "cabriolet", tier=3),
        _p("Racing", "racing", "ds3 racing", engines=(_e("1.6 THP Racing", 1598, "petrol", 207, "thp 207"),))),
    ("hatchback", "convertible"), "supermini")
CIT_DS4 = _m("DS4", "ds4", ("ds4", "ds 4"), (_g("mk1", "DS4 (Citroen)", 2011, 2015, *_mk(1)),),
             _DS_CLASSIC_TRIMS, ("hatchback",), "small-family")
CIT_DS5 = _m("DS5", "ds5", ("ds5", "ds 5"), (_g("mk1", "DS5 (Citroen)", 2012, 2015, *_mk(1), engines=(
    _e("2.0 HDi", 1997, "diesel", 163, "2.0 hdi"), _e("1.6 THP", 1598, "petrol", 200, "thp"),
    _e("Hybrid4", 1997, "hybrid", 200, "hybrid4"))),), _DS_CLASSIC_TRIMS, ("hatchback",), "family")

BERLINGO = _van("Berlingo", "berlingo", ("berlingo",),
                (_g("mk1", "Mk1 (M49)", 1996, 2008, *_mk(1), "m49", fl=2002), _g("mk2", "Mk2", 2008, 2018, *_mk(2), fl=2012),
                 _g("mk3", "Mk3", 2018, 2026, *_mk(3))),
                (_t("X", "berlingo x", tier=1), _t("LX", tier=1), _t("Enterprise", tier=2), _t("Driver", tier=3),
                 _t("Worker", tier=3), _t("Multispace", "multispace", tier=2), _C_VTR_STD, _C_FEEL, _C_FLAIR,
                 _t("XTR", tier=3), _t("Plus", "berlingo plus", tier=2)),
                excludes=())
DISPATCH = _van("Dispatch", "dispatch", ("dispatch",),
                (_g("mk1", "Mk1", 1996, 2006, *_mk(1)), _g("mk2", "Mk2", 2007, 2016, *_mk(2)), _g("mk3", "Mk3", 2016, 2026, *_mk(3))),
                (_t("X", "dispatch x", tier=1), _t("Enterprise", tier=2), _t("Driver", tier=3), _t("Worker", tier=3)))
RELAY = _van("Relay", "relay", ("relay",),
             (_g("mk1", "Mk1", 1994, 2006, *_mk(1)), _g("mk2", "Mk2", 2006, 2026, *_mk(2), fl=2014)),
             (_t("X", "relay x", tier=1), _t("Enterprise", tier=2), _t("Driver", tier=3)))
NEMO = _van("Nemo", "nemo", ("nemo",), (_g("mk1", "Nemo", 2008, 2017, *_mk(1)),),
            (_t("X", "nemo x", tier=1), _t("LX", tier=2), _t("Enterprise", tier=2), _t("Multispace", tier=2)))
SPACETOURER = _m("SpaceTourer", "spacetourer", ("spacetourer", "space tourer"), (_g("mk1", "SpaceTourer", 2016, 2026, *_mk(1)),),
                 (_C_FEEL, _C_FLAIR, _t("Business", tier=2)), ("mpv",), "mpv", excludes=("c4 spacetourer",))
AMI = _m("Ami", "ami", ("ami",), (_g("mk1", "Ami", 2021, 2026, *_mk(1), engines=(_e("Ami", None, "electric", None),)),),
         (_t("Ami", "base", slug="base", tier=1), _t("Pop", tier=2)), ("hatchback",), "city")
SYNERGIE = _m("Synergie", "synergie", ("synergie",), (_g("mk1", "Synergie", 1995, 2002, *_mk(1)),),
              (_C_SX, _C_VSX, _C_EXCLUSIVE), ("mpv",), "mpv")

CITROEN = Make("Citroen", "citroen", ("citroen", "citroën", "citreon", "citroen ds"), (
    SAXO, XSARA, XSARA_PICASSO, C1, C2, C3, C3_PLURIEL, C3_PICASSO, C3_AIRCROSS, C4, C4_PICASSO, C4_CACTUS,
    C4_AIRCROSS, C4_X, C5, C5_AIRCROSS, C5_X, C6, C8, XANTIA, ZX, AX, BX, CIT_DS3, CIT_DS4, CIT_DS5, BERLINGO,
    DISPATCH, RELAY, NEMO, SPACETOURER, SYNERGIE, AMI,
))


# ---------------------------------------------------------------------------
# DS
# ---------------------------------------------------------------------------

_PERF_LINE = ("performance line", "performance line+", "performance line plus", "perf line")
_DS_TRIMS = (
    _t("Elegance", tier=2), _t("Chic", tier=2), _t("Connected Chic", "connected chic", tier=2),
    _t("Performance Line", *_PERF_LINE, tier=4), _t("Prestige", tier=3, excludes=("ultra prestige",)),
    _t("Ultra Prestige", "ultra prestige", tier=3), _t("Opera", tier=3), _t("Rivoli", tier=3),
    _t("La Premiere", "la premiere", "la première", tier=3), _t("Bastille", "bastille", "bastille+", tier=2),
    _t("Pallas", tier=3), _t("Etoile", "etoile", "étoile", tier=3), _t("Antoine de Saint Exupery", "saint exupery", tier=3),
    _t("Crossback", "crossback", tier=3), _t("DStyle", "dstyle", "d style", tier=2), _t("DSport", "dsport", "d sport", tier=3),
)

DS_3 = _m("DS 3", "ds-3", ("ds 3", "ds3", "ds-3"), (_g("mk1", "DS 3", 2015, 2019, *_mk(1)),),
          _DS_TRIMS + (_t("Cabrio", "cabrio", "cabriolet", tier=3),
                       _p("Performance", "performance", "performance black", "ds 3 performance", excludes=_PERF_LINE,
                          engines=(_e("1.6 THP Performance", 1598, "petrol", 208, "thp 208"),))),
          ("hatchback", "convertible"), "supermini", excludes=("crossback",))
DS_3_CROSSBACK = _m("DS 3 Crossback", "ds-3-crossback", ("ds 3 crossback", "ds3 crossback", "ds 3 e-tense"),
                    (_g("mk1", "DS 3 Crossback / DS 3", 2019, 2026, *_mk(1), fl=2023, engines=(
                        _e("1.2 PureTech", 1199, "petrol", 130, "puretech"), _e("E-Tense", None, "electric", 136, "e-tense", "electric"))),),
                    _DS_TRIMS, ("suv",), "suv")
DS_4 = _m("DS 4", "ds-4", ("ds 4", "ds4", "ds-4", "ds 4 crossback", "ds4 crossback"),
          (_g("mk1", "DS 4", 2015, 2018, *_mk(1)), _g("mk2", "DS 4 (2021)", 2021, 2026, *_mk(2))),
          _DS_TRIMS, ("hatchback",), "small-family")
DS_5 = _m("DS 5", "ds-5", ("ds 5", "ds5", "ds-5"), (_g("mk1", "DS 5", 2015, 2018, *_mk(1)),), _DS_TRIMS, ("hatchback",), "family")
DS_7 = _m("DS 7", "ds-7", ("ds 7", "ds7", "ds-7", "ds 7 crossback", "ds7 crossback"),
          (_g("mk1", "DS 7", 2018, 2026, *_mk(1), fl=2022, engines=(
              _e("1.6 PureTech", 1598, "petrol", 225, "puretech 225"), _e("2.0 BlueHDi", 1997, "diesel", 180, "bluehdi"),
              _e("E-Tense 4x4 300", 1598, "plugin-hybrid", 300, "e-tense 300"), _e("E-Tense 4x4 360", 1598, "plugin-hybrid", 360, "e-tense 360"))),),
          _DS_TRIMS, ("suv",), "suv")
DS_9 = _m("DS 9", "ds-9", ("ds 9", "ds9"), (_g("mk1", "DS 9", 2021, 2026, *_mk(1)),), _DS_TRIMS, ("saloon",), "exec")

DS = Make("DS", "ds", ("ds", "ds automobiles"), (DS_3, DS_3_CROSSBACK, DS_4, DS_5, DS_7, DS_9))


# ---------------------------------------------------------------------------
# Renault
# ---------------------------------------------------------------------------

_RS_LINE = ("rs line", "rs-line", "r.s. line", "r s line", "rsline")
_RS_EXCL = _RS_LINE + ("gt line", "gt-line")

_R_AUTHENTIQUE = _t("Authentique", tier=1)
_R_EXPRESSION = _t("Expression", "expression", tier=1, excludes=("expression+", "expression plus"))
_R_EXPRESSION_PLUS = _t("Expression+", "expression+", "expression plus", slug="expression-plus", tier=2)
_R_EXTREME = _t("Extreme", tier=2)
_R_DYNAMIQUE = _t("Dynamique", "dynamique", "dynamique nav", "dynamique tomtom", "dynamique medianav",
                  tier=2, excludes=("dynamique s",))
_R_DYNAMIQUE_S = _t("Dynamique S", "dynamique s", "dynamique s nav", "dynamique s medianav", tier=3)
_R_PRIVILEGE = _t("Privilege", "privilege", "privilège", tier=3)
_R_INITIALE = _t("Initiale", "initiale", "initiale paris", tier=3)
_R_ICONIC = _t("Iconic", tier=3)
_R_SIGNATURE = _t("Signature", "signature", "signature nav", "signature s nav", tier=3)
_R_PLAY = _t("Play", tier=1)
_R_ZEN = _t("Zen", tier=2)
_R_INTENS = _t("Intens", tier=3)
_R_TECHNO = _t("Techno", tier=3)
_R_EVOLUTION = _t("Evolution", tier=2)
_R_ENGINEERED = _t("Engineered", tier=4)
_R_ESPRIT_ALPINE = _t("Esprit Alpine", "esprit alpine", tier=4)
_R_RS_LINE = _t("RS Line", *_RS_LINE, tier=4)
_R_GT_LINE = _t("GT Line", *_GT_LINE, tier=4)
_R_S_EDITION = _t("S Edition", "s edition", tier=4)
_R_LIMITED = _t("Limited", "limited", "limited nav", tier=2)
_R_CAMPUS = _t("Campus", tier=1)
_R_FREEWAY = _t("Freeway", tier=1)
_R_BILLABONG = _t("Billabong", tier=3)
_R_OASIS = _t("Oasis", tier=2)
_R_RIPCURL = _t("Rip Curl", "rip curl", "ripcurl", tier=3)
_R_RT = _t("RT", tier=2)
_R_RN = _t("RN", tier=1)
_R_RXE = _t("RXE", tier=3)
_R_ALIZE = _t("Alize", "alize", "alizé", tier=2)
_R_IMUSIC = _t("I-Music", "i-music", "i music", tier=2)
_R_GT = _t("GT", "gt", "gt 120", "gt 205", "gt 220", tier=3, perf="warm", excludes=_GT_LINE + ("gt line",))
_R_URBAN_NIGHT = _t("Urban Night", "urban night", tier=3)
_R_EDITION = _t("Edition One", "edition one", tier=3)

CLIO = _m(
    "Clio", "clio", ("clio",),
    (
        _g("clio-1", "Clio I", 1991, 1998, "clio 1", "clio i", *_mk(1), fl=1996),
        _g("clio-2", "Clio II", 1998, 2006, "clio 2", "clio ii", *_mk(2), "x65", "phase 2", fl=2001, engines=(
            _e("1.2", 1149, "petrol", 60, "1.2"), _e("1.2 16v", 1149, "petrol", 75, "1.2 16v"), _e("1.4 16v", 1390, "petrol", 98, "1.4"),
            _e("1.6 16v", 1598, "petrol", 110, "1.6"), _e("1.5 dCi", 1461, "diesel", 65, "1.5 dci"))),
        _g("clio-3", "Clio III", 2005, 2012, "clio 3", "clio iii", *_mk(3), "x85", fl=2009, engines=(
            _e("1.2 16v", 1149, "petrol", 75, "1.2 16v"), _e("1.2 TCe", 1149, "petrol", 100, "tce 100"),
            _e("1.4 16v", 1390, "petrol", 98, "1.4"), _e("1.6 16v", 1598, "petrol", 110, "1.6"),
            _e("1.5 dCi", 1461, "diesel", 86, "1.5 dci"))),
        _g("clio-4", "Clio IV", 2013, 2019, "clio 4", "clio iv", *_mk(4), "x98", fl=2016, engines=(
            _e("0.9 TCe", 898, "petrol", 90, "0.9 tce", "tce 90"), _e("1.2 16v", 1149, "petrol", 75, "1.2 16v"),
            _e("1.2 TCe 120", 1197, "petrol", 120, "tce 120"), _e("1.5 dCi", 1461, "diesel", 90, "1.5 dci"))),
        _g("clio-5", "Clio V", 2019, 2026, "clio 5", "clio v", *_mk(5), "bja", fl=2023, engines=(
            _e("1.0 SCe", 999, "petrol", 65, "sce 65"), _e("1.0 TCe 90", 999, "petrol", 90, "tce 90"),
            _e("1.0 TCe 100", 999, "petrol", 100, "tce 100"), _e("1.3 TCe 130", 1332, "petrol", 130, "tce 130"),
            _e("1.5 dCi", 1461, "diesel", 85, "1.5 dci", "blue dci"), _e("E-Tech Hybrid", 1598, "hybrid", 145, "e-tech", "hybrid"))),
    ),
    (
        _R_RN, _R_RT, _R_RXE, _R_ALIZE, _R_AUTHENTIQUE, _R_EXPRESSION, _R_EXPRESSION_PLUS, _R_EXTREME, _R_DYNAMIQUE,
        _R_DYNAMIQUE_S, _R_PRIVILEGE, _R_INITIALE, _R_ICONIC, _R_SIGNATURE, _R_PLAY, _R_TECHNO, _R_EVOLUTION,
        _R_ENGINEERED, _R_ESPRIT_ALPINE, _R_RS_LINE, _R_GT_LINE, _R_S_EDITION, _R_LIMITED, _R_CAMPUS, _R_FREEWAY,
        _R_BILLABONG, _R_OASIS, _R_RIPCURL, _R_IMUSIC, _R_GT, _R_URBAN_NIGHT, _t("Sport", "clio sport", "sport 16v", tier=3),
        _t("Dynamique TomTom", "tomtom", tier=2), _t("Gordini", "gordini", tier=4, gens=("clio-3", "clio-4"),
                                                       excludes=("gordini 200", "gordini rs")),
        _p("16v", "clio 16v", "16 valve", "clio 1.8 16v", gens=("clio-1",), slug="16v", engines=(_e("1.8 16v", 1764, "petrol", 137, "1.8 16v"),)),
        _p("Williams", "williams", "clio williams", gens=("clio-1",), engines=(_e("2.0 16v Williams", 1998, "petrol", 150, "f7r"),)),
        _p("Renaultsport 172", "172", "rs 172", "rs172", "sport 172", "renaultsport 172", "172 cup", slug="rs-172",
           gens=("clio-2",), engines=(_e("2.0 16v 172", 1998, "petrol", 172, "f4r"),)),
        _p("Renaultsport 182", "182", "rs 182", "rs182", "sport 182", "renaultsport 182", "182 cup", slug="rs-182",
           gens=("clio-2",), excludes=("182 trophy", "trophy"), engines=(_e("2.0 16v 182", 1998, "petrol", 182, "f4r"),)),
        _p("Renaultsport 182 Trophy", "182 trophy", "trophy 182", "clio trophy", slug="rs-182-trophy", gens=("clio-2",),
           engines=(_e("2.0 16v 182", 1998, "petrol", 182, "f4r"),)),
        _p("V6", "v6", "clio v6", "v6 255", "v6 230", "renaultsport v6", gens=("clio-2",), perf="super", engines=(
            _e("3.0 V6 24v", 2946, "petrol", 230, "230", years=(2001, 2003)),
            _e("3.0 V6 24v", 2946, "petrol", 255, "255", years=(2003, 2005)))),
        _p("Renaultsport 197", "197", "rs 197", "rs197", "renaultsport 197", "sport 197", "197 cup", slug="rs-197",
           gens=("clio-3",), engines=(_e("2.0 16v 197", 1998, "petrol", 197, "f4r"),)),
        _p("Renaultsport 200", "rs 200", "rs200", "renaultsport 200", "200 cup", "200 turbo", "200 edc", "clio 200",
           "rs 200 edc", "200 raider", "gordini 200", "200 nav", "lux 200", slug="rs-200", gens=("clio-3", "clio-4"),
           engines=(_e("2.0 16v 200", 1998, "petrol", 200, "f4r", years=(2009, 2012)),
                    _e("1.6 Turbo 200 EDC", 1618, "petrol", 200, "1.6t", "1.6 turbo", years=(2013, 2018)))),
        _p("Renaultsport 220 Trophy", "220 trophy", "trophy 220", "rs 220", "rs220", "rs trophy", slug="rs-220-trophy",
           gens=("clio-4",), engines=(_e("1.6 Turbo 220 EDC", 1618, "petrol", 220, "1.6t"),)),
        # a bare "RS" / "Renaultsport" with no number: a generic Renaultsport (any generation)
        _p("Renaultsport", "rs", "r s", "renaultsport", "renault sport", "clio rs", "rs cup", slug="renaultsport",
           gens=("clio-2", "clio-3", "clio-4"), excludes=("rs line", "r s line"), engines=(
               _e("2.0 16v Renaultsport", 1998, "petrol", 182, years=(2000, 2012)),
               _e("1.6 Turbo Renaultsport", 1618, "petrol", 200, years=(2013, 2019)))),
    ),
    ("hatchback", "estate"), "supermini", excludes=("clio van",),
)

_MEG_RS_EXCL = ("trophy-r", "trophy r")
MEGANE = _m(
    "Megane", "megane", ("megane", "mégane"),
    (
        _g("megane-1", "Megane I", 1996, 2002, "megane 1", "megane i", *_mk(1), "x64", fl=1999),
        _g("megane-2", "Megane II", 2002, 2009, "megane 2", "megane ii", *_mk(2), "x84", fl=2006, engines=(
            _e("1.4 16v", 1390, "petrol", 98, "1.4"), _e("1.6 16v", 1598, "petrol", 110, "1.6"), _e("2.0 16v", 1998, "petrol", 135, "2.0"),
            _e("1.5 dCi", 1461, "diesel", 86, "1.5 dci"), _e("1.9 dCi", 1870, "diesel", 130, "1.9 dci"))),
        _g("megane-3", "Megane III", 2008, 2016, "megane 3", "megane iii", *_mk(3), "x95", fl=2012, engines=(
            _e("1.6 16v", 1598, "petrol", 110, "1.6"), _e("1.2 TCe", 1197, "petrol", 115, "tce 115"),
            _e("1.4 TCe", 1397, "petrol", 130, "tce 130"), _e("1.5 dCi", 1461, "diesel", 110, "1.5 dci"),
            _e("1.9 dCi", 1870, "diesel", 130, "1.9 dci"), _e("1.6 dCi", 1598, "diesel", 130, "1.6 dci"))),
        _g("megane-4", "Megane IV", 2016, 2023, "megane 4", "megane iv", *_mk(4), "xfb", fl=2020, engines=(
            _e("1.2 TCe", 1197, "petrol", 130, "tce 130"), _e("1.3 TCe 140", 1332, "petrol", 140, "tce 140"),
            _e("1.6 TCe 205 GT", 1618, "petrol", 205, "tce 205"), _e("1.5 dCi", 1461, "diesel", 110, "1.5 dci"),
            _e("1.6 dCi", 1598, "diesel", 130, "1.6 dci"), _e("E-Tech Plug-in", 1598, "plugin-hybrid", 160, "e-tech plug-in"))),
    ),
    (
        _R_RN, _R_RT, _R_RXE, _R_ALIZE, _R_AUTHENTIQUE, _R_EXPRESSION, _R_EXPRESSION_PLUS, _R_EXTREME, _R_DYNAMIQUE,
        _R_DYNAMIQUE_S, _R_PRIVILEGE, _R_INITIALE, _R_ICONIC, _R_SIGNATURE, _R_PLAY, _R_TECHNO, _R_EVOLUTION,
        _R_ENGINEERED, _R_RS_LINE, _R_GT_LINE, _R_S_EDITION, _R_LIMITED, _R_CAMPUS, _R_IMUSIC, _R_GT, _R_OASIS,
        _R_URBAN_NIGHT, _t("Coupe-Cabriolet", "coupe cabriolet", "coupe-cabriolet", "cc", slug="cc", tier=3),
        _t("Sport", "megane sport", tier=3), _t("GT Nav", "gt nav", tier=3, perf="warm"),
        _p("Renaultsport 225", "225", "rs 225", "rs225", "renaultsport 225", "225 cup", "225 lux", "f1 team", slug="rs-225",
           gens=("megane-2",), excludes=("r26", "r26.r", "r26r"), engines=(_e("2.0 Turbo 225", 1998, "petrol", 225, "f4rt"),)),
        _p("Renaultsport 230 F1 Team R26", "r26", "rs r26", "230 r26", "f1 team r26", slug="r26", gens=("megane-2",),
           excludes=("r26.r", "r26r", "r26 r"), engines=(_e("2.0 Turbo 230", 1998, "petrol", 230, "f4rt"),)),
        _p("R26.R", "r26.r", "r26r", "r26 r", "r26-r", slug="r26-r", gens=("megane-2",), engines=(
            _e("2.0 Turbo 230 R26.R", 1998, "petrol", 230, "f4rt"),)),
        _p("Renaultsport 250", "250", "rs 250", "rs250", "renaultsport 250", "250 cup", "250 lux", slug="rs-250",
           gens=("megane-3",), engines=(_e("2.0 Turbo 250", 1998, "petrol", 250, "f4rt"),)),
        _p("Renaultsport 265", "265", "rs 265", "rs265", "renaultsport 265", "265 cup", "265 lux", "red bull rb7",
           "red bull rb8", "rb7", "rb8", slug="rs-265", gens=("megane-3",), excludes=("275",) + _MEG_RS_EXCL,
           engines=(_e("2.0 Turbo 265", 1998, "petrol", 265, "f4rt"),)),
        _p("Renaultsport 275 Trophy", "275 trophy", "trophy 275", "rs 275", "rs275", "275", slug="rs-275-trophy",
           gens=("megane-3",), excludes=_MEG_RS_EXCL, engines=(_e("2.0 Turbo 275", 1998, "petrol", 275, "f4rt"),)),
        _p("Trophy-R", "trophy-r", "trophy r", "rs trophy-r", "275 trophy-r", "300 trophy-r", slug="trophy-r",
           gens=("megane-3", "megane-4"), perf="super", engines=(
               _e("2.0 Turbo 275 Trophy-R", 1998, "petrol", 275, "f4rt", years=(2014, 2015)),
               _e("1.8 Turbo 300 Trophy-R", 1798, "petrol", 300, "1.8 tce", years=(2019, 2020)))),
        _p("RS 280", "rs 280", "rs280", "280", "rs 280 cup", "280 cup", "rs 280 lux", slug="rs-280", gens=("megane-4",),
           engines=(_e("1.8 TCe 280", 1798, "petrol", 280, "1.8 tce"),)),
        _p("RS 300 Trophy", "300 trophy", "trophy 300", "rs 300", "rs300", "rs trophy", "trophy edc", slug="rs-300-trophy",
           gens=("megane-4",), excludes=_MEG_RS_EXCL, engines=(_e("1.8 TCe 300", 1798, "petrol", 300, "1.8 tce"),)),
        _p("Renaultsport", "rs", "r s", "renaultsport", "renault sport", "megane rs", "rs cup", slug="renaultsport",
           gens=("megane-2", "megane-3", "megane-4"), excludes=("rs line", "r s line"), engines=(
               _e("2.0 Turbo Renaultsport", 1998, "petrol", 250, years=(2004, 2016)),
               _e("1.8 TCe Renaultsport", 1798, "petrol", 280, years=(2018, 2023)))),
    ),
    ("hatchback", "estate", "saloon", "coupe", "convertible"), "small-family",
    excludes=("scenic", "megane scenic", "e-tech electric", "etech electric", "megane e-tech electric"),
)

MEGANE_E_TECH = _m("Megane E-Tech", "megane-e-tech", ("megane e-tech electric", "e-tech electric", "etech electric"),
                   (_g("mk1", "Megane E-Tech", 2022, 2026, *_mk(1), engines=(_e("EV60", None, "electric", 220, "ev60"),)),),
                   (_t("Equilibre", tier=2), _t("Techno", tier=3), _R_ICONIC, _R_ESPRIT_ALPINE,
                    _t("Launch Edition", "launch edition", tier=3)), ("suv",), "suv")

TWINGO = _m(
    "Twingo", "twingo", ("twingo",),
    (_g("mk2", "Twingo II", 2007, 2014, "twingo 2", "twingo ii", *_mk(2), "x44", fl=2012, engines=(
        _e("1.2", 1149, "petrol", 60, "1.2"), _e("1.2 16v", 1149, "petrol", 75, "1.2 16v"), _e("1.2 TCe", 1149, "petrol", 100, "tce 100"),
        _e("1.5 dCi", 1461, "diesel", 85, "1.5 dci"))),
     _g("mk3", "Twingo III", 2014, 2019, "twingo 3", "twingo iii", *_mk(3), "x07", fl=2019, engines=(
         _e("1.0 SCe", 999, "petrol", 70, "sce 70"), _e("0.9 TCe", 898, "petrol", 90, "0.9 tce", "tce 90"),
         _e("Twingo Electric", None, "electric", 82, "electric", "z.e.")))),
    (_R_EXPRESSION, _R_DYNAMIQUE, _R_EXTREME, _R_PRIVILEGE, _R_PLAY, _R_ICONIC, _R_SIGNATURE, _R_IMUSIC, _R_GT_LINE,
     _R_LIMITED, _R_URBAN_NIGHT, _t("Freeway", tier=1), _t("Gordini", "gordini", tier=4, excludes=("gordini rs", "gordini 133")),
     _t("Miss Sixty", "miss sixty", tier=3), _t("Vibes", tier=3), _t("GT", "gt", "twingo gt", tier=3, perf="warm", gens=("mk3",),
                                                                   excludes=_GT_LINE),
     _p("Renaultsport 133", "133", "rs 133", "rs133", "renaultsport 133", "133 cup", "gordini rs", "gordini 133",
        slug="rs-133", gens=("mk2",), engines=(_e("1.6 16v 133", 1598, "petrol", 133, "1.6 16v"),))),
    ("hatchback",), "city",
)

CAPTUR = _m("Captur", "captur", ("captur",),
            (_g("mk1", "Mk1", 2013, 2019, *_mk(1), "j87", fl=2017, engines=(
                _e("0.9 TCe", 898, "petrol", 90, "0.9 tce"), _e("1.2 TCe", 1197, "petrol", 120, "tce 120"),
                _e("1.5 dCi", 1461, "diesel", 90, "1.5 dci"))),
             _g("mk2", "Mk2", 2020, 2026, *_mk(2), "hjb", fl=2024, engines=(
                 _e("1.0 TCe", 999, "petrol", 90, "tce 90"), _e("1.3 TCe", 1332, "petrol", 140, "tce 140"),
                 _e("E-Tech Hybrid", 1598, "hybrid", 145, "e-tech hybrid"), _e("E-Tech Plug-in", 1598, "plugin-hybrid", 160, "e-tech plug-in")))),
            (_R_EXPRESSION, _R_EXPRESSION_PLUS, _R_DYNAMIQUE, _R_DYNAMIQUE_S, _R_SIGNATURE, _R_ICONIC, _R_PLAY, _R_TECHNO,
             _R_EVOLUTION, _R_ENGINEERED, _R_ESPRIT_ALPINE, _R_RS_LINE, _R_GT_LINE, _R_S_EDITION, _R_LIMITED, _R_URBAN_NIGHT,
             _t("Signature X", "signature x", tier=3), _t("Iconic Edition", "iconic edition", tier=3)),
            ("suv",), "suv")

KADJAR = _m("Kadjar", "kadjar", ("kadjar",), (_g("mk1", "Kadjar", 2015, 2022, *_mk(1), fl=2019),),
            (_R_EXPRESSION_PLUS, _R_DYNAMIQUE, _R_DYNAMIQUE_S, _R_SIGNATURE, _R_ICONIC, _R_PLAY, _R_GT_LINE, _R_S_EDITION,
             _R_LIMITED),
            ("suv",), "suv")

SCENIC = _m("Scenic", "scenic", ("scenic", "scénic", "grand scenic", "megane scenic"),
            (_g("mk1", "Scenic I", 1996, 2003, *_mk(1), fl=1999), _g("mk2", "Scenic II", 2003, 2009, *_mk(2), fl=2006),
             _g("mk3", "Scenic III", 2009, 2016, *_mk(3), fl=2012), _g("mk4", "Scenic IV", 2016, 2022, *_mk(4)),
             _g("mk5", "Scenic E-Tech", 2024, 2026, *_mk(5), "e-tech electric", engines=(_e("Scenic E-Tech", None, "electric", 220, "electric"),))),
            (_R_RT, _R_RXE, _R_ALIZE, _R_AUTHENTIQUE, _R_EXPRESSION, _R_EXPRESSION_PLUS, _R_DYNAMIQUE, _R_DYNAMIQUE_S,
             _R_PRIVILEGE, _R_SIGNATURE, _R_ICONIC, _R_TECHNO, _R_ESPRIT_ALPINE, _R_GT_LINE, _R_OASIS, _R_LIMITED,
             _t("Conquest", tier=3), _t("Bose", "bose", "bose edition", tier=3), _t("XMOD", "xmod", "x-mod", tier=3)),
            ("mpv",), "mpv")

ZOE = _m("Zoe", "zoe", ("zoe", "zoé"), (_g("mk1", "Zoe", 2013, 2024, *_mk(1), fl=2020, engines=(
    _e("Q210/R240 22kWh", None, "electric", 88, "22kwh", "q210", "r240"), _e("R90/Q90 41kWh", None, "electric", 92, "41kwh", "z.e. 40", "r90"),
    _e("R110 52kWh", None, "electric", 108, "r110", "52kwh"), _e("R135 52kWh", None, "electric", 135, "r135"))),),
    (_R_EXPRESSION, _R_DYNAMIQUE, _R_SIGNATURE,
     _R_ICONIC, _R_PLAY, _R_TECHNO, _R_EVOLUTION, _R_INTENS, _R_ZEN, _R_GT_LINE, _t("i Dynamique", "i dynamique", tier=2),
     _t("i Signature", "i signature", tier=3), _t("Iconic Nav", "iconic nav", tier=3)),
    ("hatchback",), "supermini")

LAGUNA = _m("Laguna", "laguna", ("laguna",),
            (_g("mk1", "Laguna I", 1994, 2001, *_mk(1), fl=1998), _g("mk2", "Laguna II", 2001, 2007, *_mk(2), fl=2005),
             _g("mk3", "Laguna III", 2007, 2015, *_mk(3), fl=2011)),
            (_R_RT, _R_RXE, _R_ALIZE, _R_AUTHENTIQUE, _R_EXPRESSION, _R_DYNAMIQUE, _R_PRIVILEGE, _R_INITIALE, _R_GT,
             _R_EXTREME, _t("Dynamique TomTom", "tomtom", tier=2), _t("Coupe", "laguna coupe", tier=3),
             _t("Monaco", tier=3), _t("Expression S", "expression s", tier=2)),
            ("hatchback", "estate", "coupe"), "family")

KOLEOS = _m("Koleos", "koleos", ("koleos",),
            (_g("mk1", "Koleos I", 2008, 2010, *_mk(1)), _g("mk2", "Koleos II", 2017, 2019, *_mk(2))),
            (_R_DYNAMIQUE, _R_DYNAMIQUE_S, _R_SIGNATURE, _R_EXPRESSION, _t("GT Line", *_GT_LINE, slug="gt-line", tier=4)),
            ("suv",), "suv")

ESPACE = _m("Espace", "espace", ("espace", "grand espace"),
            (_g("mk3", "Espace III", 1997, 2002, *_mk(3)), _g("mk4", "Espace IV", 2003, 2013, *_mk(4), fl=2006),
             _g("mk5", "Espace V", 2015, 2019, *_mk(5))),
            (_R_RXE, _R_AUTHENTIQUE, _R_EXPRESSION, _R_DYNAMIQUE, _R_PRIVILEGE, _R_INITIALE, _R_SIGNATURE,
             _t("Celsium", tier=2), _t("Dynamique TomTom", "tomtom", tier=2)), ("mpv",), "mpv")

MODUS = _m("Modus", "modus", ("modus", "grand modus"), (_g("mk1", "Modus", 2004, 2012, *_mk(1), fl=2008),),
           (_R_EXPRESSION, _R_DYNAMIQUE, _R_PRIVILEGE, _R_OASIS, _t("Initiale", tier=3), _t("Night & Day", "night & day", tier=3),
            _R_FREEWAY, _R_EXTREME), ("mpv",), "mpv")

ARKANA = _m("Arkana", "arkana", ("arkana",), (_g("mk1", "Arkana", 2021, 2026, *_mk(1), fl=2023),),
            (_R_ICONIC, _R_TECHNO, _R_SIGNATURE, _R_RS_LINE, _R_ESPRIT_ALPINE, _R_ENGINEERED, _R_EVOLUTION),
            ("suv",), "suv")
AUSTRAL = _m("Austral", "austral", ("austral",), (_g("mk1", "Austral", 2023, 2026, *_mk(1)),),
             (_R_TECHNO, _R_ICONIC, _R_ESPRIT_ALPINE, _R_EVOLUTION, _t("Iconic Esprit Alpine", "iconic esprit alpine", tier=4)),
             ("suv",), "suv")
SYMBIOZ = _m("Symbioz", "symbioz", ("symbioz",), (_g("mk1", "Symbioz", 2024, 2026, *_mk(1)),),
             (_R_TECHNO, _R_ICONIC, _R_ESPRIT_ALPINE, _R_EVOLUTION), ("suv",), "suv")
RAFALE = _m("Rafale", "rafale", ("rafale",), (_g("mk1", "Rafale", 2024, 2026, *_mk(1)),),
            (_R_TECHNO, _R_ICONIC, _R_ESPRIT_ALPINE), ("suv",), "suv")
RENAULT_5 = _m("5 E-Tech", "5-e-tech", ("renault 5", "r5", "5 e-tech", "r5 e-tech"),
               (_g("mk1", "5 E-Tech", 2024, 2026, *_mk(1), engines=(_e("52kWh", None, "electric", 150, "52kwh"), _e("40kWh", None, "electric", 120, "40kwh"))),),
               (_t("Evolution", tier=2), _t("Techno", tier=3), _t("Iconic Five", "iconic five", tier=3), _t("Roland Garros", "roland garros", tier=3)),
               ("hatchback",), "supermini")
RENAULT_4 = _m("4 E-Tech", "4-e-tech", ("renault 4", "4 e-tech", "r4 e-tech"), (_g("mk1", "4 E-Tech", 2025, 2026, *_mk(1)),),
               (_t("Techno", tier=3), _t("Iconic", tier=3), _t("Evolution", tier=2)), ("suv",), "supermini")
FLUENCE = _m("Fluence", "fluence", ("fluence",), (_g("mk1", "Fluence", 2010, 2013, *_mk(1)),),
             (_R_EXPRESSION, _R_DYNAMIQUE, _t("Z.E.", "z.e.", "ze", tier=2)), ("saloon",), "small-family")
WIND = _m("Wind", "wind", ("wind",), (_g("mk1", "Wind", 2010, 2013, *_mk(1)),),
          (_R_DYNAMIQUE, _R_DYNAMIQUE_S, _t("Roadster", tier=2), _R_GT_LINE, _t("Collection", tier=3)), ("convertible",), "sports")
VEL_SATIS = _m("Vel Satis", "vel-satis", ("vel satis", "velsatis"), (_g("mk1", "Vel Satis", 2002, 2009, *_mk(1)),),
               (_R_EXPRESSION, _R_DYNAMIQUE, _R_PRIVILEGE, _R_INITIALE), ("hatchback",), "exec")
AVANTIME = _m("Avantime", "avantime", ("avantime",), (_g("mk1", "Avantime", 2002, 2003, *_mk(1)),),
              (_R_DYNAMIQUE, _R_PRIVILEGE), ("coupe",), "mpv")
SPORT_SPIDER = _m("Sport Spider", "sport-spider", ("sport spider", "spider", "renault spider"),
                  (_g("mk1", "Spider", 1996, 1999, *_mk(1)),),
                  (_p("Spider", "spider", slug="base", engines=(_e("2.0 16v", 1998, "petrol", 150, "f7r"),)),),
                  ("convertible",), "sports")
TWIZY = _m("Twizy", "twizy", ("twizy",), (_g("mk1", "Twizy", 2012, 2023, *_mk(1), engines=(_e("Twizy 80", None, "electric", None),)),),
           (_t("Urban", tier=1), _t("Colour", tier=2), _t("Technic", tier=3), _t("Cargo", tier=1)), ("hatchback",), "city")
KANGOO = _van("Kangoo", "kangoo", ("kangoo",),
              (_g("mk1", "Kangoo I", 1998, 2008, *_mk(1), fl=2003), _g("mk2", "Kangoo II", 2008, 2021, *_mk(2), fl=2013),
               _g("mk3", "Kangoo III", 2021, 2026, *_mk(3))),
              (_t("Core", tier=1), _t("Business", tier=2), _t("Business+", "business+", "business plus", tier=3),
               _t("Sport", tier=4), _t("ML19", tier=2), _t("SL17", tier=2), _t("Advance", tier=3), _t("Start", tier=1),
               _t("Extra", tier=3), _t("Maxi", tier=2), _t("Z.E.", "z.e.", "e-tech electric", tier=2), _t("Formula Edition", "formula edition", tier=4)))
TRAFIC = _van("Trafic", "trafic", ("trafic", "traffic"),
              (_g("mk2", "Trafic II", 2001, 2014, *_mk(2), fl=2006), _g("mk3", "Trafic III", 2014, 2026, *_mk(3), fl=2021)),
              (_t("Core", tier=1), _t("Business", tier=2), _t("Business+", "business+", "business plus", tier=3),
               _t("Sport", tier=4), _t("Sport Nav", "sport nav", tier=4), _t("SL27", tier=2), _t("LL29", tier=2),
               _t("Black Edition", tier=4), _t("Formula Edition", "formula edition", tier=4), _t("Start", tier=1),
               _t("Advance", tier=3), _t("Extra", tier=3), _t("Passenger", "passenger", tier=2)))
MASTER = _van("Master", "master", ("master",),
              (_g("mk2", "Master II", 1998, 2010, *_mk(2), fl=2003), _g("mk3", "Master III", 2010, 2024, *_mk(3), fl=2019),
               _g("mk4", "Master IV", 2024, 2026, *_mk(4))),
              (_t("Business", tier=2), _t("Business+", "business+", "business plus", tier=3), _t("Sport", tier=4),
               _t("Start", tier=1), _t("Advance", tier=3), _t("Extra", tier=3)))

RENAULT = Make("Renault", "renault", ("renault", "renualt", "renaultsport", "renault sport"), (
    CLIO, MEGANE, MEGANE_E_TECH, TWINGO, CAPTUR, KADJAR, SCENIC, ZOE, LAGUNA, KOLEOS, ESPACE, MODUS, ARKANA,
    AUSTRAL, SYMBIOZ, RAFALE, RENAULT_5, RENAULT_4, FLUENCE, WIND, VEL_SATIS, AVANTIME, SPORT_SPIDER, TWIZY,
    KANGOO, TRAFIC, MASTER,
))


# ---------------------------------------------------------------------------
# Dacia
# ---------------------------------------------------------------------------

_D_TRIMS = (
    _t("Access", tier=1), _t("Ambiance", tier=2), _t("Laureate", "laureate", "lauréate", tier=3),
    _t("Prestige", tier=3), _t("Comfort", tier=3), _t("Essential", tier=1), _t("Expression", tier=2),
    _t("Journey", "journey", "journey+", tier=3), _t("Extreme", "extreme", "extreme se", tier=3),
    _t("SE Summit", "se summit", "summit", tier=3), _t("SE Twenty", "se twenty", tier=3),
    _t("Techroad", tier=3), _t("Celebration", tier=3), _t("Signature", tier=3), _t("Black Edition", tier=3),
)
_D_BIFUEL = _e("1.0 TCe Bi-Fuel", 999, "lpg", 100, "bi-fuel", "bifuel", "lpg")

SANDERO = _m("Sandero", "sandero", ("sandero",),
             (_g("mk2", "Sandero II", 2013, 2020, *_mk(2), fl=2017, engines=(
                 _e("1.2 16v", 1149, "petrol", 75, "1.2"), _e("0.9 TCe", 898, "petrol", 90, "0.9 tce", "tce 90"),
                 _e("1.0 SCe", 998, "petrol", 73, "sce"), _e("1.5 dCi", 1461, "diesel", 90, "1.5 dci"))),
              _g("mk3", "Sandero III", 2021, 2026, *_mk(3), fl=2023, engines=(
                  _e("1.0 SCe", 999, "petrol", 65, "sce 65"), _e("1.0 TCe", 999, "petrol", 90, "tce 90"), _D_BIFUEL))),
             _D_TRIMS, ("hatchback",), "supermini", excludes=("stepway",))
SANDERO_STEPWAY = _m("Sandero Stepway", "sandero-stepway", ("sandero stepway", "stepway"),
                     (_g("mk2", "Sandero Stepway II", 2013, 2020, *_mk(2), fl=2017),
                      _g("mk3", "Sandero Stepway III", 2021, 2026, *_mk(3), fl=2023, engines=(
                          _e("1.0 TCe", 999, "petrol", 90, "tce 90"), _D_BIFUEL))),
                     _D_TRIMS, ("hatchback", "suv"), "supermini")
DUSTER = _m("Duster", "duster", ("duster",),
            (_g("mk1", "Duster I", 2013, 2018, *_mk(1), fl=2016, engines=(
                _e("1.6 16v", 1598, "petrol", 105, "1.6"), _e("1.2 TCe", 1197, "petrol", 125, "tce 125"),
                _e("1.5 dCi", 1461, "diesel", 110, "1.5 dci"))),
             _g("mk2", "Duster II", 2018, 2024, *_mk(2), fl=2022, engines=(
                 _e("1.0 TCe", 999, "petrol", 100, "tce 100"), _e("1.3 TCe", 1332, "petrol", 150, "tce 150"),
                 _e("1.5 Blue dCi", 1461, "diesel", 115, "blue dci"), _D_BIFUEL)),
             _g("mk3", "Duster III", 2024, 2026, *_mk(3))),
            _D_TRIMS, ("suv",), "suv")
LOGAN = _m("Logan", "logan", ("logan", "logan mcv"),
           (_g("mk2", "Logan MCV II", 2013, 2020, *_mk(2), "mcv", fl=2017),),
           _D_TRIMS + (_t("Stepway", "stepway", "mcv stepway", tier=3),), ("estate",), "supermini")
JOGGER = _m("Jogger", "jogger", ("jogger",), (_g("mk1", "Jogger", 2022, 2026, *_mk(1)),), _D_TRIMS, ("estate", "mpv"), "mpv")
SPRING = _m("Spring", "spring", ("spring",), (_g("mk1", "Spring", 2024, 2026, *_mk(1), engines=(
    _e("Electric 45", None, "electric", 45, "electric 45"), _e("Electric 65", None, "electric", 65, "electric 65"))),),
    _D_TRIMS, ("hatchback",), "city")
BIGSTER = _m("Bigster", "bigster", ("bigster",), (_g("mk1", "Bigster", 2025, 2026, *_mk(1)),), _D_TRIMS, ("suv",), "suv")

DACIA = Make("Dacia", "dacia", ("dacia",), (SANDERO, SANDERO_STEPWAY, DUSTER, LOGAN, JOGGER, SPRING, BIGSTER))


# ---------------------------------------------------------------------------
# Fiat
# ---------------------------------------------------------------------------

_FI_POP = _t("Pop", tier=1, excludes=("pop star",))
_FI_POP_STAR = _t("Pop Star", "pop star", "popstar", tier=2)
_FI_EASY = _t("Easy", "easy", "easy plus", tier=1)
_FI_ACTIVE = _t("Active", tier=1, excludes=("active sport",))
_FI_DYNAMIC = _t("Dynamic", tier=2)
_FI_EMOTION = _t("Emotion", tier=3)
_FI_ELEGANZA = _t("Eleganza", tier=3)
_FI_LOUNGE = _t("Lounge", tier=3)
_FI_SPORT = _t("Sport", tier=4)
_FI_MYLIFE = _t("MyLife", "mylife", "my life", tier=2)
_FI_SPORTING = _t("Sporting", tier=4, perf="warm")
_FI_CROSS = _t("Cross", "cross", tier=3)
_FI_STREET = _t("Street", tier=2)
_FI_MIRROR = _t("Mirror", tier=3)
_FI_HEY = _t("Hey Google", "hey google", tier=2)
_FI_ICON = _t("Icon", tier=3)
_FI_CITY_LIFE = _t("City Life", "city life", tier=2)
_FI_LIFE = _t("Life", tier=2)
_FI_TOP = _t("Top", "top", tier=3)
_FI_RED = _t("Red", "(red)", "red edition", tier=3)
_FI_CONNECT = _t("Connect", tier=2)
_FI_ABARTH_EXCL = ("abarth", "595", "695")

FIAT_500 = _m("500", "500", ("500", "500c", "500e", "fiat 500"),
              (_g("mk1", "500 (312)", 2008, 2024, "312", "mk1", "mk 1", fl=2015, engines=(
                  _e("1.2 8v", 1242, "petrol", 69, "1.2"), _e("1.4 16v", 1368, "petrol", 100, "1.4"),
                  _e("0.9 TwinAir", 875, "petrol", 85, "twinair", "0.9"), _e("1.0 Mild Hybrid", 999, "hybrid", 70, "mild hybrid", "hybrid"),
                  _e("1.3 MultiJet", 1248, "diesel", 95, "multijet", "1.3 multijet"))),
               _g("electric", "500 Electric (332)", 2021, 2026, "332", "500 electric", "new 500", "500e", engines=(
                   _e("24kWh", None, "electric", 95, "24kwh"), _e("42kWh", None, "electric", 118, "42kwh")))),
              (_FI_POP, _FI_POP_STAR, _FI_LOUNGE, _FI_SPORT, _FI_MIRROR, _FI_HEY, _FI_ICON, _FI_RED, _FI_CONNECT, _FI_TOP,
               _t("Cult", tier=3), _t("Star", tier=3), _t("Rock", tier=4), _t("Dolcevita", "dolcevita", "dolce vita", tier=3),
               _t("Collezione", tier=3), _t("Riva", tier=3), _t("Gucci", tier=3), _t("Colour Therapy", "colour therapy", tier=2),
               _t("By Diesel", "by diesel", tier=3), _t("Anniversario", tier=3), _t("Club", tier=2), _t("Action", tier=1),
               _t("Passion", tier=2), _t("La Prima", "la prima", tier=3), _t("S", "500s", "500 s", tier=4), _t("Lounge Plus", "lounge plus", tier=3)),
              ("hatchback", "convertible"), "city", excludes=_FI_ABARTH_EXCL + ("500x", "500 x", "500l", "500 l"))

FIAT_500X = _m("500X", "500x", ("500x", "500 x"), (_g("mk1", "500X", 2015, 2024, *_mk(1), fl=2018),),
               (_FI_POP, _FI_POP_STAR, _FI_LOUNGE, _FI_SPORT, _FI_CROSS, _FI_MIRROR, _FI_CONNECT, _FI_RED,
                _t("Cross Plus", "cross plus", tier=3), _t("City Cross", "city cross", tier=2), _t("Dolcevita", tier=3)),
               ("suv",), "suv")
FIAT_500L = _m("500L", "500l", ("500l", "500 l"), (_g("mk1", "500L", 2013, 2022, *_mk(1), fl=2017),),
               (_FI_POP, _FI_POP_STAR, _FI_LOUNGE, _FI_CROSS, _FI_MIRROR, _t("Trekking", tier=3), _t("MPW", "mpw", tier=3),
                _t("Living", tier=3), _t("Easy", tier=1)), ("mpv",), "mpv")

PUNTO = _m("Punto", "punto", ("punto", "grande punto", "punto evo"),
           (_g("mk1", "Punto (176)", 1994, 1999, "176", *_mk(1)),
            _g("mk2", "Punto (188)", 1999, 2006, "188", *_mk(2), "mk2b", fl=2003),
            _g("grande-punto", "Grande Punto (199)", 2005, 2010, "grande punto", "grande", "199"),
            _g("punto-evo", "Punto Evo", 2009, 2012, "punto evo", "evo"),
            _g("punto-2012", "Punto (2012-2018)", 2012, 2018, "punto 2012")),
           (_t("S", "punto s", tier=1), _t("SX", tier=2), _t("ELX", tier=3), _FI_ACTIVE, _FI_DYNAMIC, _FI_ELEGANZA,
            _t("Active Sport", "active sport", tier=4), _FI_SPORTING, _t("Sound", tier=2), _FI_MYLIFE, _FI_EASY, _FI_POP,
            _FI_LOUNGE, _t("Racing", tier=4), _t("Emotion", tier=3), _t("GP", "gp", tier=2), _t("Sporting T-Jet", "t-jet", tier=4, perf="warm"),
            _p("GT", "gt", "punto gt", "gt turbo", gens=("mk1",), engines=(_e("1.4 GT Turbo", 1372, "petrol", 133, "1.4 turbo"),)),
            _p("HGT", "hgt", gens=("mk2",), perf="warm", engines=(_e("1.8 16v HGT", 1747, "petrol", 130, "1.8 16v"),))),
           ("hatchback",), "supermini", excludes=("abarth",))

PANDA = _m("Panda", "panda", ("panda",),
           (_g("mk1", "Panda (141)", 1985, 2003, "141", *_mk(1)),
            _g("mk2", "Panda (169)", 2004, 2012, "169", *_mk(2), engines=(
                _e("1.1", 1108, "petrol", 54, "1.1"), _e("1.2", 1242, "petrol", 60, "1.2"), _e("1.3 MultiJet", 1248, "diesel", 70, "multijet"))),
            _g("mk3", "Panda (319)", 2012, 2025, "319", *_mk(3), fl=2021, engines=(
                _e("1.2", 1242, "petrol", 69, "1.2"), _e("0.9 TwinAir", 875, "petrol", 85, "twinair"),
                _e("1.0 Mild Hybrid", 999, "hybrid", 70, "mild hybrid", "hybrid"), _e("1.3 MultiJet", 1248, "diesel", 75, "multijet")))),
           (_FI_ACTIVE, _FI_DYNAMIC, _FI_ELEGANZA, _FI_EMOTION, _FI_LOUNGE, _FI_POP, _FI_EASY, _FI_MYLIFE, _FI_SPORT,
            _FI_CROSS, _FI_HEY, _FI_LIFE, _FI_CITY_LIFE, _FI_RED, _FI_ICON,
            _t("4x4", "4x4", tier=3), _t("Trekking", tier=3), _t("City Cross", "city cross", tier=3), _t("Climbing", tier=3),
            _t("Alessi", tier=3), _t("Eco", tier=1), _t("Garmin", tier=3), _t("Hollywood", tier=2),
            _p("100HP", "100hp", "100 hp", "100bhp", gens=("mk2",), engines=(_e("1.4 16v 100HP", 1368, "petrol", 100, "1.4 16v"),))),
           ("hatchback",), "city", excludes=("grande panda",))
GRANDE_PANDA = _m("Grande Panda", "grande-panda", ("grande panda",), (_g("mk1", "Grande Panda", 2025, 2026, *_mk(1)),),
                  (_t("Pop", tier=1), _t("Icon", tier=3), _t("La Prima", "la prima", tier=3)), ("hatchback", "suv"), "supermini")

TIPO = _m("Tipo", "tipo", ("tipo",),
          (_g("mk1", "Tipo (160)", 1988, 1995, *_mk(1)),
           _g("mk2", "Tipo (356)", 2016, 2022, "356", *_mk(2), fl=2021, engines=(
               _e("1.4", 1368, "petrol", 95, "1.4"), _e("1.4 T-Jet", 1368, "petrol", 120, "t-jet"),
               _e("1.0 T3", 999, "petrol", 100, "1.0"), _e("1.6 MultiJet", 1598, "diesel", 120, "1.6 multijet")))),
          (_FI_EASY, _FI_LOUNGE, _FI_MIRROR, _FI_POP, _FI_SPORT, _FI_CROSS, _FI_LIFE, _FI_CITY_LIFE, _FI_STREET,
           _t("S-Design", "s-design", "s design", tier=4),
           _p("Sedicivalvole", "sedicivalvole", "tipo 16v", gens=("mk1",), engines=(_e("2.0 16v", 1995, "petrol", 148),))),
          ("hatchback", "estate", "saloon"), "small-family")

BRAVO = _m("Bravo", "bravo", ("bravo", "brava"),
           (_g("mk1", "Bravo/Brava (182)", 1995, 2001, *_mk(1)), _g("mk2", "Bravo (198)", 2007, 2014, *_mk(2), engines=(
               _e("1.4 T-Jet 120", 1368, "petrol", 120, "t-jet 120"), _e("1.4 T-Jet 150", 1368, "petrol", 150, "t-jet 150"),
               _e("1.6 MultiJet", 1598, "diesel", 120, "1.6 multijet"), _e("1.9 MultiJet", 1910, "diesel", 150, "1.9 multijet")))),
           (_t("S", "bravo s", tier=1), _t("SX", tier=2), _t("ELX", tier=3), _FI_ACTIVE, _FI_DYNAMIC, _FI_EMOTION, _FI_SPORT, _FI_MYLIFE,
            _p("HGT", "hgt", gens=("mk1",), engines=(_e("2.0 20v HGT", 1998, "petrol", 147, "2.0 20v"),))),
           ("hatchback",), "small-family")

STILO = _m("Stilo", "stilo", ("stilo",), (_g("mk1", "Stilo", 2001, 2007, *_mk(1)),),
           (_FI_ACTIVE, _FI_DYNAMIC, _FI_ELEGANZA, _FI_SPORTING, _t("Schumacher", "schumacher", "michael schumacher", tier=4),
            _t("Multiwagon", "multiwagon", tier=2),
            _p("Abarth", "abarth", "stilo abarth", engines=(_e("2.4 20v Abarth", 2446, "petrol", 170, "2.4 20v"),))),
           ("hatchback", "estate"), "small-family")
SEICENTO = _m("Seicento", "seicento", ("seicento", "600"), (_g("mk1", "Seicento", 1998, 2010, *_mk(1)),),
              (_t("S", "seicento s", tier=1), _t("SX", tier=2), _t("Sole", tier=2), _t("Citymatic", tier=2),
               _t("Michael Schumacher", "schumacher", tier=4), _t("Elettra", tier=2),
               _p("Sporting", "sporting", "sporting abarth", "abarth", perf="warm", engines=(_e("1.1 Sporting", 1108, "petrol", 54, "1.1"),))),
              ("hatchback",), "city")
FIAT_600 = _m("600 (2024)", "600-2024", ("600e", "600 hybrid", "fiat 600e"), (_g("mk1", "600", 2024, 2026, *_mk(1)),),
              (_t("Red", tier=2), _t("La Prima", "la prima", tier=3)), ("suv",), "suv")
DOBLO = _van("Doblo", "doblo", ("doblo", "doblò"),
             (_g("mk1", "Doblo I", 2001, 2010, *_mk(1)), _g("mk2", "Doblo II", 2010, 2022, *_mk(2)), _g("mk3", "Doblo III", 2023, 2026, *_mk(3))),
             (_t("SX", tier=2), _t("Tecnico", tier=3), _t("Active", tier=1), _t("Dynamic", tier=2), _t("Maxi", tier=2), _t("Eleganza", tier=3)))
DUCATO = _van("Ducato", "ducato", ("ducato",),
              (_g("mk2", "Ducato II", 1994, 2006, *_mk(2)), _g("mk3", "Ducato III", 2006, 2026, *_mk(3), fl=2014)),
              (_t("Tecnico", tier=3), _t("Maxi", tier=2), _t("Multijet", "multijet", tier=2)))
SCUDO = _van("Scudo", "scudo", ("scudo",), (_g("mk1", "Scudo I", 1996, 2006, *_mk(1)), _g("mk2", "Scudo II", 2007, 2016, *_mk(2)),
                                             _g("mk3", "Scudo III", 2022, 2026, *_mk(3))),
             (_t("Comfort", tier=2), _t("SX", tier=2)))
FIORINO = _van("Fiorino", "fiorino", ("fiorino", "qubo"), (_g("mk3", "Fiorino/Qubo", 2008, 2019, *_mk(3)),),
               (_t("SX", tier=2), _t("Tecnico", tier=3), _t("Active", tier=1), _t("Dynamic", tier=2), _t("Lounge", tier=3)))
TALENTO = _van("Talento", "talento", ("talento",), (_g("mk1", "Talento", 2016, 2021, *_mk(1)),),
               (_t("SX", tier=2), _t("Tecnico", tier=3)))
FULLBACK = _m("Fullback", "fullback", ("fullback",), (_g("mk1", "Fullback", 2016, 2019, *_mk(1)),),
              (_t("SX", tier=2), _t("LX", tier=3), _t("Cross", tier=4)), ("pickup",), "van")
FIAT_124 = _m("124 Spider", "124-spider", ("124 spider", "124"), (_g("mk1", "124 Spider", 2016, 2020, *_mk(1), engines=(
    _e("1.4 MultiAir Turbo", 1368, "petrol", 140, "multiair"),)),),
    (_t("Classica", tier=1), _t("Lusso", tier=3, excludes=("lusso plus",)), _t("Lusso Plus", "lusso plus", tier=3),
     _t("Europa", tier=3), _t("Anniversario", tier=3)),
    ("convertible",), "sports", excludes=("abarth",))
MULTIPLA = _m("Multipla", "multipla", ("multipla",), (_g("mk1", "Multipla", 1999, 2010, *_mk(1), fl=2004),),
              (_t("SX", tier=2), _t("ELX", tier=3), _FI_DYNAMIC, _FI_ELEGANZA, _FI_ACTIVE), ("mpv",), "mpv")
FIAT_COUPE = _m("Coupe", "coupe", ("fiat coupe", "coupe 16v", "coupe 20v", "coupe turbo"), (_g("mk1", "Coupe", 1994, 2000, *_mk(1)),),
                (_t("16v", "16v", tier=2), _t("20v", "20v", tier=3, perf="warm"),
                 _p("Turbo", "turbo", "20v turbo", "16v turbo", "plus", "limited edition", engines=(
                     _e("2.0 16v Turbo", 1995, "petrol", 195, "16v turbo"), _e("2.0 20v Turbo", 1998, "petrol", 220, "20v turbo")))),
                ("coupe",), "sports")
BARCHETTA = _m("Barchetta", "barchetta", ("barchetta",), (_g("mk1", "Barchetta", 1995, 2005, *_mk(1)),),
               (_t("Barchetta", "base", slug="base", tier=2), _t("Riviera", tier=3), _t("Naxos", tier=3)), ("convertible",), "sports")
IDEA = _m("Idea", "idea", ("idea",), (_g("mk1", "Idea", 2004, 2008, *_mk(1)),), (_FI_ACTIVE, _FI_DYNAMIC, _FI_ELEGANZA), ("mpv",), "mpv")
SEDICI = _m("Sedici", "sedici", ("sedici",), (_g("mk1", "Sedici", 2006, 2011, *_mk(1)),), (_FI_DYNAMIC, _FI_ELEGANZA, _t("Emotion", tier=3)),
            ("suv",), "suv")
ULYSSE = _m("Ulysse", "ulysse", ("ulysse",), (_g("mk2", "Ulysse", 2002, 2010, *_mk(2)),), (_FI_DYNAMIC, _FI_EMOTION, _FI_ELEGANZA), ("mpv",), "mpv")

FIAT = Make("Fiat", "fiat", ("fiat",), (
    FIAT_500, FIAT_500X, FIAT_500L, PUNTO, PANDA, GRANDE_PANDA, TIPO, BRAVO, STILO, SEICENTO, FIAT_600, DOBLO, DUCATO,
    SCUDO, FIORINO, TALENTO, FULLBACK, FIAT_124, MULTIPLA, FIAT_COUPE, BARCHETTA, IDEA, SEDICI, ULYSSE,
))


# ---------------------------------------------------------------------------
# Abarth (its own make from 2008)
# ---------------------------------------------------------------------------

_T_JET_135 = _e("1.4 T-Jet 135", 1368, "petrol", 135, "t-jet 135", "1.4 t-jet")
_T_JET_145 = _e("1.4 T-Jet 145", 1368, "petrol", 145, "t-jet 145")
_T_JET_160 = _e("1.4 T-Jet 160", 1368, "petrol", 160, "t-jet 160")
_T_JET_165 = _e("1.4 T-Jet 165", 1368, "petrol", 165, "t-jet 165")
_T_JET_180 = _e("1.4 T-Jet 180", 1368, "petrol", 180, "t-jet 180")
_T_JET_190 = _e("1.4 T-Jet 190", 1368, "petrol", 190, "t-jet 190")

ABARTH_500 = _m("500", "500", ("500", "500c", "abarth 500"),
                (_g("mk1", "500 (312)", 2008, 2016, "312", *_mk(1)),),
                (_p("Base", "base", slug="base", engines=(_T_JET_135,)),
                 _p("Esseesse", "esseesse", "ss", "esse esse", engines=(_T_JET_160,)),
                 _p("Assetto Corse", "assetto corse", engines=(_T_JET_190,))),
                ("hatchback", "convertible"), "city", excludes=("595", "695", "500e"))
ABARTH_595 = _m("595", "595", ("595", "595c"), (_g("mk1", "595", 2012, 2024, *_mk(1), "series 4", fl=2016),),
                (_p("Base", "base", slug="base", engines=(_T_JET_145,)),
                 _p("Turismo", "turismo", engines=(_T_JET_160, _T_JET_165)),
                 _p("Competizione", "competizione", engines=(_T_JET_160, _T_JET_180)),
                 _p("Pista", "pista", engines=(_T_JET_160, _T_JET_165)),
                 _p("Trofeo", "trofeo", engines=(_T_JET_160,)),
                 _p("Yamaha Factory Racing", "yamaha", "yamaha factory racing", "monster energy yamaha", slug="yamaha", engines=(_T_JET_165,)),
                 _p("Scorpioneoro", "scorpioneoro", "scorpione oro", engines=(_T_JET_165,)),
                 _p("Esseesse", "esseesse", "esse esse", engines=(_T_JET_180,)),
                 _p("50th Anniversario", "50th anniversario", "50th", engines=(_T_JET_160,)),
                 _p("Custom", "custom", engines=(_T_JET_145,))),
                ("hatchback", "convertible"), "city")
ABARTH_695 = _m("695", "695", ("695", "695c"), (_g("mk1", "695", 2009, 2026, *_mk(1)),),
                (_p("Base", "base", slug="base", engines=(_T_JET_180,)),
                 _p("Biposto", "biposto", engines=(_T_JET_190,)),
                 _p("Tributo Ferrari", "tributo ferrari", "ferrari", engines=(_T_JET_180,)),
                 _p("Edizione Maserati", "edizione maserati", "maserati", engines=(_T_JET_180,)),
                 _p("Rivale", "rivale", engines=(_T_JET_180,)),
                 _p("XSR Yamaha", "xsr", engines=(_T_JET_180,)),
                 _p("75 Anniversario", "75th anniversario", "75 anniversario", engines=(_T_JET_180,)),
                 _p("Esseesse", "esseesse", engines=(_T_JET_180,))),
                ("hatchback", "convertible"), "city")
ABARTH_500E = _m("500e", "500e", ("500e", "500 e"), (_g("mk1", "500e", 2023, 2026, *_mk(1)),),
                 (_p("Turismo", "turismo", engines=(_e("42kWh", None, "electric", 155),)),
                  _p("Scorpionissima", "scorpionissima", engines=(_e("42kWh", None, "electric", 155),))),
                 ("hatchback", "convertible"), "city")
ABARTH_600E = _m("600e", "600e", ("600e", "600 e"), (_g("mk1", "600e", 2024, 2026, *_mk(1)),),
                 (_p("Turismo", "turismo", engines=(_e("54kWh", None, "electric", 240),)),
                  _p("Scorpionissima", "scorpionissima", engines=(_e("54kWh", None, "electric", 280),))),
                 ("suv",), "suv")
ABARTH_124 = _m("124 Spider", "124-spider", ("124 spider", "124", "124 gt", "124 rally"), (_g("mk1", "124 Spider", 2016, 2020, *_mk(1)),),
                (_p("Base", "base", slug="base", engines=(_e("1.4 MultiAir Turbo", 1368, "petrol", 170, "multiair"),)),
                 _p("GT", "124 gt", "gt", engines=(_e("1.4 MultiAir Turbo", 1368, "petrol", 170, "multiair"),)),
                 _p("Turismo", "turismo", engines=(_e("1.4 MultiAir Turbo", 1368, "petrol", 170, "multiair"),))),
                ("convertible", "coupe"), "sports")
ABARTH_GRANDE_PUNTO = _m("Grande Punto", "grande-punto", ("grande punto", "punto abarth"),
                         (_g("mk1", "Grande Punto", 2008, 2010, *_mk(1)),),
                         (_p("Base", "base", slug="base", engines=(_e("1.4 T-Jet 155", 1368, "petrol", 155),)),
                          _p("Esseesse", "esseesse", "ss", engines=(_e("1.4 T-Jet 180", 1368, "petrol", 180),))),
                         ("hatchback",), "supermini")
ABARTH_PUNTO_EVO = _m("Punto Evo", "punto-evo", ("punto evo", "punto supersport"),
                      (_g("mk1", "Punto Evo", 2010, 2015, *_mk(1)),),
                      (_p("Base", "base", slug="base", engines=(_e("1.4 MultiAir 165", 1368, "petrol", 165, "multiair"),)),
                       _p("Supersport", "supersport", engines=(_e("1.4 MultiAir 180", 1368, "petrol", 180, "multiair"),))),
                      ("hatchback",), "supermini")

ABARTH = Make("Abarth", "abarth", ("abarth", "fiat abarth"), (
    ABARTH_500, ABARTH_595, ABARTH_695, ABARTH_500E, ABARTH_600E, ABARTH_124, ABARTH_GRANDE_PUNTO, ABARTH_PUNTO_EVO,
))


# ---------------------------------------------------------------------------
# Alfa Romeo
# ---------------------------------------------------------------------------

_QV = ("quadrifoglio verde", "quadrifoglio", "qv", "cloverleaf", "q verde")
_A_TURISMO = _t("Turismo", tier=1, excludes=("turismo sport",))
_A_LUSSO = _t("Lusso", tier=3, excludes=("lusso ti",))
_A_VELOCE_STD = _t("Veloce", "veloce", tier=4, excludes=("veloce ti",))
_A_VELOCE_WARM = _t("Veloce", "veloce", tier=4, perf="warm", excludes=("veloce ti",))
_A_VELOCE_TI = _t("Veloce Ti", "veloce ti", tier=4, perf="warm")
_A_SPORT = _t("Sport", tier=3, excludes=("turismo sport",))
_A_TURISMO_SPORT = _t("Turismo Sport", "turismo sport", tier=2)
_A_PROGRESSION = _t("Progression", tier=1)
_A_DISTINCTIVE = _t("Distinctive", tier=2)
_A_COLLEZIONE = _t("Collezione", tier=3)
_A_SPRINT = _t("Sprint", tier=2)
_A_SUPER = _t("Super", tier=2)
_A_SPECIALE = _t("Speciale", tier=3)
_A_TECNICA = _t("Tecnica", tier=2)
_A_LUSSO_TI = _t("Lusso Ti", "lusso ti", tier=3)
_A_TI = _t("Ti", "ti", tier=4)
_A_ESTREMA = _t("Estrema", tier=4)
_A_COMPETIZIONE = _t("Competizione", tier=4)
_A_EXCLUSIVE = _t("Exclusive", tier=3)
_A_SPORTIVA = _t("Sportiva", tier=4)
_A_BUSINESS = _t("Business", tier=2)
_A_EDIZIONE = _t("Edizione", "edizione", "edizione speciale", tier=3)
_A_BLACK_LINE = _t("Black Line", "black line", "blackline", tier=4)
_A_SELESPEED = _t("Selespeed", tier=2)
_A_INTENSA = _t("Intensa", tier=3)

ALFA_145 = _m("145", "145", ("145",), (_g("mk1", "145", 1995, 2001, *_mk(1)),),
              (_t("1.4", "145 1.4", slug="base", tier=1), _t("1.6 L", "1.6 l", tier=2), _t("1.8 TS", "1.8 ts", tier=3),
               _p("Cloverleaf", *_QV, slug="cloverleaf", engines=(_e("2.0 TS 16v", 1970, "petrol", 155, "2.0 ts"),))),
              ("hatchback",), "small-family")
ALFA_146 = _m("146", "146", ("146",), (_g("mk1", "146", 1995, 2001, *_mk(1)),),
              (_t("1.6 L", "1.6 l", tier=2), _t("1.8 TS", "1.8 ts", tier=3),
               _p("ti", "ti", "146 ti", slug="ti", engines=(_e("2.0 TS 16v", 1970, "petrol", 155, "2.0 ts"),))),
              ("hatchback",), "small-family")
ALFA_147 = _m("147", "147", ("147",), (_g("mk1", "147", 2001, 2010, "937", *_mk(1), fl=2005, engines=(
    _e("1.6 T.Spark", 1598, "petrol", 120, "1.6 twin spark", "t.spark 1.6"), _e("2.0 T.Spark", 1970, "petrol", 150, "2.0 twin spark"),
    _e("1.9 JTD", 1910, "diesel", 115, "1.9 jtd"), _e("1.9 JTDm 150", 1910, "diesel", 150, "jtdm 150"))),),
    (_A_TURISMO, _A_LUSSO, _A_VELOCE_STD, _A_SPORT, _A_COLLEZIONE, _A_PROGRESSION, _A_DISTINCTIVE, _A_BLACK_LINE,
     _A_SELESPEED, _t("T.Spark", "t.spark", "twin spark", tier=2),
     _t("Q2", "q2", tier=3, perf="warm"), _t("Ducati Corse", "ducati corse", "ducati", tier=4, perf="warm"),
     _p("GTA", "gta", engines=(_e("3.2 V6 GTA", 3179, "petrol", 250, "3.2 v6", "busso"),))),
    ("hatchback",), "small-family")
ALFA_156 = _m("156", "156", ("156",), (_g("mk1", "156", 1997, 2005, "932", *_mk(1), fl=2003, engines=(
    _e("1.8 T.Spark", 1747, "petrol", 144, "1.8 twin spark"), _e("2.0 T.Spark", 1970, "petrol", 155, "2.0 twin spark"),
    _e("2.5 V6", 2492, "petrol", 190, "2.5 v6"), _e("1.9 JTD", 1910, "diesel", 115, "1.9 jtd"),
    _e("2.4 JTD", 2387, "diesel", 150, "2.4 jtd"))),),
    (_A_TURISMO, _A_LUSSO, _A_VELOCE_STD, _A_SPORT, _A_SELESPEED, _t("Crosswagon", "crosswagon", "q4", tier=3),
     _t("Sportwagon", "sportwagon", tier=2), _t("T.Spark", "t.spark", "twin spark", tier=2),
     _p("GTA", "gta", engines=(_e("3.2 V6 GTA", 3179, "petrol", 250, "3.2 v6", "busso"),))),
    ("saloon", "estate"), "family")
ALFA_159 = _m("159", "159", ("159",), (_g("mk1", "159", 2005, 2011, "939", *_mk(1), fl=2008, engines=(
    _e("1.8 MPI", 1796, "petrol", 140, "1.8"), _e("1.75 TBi", 1742, "petrol", 200, "tbi"), _e("2.2 JTS", 2198, "petrol", 185, "jts"),
    _e("3.2 JTS V6", 3195, "petrol", 260, "3.2 v6"), _e("1.9 JTDm", 1910, "diesel", 150, "1.9 jtdm"),
    _e("2.0 JTDm", 1956, "diesel", 170, "2.0 jtdm"), _e("2.4 JTDm", 2387, "diesel", 210, "2.4 jtdm"))),),
    (_A_TURISMO, _A_LUSSO, _A_SPORT, _A_TURISMO_SPORT, _A_PROGRESSION, _A_DISTINCTIVE, _A_BLACK_LINE, _A_TI,
     _t("Elegante", tier=3), _t("Lusso Q4", "q4", tier=3), _t("Sportwagon", "sportwagon", tier=2)),
    ("saloon", "estate"), "family")
BRERA = _m("Brera", "brera", ("brera",), (_g("mk1", "Brera", 2006, 2010, "939", *_mk(1)),),
           (_t("SV", tier=2), _t("Prodrive", "prodrive", tier=4), _t("Italia Independent", "italia independent", tier=4),
            _p("S", "brera s", engines=(_e("2.2 JTS", 2198, "petrol", 185), _e("3.2 V6", 3195, "petrol", 260)), perf="warm")),
           ("coupe",), "sports")
ALFA_SPIDER = _m("Spider", "spider", ("spider",), (_g("916", "Spider (916)", 1995, 2005, "916", fl=2003),
                                                  _g("939", "Spider (939)", 2006, 2010, "939")),
                 (_A_LUSSO, _t("Limited Edition", "limited edition", tier=3),
                  _t("T.Spark", "t.spark", "twin spark", tier=2), _t("V6", "v6", tier=3, perf="warm"), _t("Exclusive", tier=3)),
                 ("convertible",), "sports")
ALFA_GT = _m("GT", "gt", ("alfa gt", "gt"), (_g("mk1", "GT", 2004, 2010, "937", *_mk(1)),),
             (_A_LUSSO, _A_DISTINCTIVE, _A_BLACK_LINE, _A_SELESPEED, _t("Q2", "q2", tier=3, perf="warm"),
              _t("Cloverleaf", "cloverleaf", "quadrifoglio", tier=4), _t("V6", "3.2 v6", "v6", tier=3, perf="warm")),
             ("coupe",), "sports")
MITO = _m("MiTo", "mito", ("mito",), (_g("mk1", "MiTo", 2008, 2018, "955", *_mk(1), fl=2014, engines=(
    _e("1.4", 1368, "petrol", 78, "1.4"), _e("1.4 TB MultiAir 135", 1368, "petrol", 135, "multiair 135"),
    _e("0.9 TwinAir", 875, "petrol", 105, "twinair"), _e("1.3 JTDm", 1248, "diesel", 95, "1.3 jtdm"),
    _e("1.6 JTDm", 1598, "diesel", 120, "1.6 jtdm"))),),
    (_A_TURISMO, _A_LUSSO, _A_VELOCE_STD, _A_SPRINT, _A_PROGRESSION, _A_DISTINCTIVE, _A_COLLEZIONE, _A_SUPER, _A_SPORTIVA,
     _t("Junior", tier=1), _t("Scighera", tier=4), _t("Elite", tier=3),
     _p("Quadrifoglio Verde", *_QV, slug="quadrifoglio-verde", engines=(
         _e("1.4 TB MultiAir QV", 1368, "petrol", 170, "multiair 170"),))),
    ("hatchback",), "supermini")
GIULIETTA = _m("Giulietta", "giulietta", ("giulietta",), (_g("mk1", "Giulietta (940)", 2010, 2020, "940", *_mk(1), fl=2016, engines=(
    _e("1.4 TB", 1368, "petrol", 120, "1.4 tb"), _e("1.4 TB MultiAir", 1368, "petrol", 170, "multiair"),
    _e("1.75 TBi 240", 1742, "petrol", 240, "tbi", "1750 tbi"), _e("1.6 JTDm", 1598, "diesel", 120, "1.6 jtdm"),
    _e("2.0 JTDm", 1956, "diesel", 170, "2.0 jtdm"))),),
    (_A_TURISMO, _A_LUSSO, _A_VELOCE_STD, _A_PROGRESSION, _A_DISTINCTIVE, _A_COLLEZIONE, _A_EXCLUSIVE, _A_SPORTIVA, _A_SUPER,
     _A_SPECIALE, _A_BUSINESS, _A_TECNICA, _A_SPRINT, _A_EDIZIONE,
     _p("Cloverleaf", *_QV, slug="quadrifoglio-verde", engines=(
         _e("1.75 TBi QV", 1742, "petrol", 235, "tbi 235", years=(2010, 2014)),
         _e("1.75 TBi QV", 1742, "petrol", 240, "tbi 240", years=(2014, 2016))))),
    ("hatchback",), "small-family")
GIULIA = _m("Giulia", "giulia", ("giulia",), (_g("mk1", "Giulia (952)", 2016, 2026, "952", *_mk(1), fl=2022, engines=(
    _e("2.0 Turbo 200", 1995, "petrol", 200, "2.0t 200"), _e("2.0 Turbo 280", 1995, "petrol", 280, "2.0t 280"),
    _e("2.2 JTDm 150", 2143, "diesel", 150, "2.2 150"), _e("2.2 JTDm 180", 2143, "diesel", 180, "2.2 180"),
    _e("2.2 JTDm 210", 2143, "diesel", 210, "2.2 210"))),),
    (_t("Giulia", "base", slug="base", tier=1), _A_SUPER, _A_TECNICA, _A_SPECIALE, _A_LUSSO_TI, _A_VELOCE_WARM, _A_VELOCE_TI,
     _A_TI, _A_SPRINT, _A_ESTREMA, _A_COMPETIZIONE, _A_INTENSA,
     _p("Quadrifoglio", *_QV, perf="super", excludes=("gta", "gtam"), engines=(
         _e("2.9 V6 BiTurbo", 2891, "petrol", 510, "2.9 v6", years=(2016, 2022)),
         _e("2.9 V6 BiTurbo", 2891, "petrol", 520, "2.9 v6", years=(2023, 2026)))),
     _p("GTA / GTAm", "gtam", "gta", slug="gta", perf="super", engines=(_e("2.9 V6 BiTurbo GTA", 2891, "petrol", 540, "2.9 v6"),))),
    ("saloon",), "exec")
STELVIO = _m("Stelvio", "stelvio", ("stelvio",), (_g("mk1", "Stelvio (949)", 2017, 2026, "949", *_mk(1), fl=2022, engines=(
    _e("2.0 Turbo 280", 1995, "petrol", 280, "2.0t"), _e("2.2 JTDm 190", 2143, "diesel", 190, "2.2 190"),
    _e("2.2 JTDm 210", 2143, "diesel", 210, "2.2 210"))),),
    (_A_SUPER, _A_SPECIALE, _A_LUSSO_TI, _A_VELOCE_WARM, _A_VELOCE_TI, _A_TI, _A_SPRINT, _A_ESTREMA, _A_COMPETIZIONE,
     _A_INTENSA, _t("Tributo Italiano", "tributo italiano", tier=4), _t("Milano", tier=2),
     _p("Quadrifoglio", *_QV, perf="super", engines=(
         _e("2.9 V6 BiTurbo", 2891, "petrol", 510, "2.9 v6", years=(2017, 2022)),
         _e("2.9 V6 BiTurbo", 2891, "petrol", 520, "2.9 v6", years=(2023, 2026))))),
    ("suv",), "suv")
ALFA_4C = _m("4C", "4c", ("4c",), (_g("mk1", "4C", 2013, 2020, *_mk(1), engines=(_e("1.75 TBi 240", 1742, "petrol", 240, "tbi"),)),),
             (_t("Coupe", "4c coupe", tier=2), _t("Spider", "spider", "4c spider", tier=3), _t("Launch Edition", "launch edition", tier=3),
              _t("Competizione", tier=4), _t("Italia", tier=4)),
             ("coupe", "convertible"), "sports")
TONALE = _m("Tonale", "tonale", ("tonale",), (_g("mk1", "Tonale", 2022, 2026, *_mk(1), engines=(
    _e("1.5 Hybrid 130", 1469, "hybrid", 130, "hybrid 130"), _e("1.5 Hybrid 160", 1469, "hybrid", 160, "hybrid 160"),
    _e("1.3 PHEV Q4", 1332, "plugin-hybrid", 280, "phev", "q4"))),),
    (_A_SPRINT, _A_TI, _A_VELOCE_STD, _A_SPECIALE, _A_EDIZIONE, _t("Lusso", tier=3)), ("suv",), "suv")
JUNIOR = _m("Junior", "junior", ("junior",), (_g("mk1", "Junior", 2024, 2026, *_mk(1)),),
            (_t("Speciale", tier=3), _t("Ibrida", tier=2), _t("Elettrica", tier=2),
             _p("Veloce", "veloce", engines=(_e("Veloce Electric", None, "electric", 280),))),
            ("suv",), "suv")
ALFA_166 = _m("166", "166", ("166",), (_g("mk1", "166", 1998, 2008, *_mk(1), fl=2003),),
              (_A_LUSSO, _A_SPORT, _A_TURISMO, _t("Super", tier=3)), ("saloon",), "exec")
ALFA_GTV = _m("GTV", "gtv", ("gtv",), (_g("916", "GTV (916)", 1995, 2005, "916", fl=2003),),
              (_A_LUSSO, _t("T.Spark", "t.spark", "twin spark", tier=2), _t("Cup", tier=4),
               _p("V6", "v6", "v6 24v", "3.0 v6", "3.2 v6", perf="warm", engines=(
                   _e("3.0 V6 24v", 2959, "petrol", 220, "3.0 v6"), _e("3.2 V6 24v", 3179, "petrol", 240, "3.2 v6")))),
              ("coupe",), "sports")

ALFA_ROMEO = Make("Alfa Romeo", "alfa-romeo", ("alfa romeo", "alfa-romeo", "alfa", "alfaromeo"), (
    ALFA_145, ALFA_146, ALFA_147, ALFA_156, ALFA_159, BRERA, ALFA_SPIDER, ALFA_GT, MITO, GIULIETTA, GIULIA, STELVIO,
    ALFA_4C, TONALE, JUNIOR, ALFA_166, ALFA_GTV,
))


# ---------------------------------------------------------------------------
# Jeep
# ---------------------------------------------------------------------------

_J_SPORT = _t("Sport", tier=1, excludes=("sport+", "sport plus"))
_J_SPORT_PLUS = _t("Sport+", "sport+", "sport plus", slug="sport-plus", tier=2)
_J_LONGITUDE = _t("Longitude", "longitude", "longitude+", "longitude plus", tier=2)
_J_LIMITED = _t("Limited", tier=3)
_J_OVERLAND = _t("Overland", tier=3)
_J_SUMMIT = _t("Summit", tier=3)
_J_TRAILHAWK = _t("Trailhawk", tier=4)
_J_NIGHT_EAGLE = _t("Night Eagle", "night eagle", tier=4)
_J_LAREDO = _t("Laredo", tier=2)
_J_ALTITUDE = _t("Altitude", tier=3, excludes=("high altitude",))
_J_HIGH_ALTITUDE = _t("High Altitude", "high altitude", tier=3)
_J_UPLAND = _t("Upland", tier=3)
_J_S = _t("S", "s model", "jeep s", tier=3)
_J_80TH = _t("80th Anniversary", "80th anniversary", "80th", tier=3)
_J_75TH = _t("75th Anniversary", "75th anniversary", "75th", tier=3)

WRANGLER = _m("Wrangler", "wrangler", ("wrangler",),
              (_g("tj", "TJ", 1997, 2006, "tj"), _g("jk", "JK", 2007, 2018, "jk"), _g("jl", "JL", 2018, 2026, "jl")),
              (_J_SPORT, _J_OVERLAND, _J_80TH, _J_75TH, _t("Sahara", tier=3), _t("Rubicon", tier=4), _t("Moab", tier=4),
               _t("Night Eagle", "night eagle", tier=4), _t("Black Edition", tier=3), _t("Golden Eagle", "golden eagle", tier=3),
               _t("Islander", tier=3), _t("Mountain", tier=3), _t("Polar", tier=3), _t("Renegade", "wrangler renegade", tier=3)),
              ("suv",), "suv")
CHEROKEE = _m("Cherokee", "cherokee", ("cherokee",),
              (_g("xj", "XJ", 1993, 2001, "xj"), _g("kj", "KJ", 2001, 2008, "kj"), _g("kk", "KK", 2008, 2013, "kk"),
               _g("kl", "KL", 2014, 2019, "kl", fl=2018)),
              (_J_SPORT, _J_LAREDO, _J_LIMITED, _J_OVERLAND, _J_TRAILHAWK, _J_LONGITUDE, _J_NIGHT_EAGLE, _t("Orvis", tier=3),
               _t("Extreme Sport", "extreme sport", tier=2), _t("Renegade", "cherokee renegade", tier=3),
               _t("Jamboree", tier=2), _t("Country", tier=2)),
              ("suv",), "suv", excludes=("grand cherokee",))
GRAND_CHEROKEE = _m("Grand Cherokee", "grand-cherokee", ("grand cherokee",),
                    (_g("zj", "ZJ", 1993, 1998, "zj"), _g("wj", "WJ", 1999, 2004, "wj"), _g("wk", "WK", 2005, 2010, "wk", "wh"),
                     _g("wk2", "WK2", 2011, 2021, "wk2", fl=2014), _g("wl", "WL", 2022, 2026, "wl")),
                    (_J_LAREDO, _J_LIMITED, _J_OVERLAND, _J_SUMMIT, _J_TRAILHAWK, _J_NIGHT_EAGLE, _J_S, _J_75TH, _J_80TH,
                     _t("Orvis", tier=3), _t("Limited Plus", "limited plus", tier=3), _t("Summit Reserve", "summit reserve", tier=3),
                     _p("SRT8", "srt8", "srt-8", "srt 8", gens=("wk", "wk2"), excludes=("trackhawk",), engines=(
                         _e("6.1 HEMI V8", 6059, "petrol", 425, "6.1 hemi", years=(2006, 2010)),
                         _e("6.4 HEMI V8", 6417, "petrol", 468, "6.4 hemi", years=(2012, 2013)))),
                     _p("SRT", "srt", gens=("wk2",), excludes=("srt8", "srt-8", "trackhawk"), engines=(
                         _e("6.4 HEMI V8", 6417, "petrol", 468, "6.4 hemi"),)),
                     _p("Trackhawk", "trackhawk", gens=("wk2",), perf="super", engines=(
                         _e("6.2 HEMI V8 Supercharged", 6166, "petrol", 710, "hellcat"),))),
                    ("suv",), "suv")
COMPASS = _m("Compass", "compass", ("compass",),
             (_g("mk1", "Compass MK49", 2007, 2016, "mk49", *_mk(1), fl=2011), _g("mk2", "Compass MP", 2017, 2026, "mp", *_mk(2), fl=2021)),
             (_J_SPORT, _J_LONGITUDE, _J_LIMITED, _J_TRAILHAWK, _J_NIGHT_EAGLE, _J_S, _J_80TH, _J_UPLAND, _J_ALTITUDE,
              _J_HIGH_ALTITUDE, _t("Opening Edition", "opening edition", tier=3)), ("suv",), "suv")
RENEGADE = _m("Renegade", "renegade", ("renegade",), (_g("mk1", "Renegade", 2015, 2026, *_mk(1), fl=2019),),
              (_J_SPORT, _J_LONGITUDE, _J_LIMITED, _J_TRAILHAWK, _J_NIGHT_EAGLE, _J_S, _J_80TH, _J_UPLAND, _J_ALTITUDE,
               _t("Dawn of Justice", "dawn of justice", tier=3), _t("Opening Edition", "opening edition", tier=3)),
              ("suv",), "suv")
PATRIOT = _m("Patriot", "patriot", ("patriot",), (_g("mk1", "Patriot", 2007, 2010, *_mk(1)),),
             (_J_SPORT, _J_LIMITED), ("suv",), "suv")
COMMANDER = _m("Commander", "commander", ("commander",), (_g("xk", "XK", 2006, 2010, "xk"),),
               (_J_LIMITED, _J_OVERLAND), ("suv",), "suv")
AVENGER = _m("Avenger", "avenger", ("avenger",), (_g("mk1", "Avenger", 2023, 2026, *_mk(1)),),
             (_t("Longitude", tier=2), _t("Altitude", tier=3), _t("Summit", tier=3), _t("Upland", tier=3),
              _t("1st Edition", "1st edition", "first edition", tier=3)), ("suv",), "suv")
GLADIATOR = _m("Gladiator", "gladiator", ("gladiator",), (_g("jt", "JT", 2020, 2026, "jt"),),
               (_t("Overland", tier=3), _t("Rubicon", tier=4), _t("Launch Edition", "launch edition", tier=3)), ("pickup",), "van")

JEEP = Make("Jeep", "jeep", ("jeep",), (WRANGLER, CHEROKEE, GRAND_CHEROKEE, COMPASS, RENEGADE, PATRIOT, COMMANDER, AVENGER, GLADIATOR))


# ---------------------------------------------------------------------------
# Volvo
# ---------------------------------------------------------------------------

_R_DESIGN = ("r-design", "r design", "rdesign", "r-desing", "r desing")
_R_DESIGN_ALL = _R_DESIGN + ("r-design nav", "r design nav", "r-design lux", "r design lux", "r-design pro",
                             "r design pro", "r-design edition", "r design edition")
_POLESTAR_ENG = ("polestar engineered", "polestar-engineered")

_VO_S = _t("S", "volvo s", tier=1)
_VO_ES = _t("ES", tier=2)
_VO_SE = _t("SE", "se", "se nav", tier=2, excludes=("se lux", "se sport"))
_VO_SE_LUX = _t("SE Lux", "se lux", "se lux nav", "se premium", tier=3)
_VO_SE_SPORT = _t("SE Sport", "se sport", tier=3)
_VO_SPORT = _t("Sport", tier=3, excludes=("se sport",))
_VO_LUX = _t("Lux", "lux", "lux nav", tier=3, excludes=("se lux", "r-design lux", "r design lux"))
_VO_SUMMUM = _t("Summum", tier=3)
_VO_EXECUTIVE = _t("Executive", tier=3)
_VO_MOMENTUM = _t("Momentum", "momentum", "momentum pro", "momentum plus", tier=2)
_VO_INSCRIPTION = _t("Inscription", "inscription", "inscription pro", "inscription plus", tier=3)
_VO_R_DESIGN = _t("R-Design", *_R_DESIGN_ALL, tier=4)
_VO_CC = _t("Cross Country", "cross country", "crosscountry", "cc", tier=3)
_VO_KINETIC = _t("Kinetic", tier=2)
_VO_BUSINESS = _t("Business Edition", "business edition", "business", tier=2)
_VO_EDITION = _t("Edition", "edition", "ocean race", "nordic", "nordic+", tier=3)
_VO_CORE = _t("Core", tier=2)
_VO_PLUS = _t("Plus", "plus", tier=3, excludes=("momentum plus", "inscription plus", "nordic+"))
_VO_ULTIMATE = _t("Ultimate", tier=3)
_VO_ULTRA = _t("Ultra", tier=3)
_VO_POLESTAR_ENG = _p("Polestar Engineered", *_POLESTAR_ENG, engines=(
    _e("T8 Twin Engine Polestar Engineered", 1969, "plugin-hybrid", 405, "t8"),
    _e("T8 Recharge Polestar Engineered", 1969, "plugin-hybrid", 455, "t8 455")))
_VO_STD_TRIMS = (_VO_S, _VO_ES, _VO_SE, _VO_SE_LUX, _VO_SE_SPORT, _VO_SPORT, _VO_LUX, _VO_SUMMUM, _VO_EXECUTIVE,
                 _VO_MOMENTUM, _VO_INSCRIPTION, _VO_R_DESIGN, _VO_BUSINESS, _VO_EDITION, _VO_CORE, _VO_PLUS,
                 _VO_ULTIMATE, _VO_KINETIC)

_VO_T5_25 = _e("T5 2.5", 2521, "petrol", 230, "t5", "2.5t", "b5254t")
_VO_T5_20 = _e("T5 2.0 Drive-E", 1969, "petrol", 250, "t5 drive-e")
_VO_D5_24 = _e("D5 2.4", 2400, "diesel", 205, "d5", "2.4d")
_VO_D4_20 = _e("D4 2.0", 1969, "diesel", 190, "d4", "drive-e d4")
_VO_D3_20 = _e("D3 2.0", 1969, "diesel", 150, "d3")
_VO_D2_16 = _e("D2 1.6", 1560, "diesel", 115, "d2", "1.6d", "drive")
_VO_D2_20 = _e("D2 2.0", 1969, "diesel", 120, "d2 2.0")
_VO_T3 = _e("T3", 1498, "petrol", 152, "t3")
_VO_T4 = _e("T4", 1969, "petrol", 190, "t4")
_VO_T6 = _e("T6 3.0", 2953, "petrol", 304, "t6")
_VO_T8 = _e("T8 Twin Engine", 1969, "plugin-hybrid", 390, "t8", "twin engine", "recharge t8")
_VO_B4 = _e("B4 mild hybrid", 1969, "hybrid", 197, "b4")
_VO_B5 = _e("B5 mild hybrid", 1969, "hybrid", 250, "b5")

_VO_POLESTAR = _p("Polestar", "polestar", "polestar edition", excludes=_POLESTAR_ENG + ("polestar optimisation",
                                                                                        "polestar optimised", "polestar performance"),
                  engines=(_e("3.0 T6 Polestar", 2953, "petrol", 350, "t6 polestar", years=(2014, 2016)),
                           _e("2.0 T6 Polestar", 1969, "petrol", 367, "t6 polestar", years=(2016, 2018))))
_VO_R = _p("R", "v70r", "v70 r", "s60r", "s60 r", "volvo r", "re:\\b(?:v70|s60)\\s?r\\b", excludes=_R_DESIGN_ALL,
           years=(2003, 2007), engines=(_e("2.5 T5 R", 2521, "petrol", 300, "2.5t", "b5254t4"),))

V40 = _m("V40", "v40", ("v40",),
         (_g("mk1", "V40 (estate)", 1995, 2004, *_mk(1), fl=2000),
          _g("mk2", "V40 (hatch)", 2012, 2019, *_mk(2), fl=2016, engines=(
              _VO_D2_16, _VO_D2_20, _VO_D3_20, _VO_D4_20, _VO_T3, _VO_T4, _VO_T5_20, _e("T5 2.5 R-Design", 2521, "petrol", 254, "t5")))),
         _VO_STD_TRIMS + (_VO_CC,), ("estate", "hatchback"), "small-family")
V50 = _m("V50", "v50", ("v50",), (_g("mk1", "V50", 2004, 2012, *_mk(1), fl=2008, engines=(
    _e("1.6D DRIVe", 1560, "diesel", 109, "1.6d", "drive"), _e("2.0D", 1998, "diesel", 136, "2.0d"), _e("D5", 2400, "diesel", 180, "d5"),
    _e("1.8", 1798, "petrol", 125, "1.8"), _e("T5", 2521, "petrol", 230, "t5"))),),
    _VO_STD_TRIMS, ("estate",), "small-family")
S40 = _m("S40", "s40", ("s40",), (_g("mk1", "S40 Mk1", 1995, 2004, *_mk(1), fl=2000), _g("mk2", "S40 Mk2", 2004, 2012, *_mk(2), fl=2008)),
         _VO_STD_TRIMS + (_p("T4", "t4", "s40 t4", gens=("mk1",), perf="warm", engines=(_e("1.9 T4", 1855, "petrol", 200, "1.9t"),)),),
         ("saloon",), "small-family")
V60 = _m("V60", "v60", ("v60",),
         (_g("mk1", "V60 Mk1", 2010, 2018, *_mk(1), fl=2013, engines=(_VO_D2_16, _VO_D3_20, _VO_D4_20, _VO_D5_24, _VO_T5_20, _VO_T6,
                                                                       _e("D6 Plug-in Hybrid", 2400, "plugin-hybrid", 285, "d6"))),
          _g("mk2", "V60 Mk2", 2018, 2026, *_mk(2), engines=(_VO_D3_20, _VO_D4_20, _VO_T5_20, _VO_B4, _VO_B5, _VO_T8))),
         _VO_STD_TRIMS + (_VO_CC, _VO_POLESTAR, _VO_POLESTAR_ENG), ("estate",), "family")
S60 = _m("S60", "s60", ("s60",),
         (_g("mk1", "S60 Mk1", 2000, 2009, *_mk(1), fl=2004), _g("mk2", "S60 Mk2", 2010, 2018, *_mk(2), fl=2013),
          _g("mk3", "S60 Mk3", 2019, 2026, *_mk(3), engines=(_VO_B4, _VO_B5, _VO_T8))),
         _VO_STD_TRIMS + (_VO_CC, _VO_POLESTAR, _VO_POLESTAR_ENG, _VO_R), ("saloon",), "family")
V70 = _m("V70", "v70", ("v70",),
         (_g("mk1", "V70 Mk1", 1996, 2000, *_mk(1)), _g("mk2", "V70 Mk2", 2000, 2007, *_mk(2), fl=2004),
          _g("mk3", "V70 Mk3", 2007, 2016, *_mk(3), fl=2013)),
         _VO_STD_TRIMS + (_VO_R, _t("XC", "v70 xc", tier=3), _t("T5", "t5", tier=3, perf="warm")), ("estate",), "family")
V90 = _m("V90", "v90", ("v90",), (_g("mk1", "V90 (1997)", 1997, 1998, *_mk(1)), _g("mk2", "V90", 2016, 2026, *_mk(2), fl=2020, engines=(
    _VO_D4_20, _e("D5 PowerPulse", 1969, "diesel", 235, "d5"), _VO_B4, _VO_B5, _VO_T8))),
    _VO_STD_TRIMS + (_VO_CC,), ("estate",), "exec")
S80 = _m("S80", "s80", ("s80",), (_g("mk1", "S80 Mk1", 1998, 2006, *_mk(1), fl=2003), _g("mk2", "S80 Mk2", 2006, 2016, *_mk(2), fl=2010)),
         _VO_STD_TRIMS + (_t("V8", "v8", "4.4 v8", tier=3, perf="warm"),), ("saloon",), "exec")
S90 = _m("S90", "s90", ("s90",), (_g("mk1", "S90", 2016, 2026, *_mk(1), fl=2020),), _VO_STD_TRIMS, ("saloon",), "exec")
S70 = _m("S70", "s70", ("s70",), (_g("mk1", "S70", 1997, 2000, *_mk(1)),),
         _VO_STD_TRIMS + (_p("T5", "t5", "s70 t5", perf="warm", engines=(_e("2.3 T5", 2319, "petrol", 240, "t5"),)),), ("saloon",), "family")
VOLVO_850 = _m("850", "850", ("850",), (_g("mk1", "850", 1992, 1997, *_mk(1)),),
               (_VO_S, _VO_SE, _t("GLT", tier=2), _t("CD", tier=3),
                _p("T5", "t5", "850 t5", perf="warm", excludes=("t5-r", "t5r", "t-5r"), engines=(_e("2.3 T5", 2319, "petrol", 225, "t5"),)),
                _p("T5-R", "t5-r", "t5r", "t-5r", "850r", "850 r", slug="t5-r",
                   excludes=("r design", "r-design", "rdesign"), engines=(
                    _e("2.3 T5-R", 2319, "petrol", 240, "t5-r", years=(1995, 1995)), _e("2.3 850 R", 2319, "petrol", 250, "850r", years=(1996, 1997))))),
               ("saloon", "estate"), "family")
XC40 = _m("XC40", "xc40", ("xc40", "ex40", "c40", "ec40"),
          (_g("mk1", "XC40", 2018, 2026, *_mk(1), fl=2022, engines=(
              _VO_T3, _VO_T4, _VO_T5_20, _VO_D3_20, _VO_D4_20, _VO_B4, _e("T5 Recharge", 1477, "plugin-hybrid", 262, "t5 recharge"),
              _e("P8 Recharge", None, "electric", 408, "p8", "recharge pure electric"), _e("P6 Recharge", None, "electric", 231, "p6"))),),
          _VO_STD_TRIMS + (_t("First Edition", "first edition", tier=3),), ("suv",), "suv")
XC60 = _m("XC60", "xc60", ("xc60",),
          (_g("mk1", "XC60 Mk1", 2008, 2017, *_mk(1), fl=2013, engines=(_VO_D3_20, _VO_D4_20, _VO_D5_24, _VO_T5_20, _VO_T6)),
           _g("mk2", "XC60 Mk2", 2017, 2026, *_mk(2), fl=2021, engines=(_VO_D4_20, _e("D5 PowerPulse", 1969, "diesel", 235, "d5"),
                                                                          _VO_B4, _VO_B5, _VO_T8))),
          _VO_STD_TRIMS + (_VO_POLESTAR_ENG, _t("Polestar", "polestar", tier=4, excludes=_POLESTAR_ENG)),
          ("suv",), "suv")
XC70 = _m("XC70", "xc70", ("xc70", "v70 xc"),
          (_g("mk1", "XC70 Mk1", 2000, 2007, *_mk(1), fl=2004), _g("mk2", "XC70 Mk2", 2007, 2016, *_mk(2), fl=2013)),
          _VO_STD_TRIMS, ("estate", "suv"), "suv")
XC90 = _m("XC90", "xc90", ("xc90",),
          (_g("mk1", "XC90 Mk1", 2002, 2014, *_mk(1), fl=2006, engines=(_VO_D5_24, _e("2.9 T6", 2922, "petrol", 272, "t6"),
                                                                         _e("4.4 V8", 4414, "petrol", 315, "v8"))),
           _g("mk2", "XC90 Mk2", 2015, 2026, *_mk(2), fl=2019, engines=(_e("D5 PowerPulse", 1969, "diesel", 235, "d5"),
                                                                         _VO_B5, _VO_T8, _e("T6", 1969, "petrol", 320, "t6")))),
          _VO_STD_TRIMS + (_t("Excellence", tier=3),), ("suv",), "suv")
C30 = _m("C30", "c30", ("c30",), (_g("mk1", "C30", 2007, 2013, *_mk(1), fl=2010, engines=(
    _e("1.6", 1596, "petrol", 100, "1.6"), _e("1.6D DRIVe", 1560, "diesel", 109, "1.6d", "drive"), _e("D2", 1560, "diesel", 115, "d2"),
    _e("2.0D / D3", 1998, "diesel", 136, "2.0d", "d3"), _e("D4/D5", 2400, "diesel", 180, "d5", "d4"), _e("T5", 2521, "petrol", 230, "t5"))),),
    _VO_STD_TRIMS + (_t("Electric", "c30 electric", tier=3),
                     _p("Polestar", "polestar", engines=(_e("2.5 T5 Polestar", 2521, "petrol", 250, "t5"),))),
    ("hatchback",), "small-family")
C70 = _m("C70", "c70", ("c70",), (_g("mk1", "C70 Mk1", 1997, 2005, *_mk(1)), _g("mk2", "C70 Mk2", 2006, 2013, *_mk(2), fl=2010)),
         _VO_STD_TRIMS + (_t("T5", "t5", tier=3, perf="warm"),), ("convertible", "coupe"), "family")
EX30 = _m("EX30", "ex30", ("ex30",), (_g("mk1", "EX30", 2024, 2026, *_mk(1), engines=(
    _e("Single Motor", None, "electric", 272, "single motor"), _e("Twin Motor Performance", None, "electric", 428, "twin motor"))),),
    (_VO_CORE, _VO_PLUS, _VO_ULTRA, _t("Cross Country", "cross country", tier=3)), ("suv",), "suv")
EX90 = _m("EX90", "ex90", ("ex90",), (_g("mk1", "EX90", 2024, 2026, *_mk(1)),), (_VO_PLUS, _VO_ULTRA), ("suv",), "suv")

VOLVO = Make("Volvo", "volvo", ("volvo",), (
    V40, V50, S40, V60, S60, V70, V90, S80, S90, S70, VOLVO_850, XC40, XC60, XC70, XC90, C30, C70, EX30, EX90,
))


MAKES = [FORD, VAUXHALL, PEUGEOT, CITROEN, DS, RENAULT, DACIA, FIAT, ABARTH, ALFA_ROMEO, JEEP, VOLVO]
