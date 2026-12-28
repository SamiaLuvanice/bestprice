from logging.config import fileConfig

from sqlalchemy import create_engine, pool

from alembic import context
from app.auth import models as auth_models  # noqa: F401
from app.db import Base, database_url
from app.discovery import favorite_models  # noqa: F401
from app.discovery import models as discovery_models  # noqa: F401
from app.monitoring import models as monitoring_models  # noqa: F401
from app.products import models  # noqa: F401
from app.research import models as research_models  # noqa: F401

config = context.config
if config.config_file_name:
    fileConfig(config.config_file_name, disable_existing_loggers=False)
target_metadata = Base.metadata


def run_migrations_offline() -> None:
    context.configure(
        url=database_url(), target_metadata=target_metadata,
        literal_binds=True, dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    engine = create_engine(database_url(), poolclass=pool.NullPool)
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()
    engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
