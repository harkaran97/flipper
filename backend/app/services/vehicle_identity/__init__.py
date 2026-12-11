"""
vehicle_identity

Deterministic UK vehicle identification: a catalogue (catalogue/, schema.py) of make →
model → generations / trims / engines, a decoder that turns a listing title plus eBay
item specifics into a VehicleIdentity, and a matcher that only accepts apples-to-apples
comparables (a Golf R is not a GTI is not a GTD is not a GT is not an R-Line).

    from app.services.vehicle_identity import decode, compare
    subject = decode("2009 VW Golf GT 2.0 TDI 140", specifics)
    result = compare(subject, decode(comp_title))      # MatchResult(tier, reasons)
"""
from app.services.vehicle_identity.decoder import decode, warm_up
from app.services.vehicle_identity.identity import MATCH_TIERS, MatchResult, VehicleIdentity
from app.services.vehicle_identity.matching import compare, identity_key, tier_rank, widen
from app.services.vehicle_identity.normalise import normalise

__all__ = [
    "MATCH_TIERS", "MatchResult", "VehicleIdentity", "compare", "decode", "identity_key",
    "normalise", "tier_rank", "warm_up", "widen",
]
