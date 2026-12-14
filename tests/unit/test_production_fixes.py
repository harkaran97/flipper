"""
test_production_fixes.py

Regressions found in production logs after the vehicle identity release (Dec 2026):
- a failed live AI call returned STUB_AI_RESPONSE, storing a made-up timing-chain fault
- eBay's Model aspect silently ignored free-text models and returned 200 unrelated cars
- aware vs naive DB timestamps crashed valuations at the LinkUp cache check

Run from the repo root:
    python -m pytest tests/unit/test_production_fixes.py -v
"""
import asyncio
import os
import sys
import types
from datetime import datetime, timedelta, timezone

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../backend"))

from app.adapters.ebay.sold import _mostly_this_model
from app.services import ai_service
from app.services.ai_service import AIUnavailableError
from app.services.equivalents import catalogue_names
from app.services.market_valuator import _utc_naive
from app.services.vehicle_identity import decode


def _call_ai():
    return asyncio.run(ai_service.detect_problems_ai(
        make="Vauxhall", model="Corsa", year=2016, fuel_type="Petrol", engine_code=None,
        title="Vauxhall Corsa 1.4 SRi", description="runs fine", known_fault_count=0,
        has_unknown_faults=False,
    ))


def test_live_ai_failure_raises_instead_of_stub(monkeypatch):
    monkeypatch.setattr(ai_service.settings, "anthropic_api_key", "sk-ant-test-key-123")

    class _Boom:
        def __init__(self, *a, **k):
            self.messages = self

        async def create(self, **k):
            raise RuntimeError("credit balance is too low")

    monkeypatch.setitem(sys.modules, "anthropic", types.SimpleNamespace(AsyncAnthropic=_Boom))
    with pytest.raises(AIUnavailableError):
        _call_ai()


def test_no_api_key_still_returns_stub(monkeypatch):
    monkeypatch.setattr(ai_service.settings, "anthropic_api_key", "")
    assert _call_ai() is ai_service.STUB_AI_RESPONSE


@pytest.mark.parametrize("title,make,model", [
    ("CLIO TECHNO 1.6 HYBRID AUTOMATIC 2025", "Renault", "Clio"),
    ("Vauxhall CROSSLAND SRI NAV TURBO 2021", "Vauxhall", "Crossland"),
    ("Mercedes E220d AMG Line 2019", "Mercedes-Benz", "E-Class"),
])
def test_catalogue_names_clean_free_text_models(title, make, model):
    got_make, got_model = catalogue_names(decode(title))
    assert got_make == make
    assert got_model.lower().startswith(model.lower())


def test_catalogue_names_unknown():
    assert catalogue_names(None) == (None, None)
    assert catalogue_names(decode("blue car for sale")) == (None, None)


def test_unrelated_ebay_results_are_detected():
    unrelated = [{"title": t} for t in (
        "Range Rover Sport SDV6 HSE 2016", "Nissan 300zx Twin Turbo", "Audi A6 Le Mans S Line",
        "BMW 320d M Sport", "Renault Clio 1.2 Dynamique")]
    assert not _mostly_this_model(unrelated, "Clio")
    related = [{"title": t} for t in (
        "Renault Clio 1.5 dCi", "RENAULT CLIO RS 200", "Clio Techno hybrid", "Renault Captur")]
    assert _mostly_this_model(related, "Clio")


def test_utc_naive_handles_both_kinds():
    naive = datetime(2026, 12, 12, 9, 0)
    aware = datetime(2026, 12, 12, 9, 0, tzinfo=timezone.utc)
    assert _utc_naive(naive) == naive
    assert _utc_naive(aware) == naive
    assert _utc_naive(aware) + timedelta(days=1) > datetime(2026, 12, 12)
    assert _utc_naive(None) is None


def test_reprice_restores_created_at_as_naive():
    from app.api.reprice_feed import _utc_naive as reprice_naive
    aware = datetime(2026, 3, 24, 22, 47, 35, tzinfo=timezone.utc)
    restored = reprice_naive(aware)
    assert restored.tzinfo is None and restored == datetime(2026, 3, 24, 22, 47, 35)
