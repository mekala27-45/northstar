import os

from alembic import context
from sqlmodel import SQLModel

from packages.api.store import make_engine

engine = make_engine(os.environ["NORTHSTAR_DATABASE_URL"])
with engine.connect() as connection:
    context.configure(connection=connection, target_metadata=SQLModel.metadata)
    with context.begin_transaction():
        context.run_migrations()
