"""Alembic uses the same environment and connection configuration as the app."""

from alembic import context

from database.engine import configured_values, database_url, make_engine
from database.models import Base

url = database_url(configured_values().get("DATABASE_URL"))
metadata = Base.metadata

if context.is_offline_mode():
    context.configure(dialect_name=url.get_backend_name(), target_metadata=metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()
else:
    engine = make_engine(url)
    try:
        with engine.begin() as connection:
            context.configure(connection=connection, target_metadata=metadata)
            with context.begin_transaction():
                context.run_migrations()
    finally:
        engine.dispose()
