"""
catalogue/

Flipper's deterministic UK vehicle catalogue. Each module in this package defines
MAKES: list[Make] (see ../schema.py). all_makes() collects them; a make defined in
two modules is an error.
"""
import importlib
import pkgutil
from functools import lru_cache

from app.services.vehicle_identity.schema import Make


@lru_cache(maxsize=1)
def all_makes() -> tuple[Make, ...]:
    makes: dict[str, Make] = {}
    for info in sorted(pkgutil.iter_modules(__path__), key=lambda i: i.name):
        if info.name.startswith("_"):
            continue
        module = importlib.import_module(f"{__name__}.{info.name}")
        for make in getattr(module, "MAKES", []):
            if make.slug in makes:
                raise ValueError(f"make {make.slug!r} defined twice (catalogue.{info.name})")
            makes[make.slug] = make
    return tuple(makes.values())
