from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str = "postgresql+asyncpg://postgres:password@localhost:5432/flipper"
    anthropic_api_key: str = ""
    ebay_app_id: str = ""
    ebay_cert_id: str = ""
    linkup_api_key: str = ""
    ebay_stub: bool = True
    linkup_stub: bool = True
    environment: str = "development"
    log_level: str = "INFO"
    poll_interval_seconds: int = 180
    opportunity_score_threshold: float = 0.6
    alert_score_threshold: float = 0.6
    alert_distance_miles: int = 50
    seed_data: bool = False

    # eBay compliance
    ebay_verification_token: str = ""  # Set via EBAY_VERIFICATION_TOKEN env var

    # eBay location filter
    ebay_max_distance_miles: int = 50  # Max distance from user_postcode for eBay listings

    # eBay search price filter (pence)
    min_price_pence: int = 100000   # £1,000 — set MIN_PRICE_PENCE in Railway
    max_price_pence: int = 1500000  # £15,000 — set MAX_PRICE_PENCE in Railway

    # Scoring guard: market value above this multiple of the asking price is
    # implausible (a part, a typo or a scam) and is excluded.
    max_value_to_price_ratio: float = 10.0

    # Valuation (TASK_041): comparables are ASKING prices; cars sell below asking
    ask_to_sale_factor: float = 0.90
    linkup_cache_days: int = 30        # LinkUp comparables cached per model
    linkup_empty_cache_days: int = 7   # empty LinkUp answers cached for less
    comps_detail_fetch_max: int = 30   # eBay item-detail calls per valuation (year + mileage)
    valuation_index_days: int = 30     # an equivalent's comparables are re-searched at most monthly
    valuation_nearest_max: int = 12    # nearest-mileage comparables used from the index per car

    # Sold prices (adapters/ebay/insights.py + services/sold_tracker.py)
    ebay_insights_enabled: bool = False      # Marketplace Insights is a restricted API — on only once approved
    ebay_insights_lookback_days: int = 90    # sold items searched back this far
    ebay_insights_max_models_per_run: int = 20  # Insights calls per sold-tracker run (one per make/model)
    sold_tracker_absent_days: int = 3        # a comparable unseen this long (its model seen since) has ended
    sold_tracker_relist_days: int = 21       # same car reappearing under a new URL within this → relisted
    sold_tracker_lookback_days: int = 120    # comparable_listings rows older than this are not tracked
    sold_tracker_verify_enabled: bool = False  # confirm endings with eBay Browse getItem
    sold_tracker_verify_max: int = 50        # getItem calls per sold-tracker run
    delisted_to_sale_factor: float = 0.95    # "probably sold" listings sold close to their last asking price
    sold_basis_min_sold: int = 5             # matched sold cars needed to value on sold prices alone

    # Parts pricing service
    parts_stub: bool = True           # master override — True forces ALL adapters to stub
    ebay_parts_live: bool = False     # when True AND parts_stub=False, eBay parts runs live
    user_postcode: str = "LE4 8JF"  # Default postcode for delivery calculation
    parts_cache_ttl_hours: int = 24  # How long to cache parts pricing results
    scraper_timeout_seconds: int = 5  # Per-adapter HTTP timeout

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
