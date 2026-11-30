import contextlib

from alembic import context
from sqlalchemy import create_engine, pool

from app.core.config import Settings
from app.db.base import Base
import app.models

target_metadata = Base.metadata
connection = context.config.attributes.get("connection")
url = None
if connection is None:
    settings = Settings()
    url = settings.migration_database_url or settings.database_url
    if not url:
        raise RuntimeError("Set MIGRATION_DATABASE_URL or DATABASE_URL in backend/.env.")

if context.is_offline_mode():
    context.configure(url=url, target_metadata=target_metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()
else:
    engine = None if connection is not None else create_engine(url, poolclass=pool.NullPool, hide_parameters=True, connect_args={"connect_timeout": 5})
    active_connection = connection if connection is not None else engine.connect()
    with active_connection if connection is None else contextlib.nullcontext(active_connection):
        context.configure(connection=active_connection, target_metadata=target_metadata, compare_type=True)
        with context.begin_transaction():
            context.run_migrations()
    if engine is not None:
        engine.dispose()
