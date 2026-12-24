"""Runs migrations as the owner role, from GOS_MIGRATION_DATABASE_URL."""

import os

from alembic import context
from sqlalchemy import NullPool, create_engine, text

from gradeorsell.models import Base

url = os.environ.get("GOS_MIGRATION_DATABASE_URL")
if not url:
    raise SystemExit("Set GOS_MIGRATION_DATABASE_URL to the owner role's connection.")

if context.is_offline_mode():
    context.configure(url=url, target_metadata=Base.metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()
else:
    with create_engine(url, poolclass=NullPool).connect() as connection:
        # Give up instead of queueing behind a long query and blocking everyone else.
        connection.execute(text("SET lock_timeout = '10s'"))
        connection.commit()
        context.configure(connection=connection, target_metadata=Base.metadata, compare_type=True)
        with context.begin_transaction():
            context.run_migrations()
