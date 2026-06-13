"""Alembic environment configuration for RecruitFlow."""
import os, sys
from logging.config import fileConfig
from sqlalchemy import engine_from_config, pool
from alembic import context

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Override sqlalchemy.url with DATABASE_PATH env var if set
db_path = os.environ.get('DATABASE_PATH')
if db_path:
    config.set_main_option('sqlalchemy.url', f"sqlite:///{db_path}")
else:
    # Default: same directory as this file + /recruits.db
    basedir = os.path.dirname(os.path.dirname(__file__))
    config.set_main_option('sqlalchemy.url', f"sqlite:///{os.path.join(basedir, 'recruits.db')}")

target_metadata = None

def run_migrations_offline() -> None:
    url = config.get_main_option("sqlalchemy.url")
    context.configure(url=url, target_metadata=target_metadata, literal_binds=True, dialect_opts={"paramstyle": "named"})
    with context.begin_transaction():
        context.run_migrations()

def run_migrations_online() -> None:
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()

if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
