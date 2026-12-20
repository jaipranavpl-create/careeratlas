"""Alembic environment for CareerAtlas.

The database URL comes from the application's configuration (DATABASE_URL env var),
never from alembic.ini, so credentials are not stored in the repository and are never
printed: only the masked host/database name is logged.
"""
import logging
import sys
from logging.config import fileConfig
from pathlib import Path

from alembic import context
from sqlalchemy import engine_from_config, pool

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import models  # noqa: E402,F401  (registers all tables on Base.metadata)
import os  # noqa: E402

from app.config import DATABASE_URL, mask_database_url, normalize_database_url  # noqa: E402
from app.database import Base  # noqa: E402

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name, disable_existing_loggers=False)
log = logging.getLogger("alembic.env")

target_metadata = Base.metadata


def _url() -> str:
    # Neon recommends the DIRECT (non "-pooler") connection for schema changes; the app itself
    # uses the pooled DATABASE_URL. Falls back to DATABASE_URL when no separate URL is set.
    explicit = (os.getenv("MIGRATION_DATABASE_URL", "") or os.getenv("DATABASE_URL", "")).strip()
    if not explicit:
        # Never fall back to the app's built-in development database (backend/talentlens.db):
        # a missing or mistyped variable must not migrate the developer's real local data.
        raise SystemExit("Refusing to migrate: set DATABASE_URL (or MIGRATION_DATABASE_URL) explicitly. "
                         "The local SQLite development database is upgraded by the app itself.")
    url = normalize_database_url(os.getenv("MIGRATION_DATABASE_URL", "")) or DATABASE_URL
    if not url:
        raise SystemExit("DATABASE_URL is not set")
    if url.startswith("sqlite"):
        target = Path(url.split("///", 1)[-1].split("?", 1)[0])
        dev_db = Path(__file__).resolve().parent.parent / "talentlens.db"
        try:
            same = target.resolve() == dev_db.resolve()
        except OSError:
            same = False
        if same:
            raise SystemExit("Refusing to migrate the local development database (backend/talentlens.db). "
                             "It is upgraded in place by the app; migrate a copy instead.")
    return url


def run_migrations_offline() -> None:
    context.configure(url=_url(), target_metadata=target_metadata, literal_binds=True,
                      dialect_opts={"paramstyle": "named"}, render_as_batch=True, compare_type=True)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    url = _url()
    log.info("Migrating %s", mask_database_url(url))
    section = config.get_section(config.config_ini_section, {})
    section["sqlalchemy.url"] = url.replace("%", "%%")
    connectable = engine_from_config(section, prefix="sqlalchemy.", poolclass=pool.NullPool)
    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            render_as_batch=connection.dialect.name == "sqlite",  # SQLite needs batch ALTERs
            compare_type=True,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
