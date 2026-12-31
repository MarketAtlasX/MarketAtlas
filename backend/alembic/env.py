import os
import sys
from logging.config import fileConfig

from sqlalchemy import engine_from_config, pool

from alembic import context

# ---------------------------------------------------------------------------
# Make the app package importable from the alembic/ subdirectory
# ---------------------------------------------------------------------------
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.config import settings
from app.database import Base
from app.models.chat import (
    ChatMessage,  # noqa: F401
    Conversation,  # noqa: F401
)
from app.models.country import Country  # noqa: F401
from app.models.entity import Entity  # noqa: F401
from app.models.entity_relationship import EntityRelationship  # noqa: F401

# Import all models so that Base.metadata is fully populated for autogenerate
from app.models.event import Event  # noqa: F401
from app.models.event_entity import EventEntity  # noqa: F401
from app.models.live_event import (
    EventAffectedAsset,  # noqa: F401
    EventAlert,  # noqa: F401
    EventImpact,  # noqa: F401
    EventNewsArticle,  # noqa: F401
    LiveEvent,  # noqa: F401
    UserEventFilter,  # noqa: F401
)
from app.models.market_price import MarketPrice  # noqa: F401
from app.models.military_relation import MilitaryRelation  # noqa: F401
from app.models.port import Port  # noqa: F401
from app.models.portfolio import (
    Portfolio,  # noqa: F401
    SectorCache,  # noqa: F401
    SimulationRun,  # noqa: F401
)
from app.models.raw_event import RawEvent  # noqa: F401
from app.models.signal import Signal  # noqa: F401
from app.models.trade import (  # noqa: F401
    Trade,
    Watchlist,
)
from app.models.trade_route import TradeRoute  # noqa: F401
from app.models.user import User  # noqa: F401
from app.models.watchlist_alert import (  # noqa: F401
    WatchlistAlertEvalRun,
    WatchlistAlertEvent,
    WatchlistAlertRule,
)

# ---------------------------------------------------------------------------
# Alembic configuration
# ---------------------------------------------------------------------------
config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata

# Use the computed sync URL from settings — avoids fragile manual replacement
config.set_main_option("sqlalchemy.url", settings.sync_database_url.replace("%", "%%"))


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode (generates SQL without a live DB)."""
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode (connects to the DB directly)."""
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
        url=config.get_main_option("sqlalchemy.url"),
    )
    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
