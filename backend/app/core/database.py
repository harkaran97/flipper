from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from config import settings


def _fix_database_url(url: str) -> str:
    """Railway provides postgresql:// but asyncpg needs postgresql+asyncpg://"""
    if url.startswith("postgresql://"):
        return url.replace("postgresql://", "postgresql+asyncpg://", 1)
    if url.startswith("postgres://"):
        return url.replace("postgres://", "postgresql+asyncpg://", 1)
    return url


database_url = _fix_database_url(settings.database_url)
engine = create_async_engine(database_url, echo=False)

AsyncSessionLocal = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionLocal() as session:
        yield session


# Columns added by migrations 015–017 (same statements, ADD COLUMN IF NOT EXISTS only).
_COLUMNS_SAFETY_NET = [
    "ALTER TABLE listings ADD COLUMN IF NOT EXISTS image_urls JSON",
    "ALTER TABLE listings ADD COLUMN IF NOT EXISTS location_town VARCHAR(100)",
    "ALTER TABLE listings ADD COLUMN IF NOT EXISTS listed_at TIMESTAMP WITH TIME ZONE",
    "ALTER TABLE listings ADD COLUMN IF NOT EXISTS distance_miles DOUBLE PRECISION",
    "ALTER TABLE detected_faults ADD COLUMN IF NOT EXISTS evidence TEXT",
    "ALTER TABLE detected_faults ADD COLUMN IF NOT EXISTS explanation TEXT",
    "ALTER TABLE market_values ADD COLUMN IF NOT EXISTS comparables_json JSON",
    "ALTER TABLE comparable_listings ADD COLUMN IF NOT EXISTS engine_cc INTEGER",
    "ALTER TABLE comparable_listings ADD COLUMN IF NOT EXISTS fuel VARCHAR(20)",
    "ALTER TABLE comparable_listings ADD COLUMN IF NOT EXISTS transmission VARCHAR(20)",
    "ALTER TABLE comparable_listings ADD COLUMN IF NOT EXISTS variant VARCHAR(50)",
    "ALTER TABLE comparable_listings ADD COLUMN IF NOT EXISTS performance BOOLEAN",
    "ALTER TABLE comparable_listings ADD COLUMN IF NOT EXISTS details_fetched_at TIMESTAMP WITHOUT TIME ZONE",
    "ALTER TABLE listings ADD COLUMN IF NOT EXISTS fault_detection VARCHAR(20)",
]


async def init_db() -> None:
    from app.models.base import Base
    # Import all models so they are registered with Base.metadata
    import app.models.listing  # noqa: F401
    import app.models.vehicle  # noqa: F401
    import app.models.fault  # noqa: F401
    import app.models.repair_estimate  # noqa: F401
    import app.models.market_value  # noqa: F401
    import app.models.opportunity  # noqa: F401
    import app.models.common_problem  # noqa: F401
    import app.models.car  # noqa: F401
    import app.models.cars_common_problems  # noqa: F401
    import app.models.exterior_condition  # noqa: F401
    import app.models.fault_part  # noqa: F401
    import app.models.parts_search_result  # noqa: F401
    import app.models.user_settings  # noqa: F401
    import app.models.parts_price_cache  # noqa: F401
    import app.models.linkup_market_value_cache  # noqa: F401
    import app.models.listing_fault_outcome  # noqa: F401
    import app.models.parts_price_observation  # noqa: F401
    import app.models.comparable_listing  # noqa: F401
    import app.models.valuation_index  # noqa: F401
    import app.models.sold_observation  # noqa: F401

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        # create_all never adds columns to existing tables. If a migration was
        # skipped (Railway's pre-deploy `alembic stamp head` did this to 015/016),
        # every query on the new columns fails — so add them here too, idempotently.
        if conn.dialect.name == "postgresql":
            from sqlalchemy import text
            for stmt in _COLUMNS_SAFETY_NET:
                await conn.execute(text(stmt))
