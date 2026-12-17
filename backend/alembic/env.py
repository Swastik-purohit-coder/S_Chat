"""Alembic migration environment configured for Neon PostgreSQL over pg8000."""

from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine, pool

from app.core.config import DATABASE_URL, DIRECT_DATABASE_URL
from app.core.database import Base, normalize_neon_pg8000_url
import app.models  # noqa: F401 - register all SQLAlchemy models onto Base.metadata

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def _get_migration_url_and_args() -> tuple[str, dict[str, object]]:
    # Prefer Neon's direct unpooled endpoint for DDL migrations when configured.
    raw_url = DIRECT_DATABASE_URL or DATABASE_URL
    return normalize_neon_pg8000_url(raw_url)


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode."""
    url, _ = _get_migration_url_and_args()
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        compare_type=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode using NullPool so connections close cleanly."""
    url, connect_args = _get_migration_url_and_args()
    connectable = create_engine(
        url,
        connect_args=connect_args,
        poolclass=pool.NullPool,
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
