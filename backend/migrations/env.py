from alembic import context
from sqlalchemy import create_engine

from config import get_settings

url = context.config.get_main_option("sqlalchemy.url") or get_settings().owner_database_url
if not url:
    raise RuntimeError("MEDFLOW_OWNER_DATABASE_URL is required for migrations")

engine = create_engine(url)
with engine.connect() as connection:
    context.configure(connection=connection)
    with context.begin_transaction():
        context.run_migrations()
engine.dispose()
