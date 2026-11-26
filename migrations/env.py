import asyncio

from alembic import context
from sqlalchemy.schema import CreateSchema
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import get_settings
from app.core.db import Base
import app.models  # noqa: F401

target_metadata = Base.metadata


def configure(connection):
    context.configure(connection=connection, target_metadata=target_metadata,
                      include_schemas=True, version_table_schema="creator")
    with context.begin_transaction():
        context.run_migrations()


async def online():
    engine = create_async_engine(get_settings().database_url, poolclass=NullPool, hide_parameters=True)
    async with engine.begin() as conn:
        await conn.execute(CreateSchema("creator", if_not_exists=True))
        await conn.run_sync(configure)
    await engine.dispose()


if context.is_offline_mode():
    context.configure(url=get_settings().database_url, target_metadata=target_metadata,
                      literal_binds=True, version_table_schema="creator")
    with context.begin_transaction():
        context.run_migrations()
else:
    asyncio.run(online())
