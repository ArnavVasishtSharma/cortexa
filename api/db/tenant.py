from contextvars import ContextVar
from typing import AsyncGenerator

from sqlalchemy import event, text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session

from .database import AsyncSessionLocal

tenant_schema: ContextVar[str] = ContextVar("tenant_schema", default="public")

# is_local=true means the setting ends with the transaction, so it can never
# travel with a pooled connection into another tenant's request.
_SET_PATH = text("SELECT set_config('search_path', :path, true)")


def _path(schema: str) -> str:
    quoted = '"' + schema.replace('"', '""') + '"'
    # public stays on the path because the pgvector type and operators live there
    return quoted if schema == "public" else f"{quoted}, public"


@event.listens_for(Session, "after_begin")
def _scope_transaction(session, transaction, connection):
    connection.execute(_SET_PATH, {"path": _path(session.info.get("schema", "public"))})


async def use_schema(session: AsyncSession, schema: str) -> None:
    """Scope this session (every transaction it opens) to one schema."""
    session.info["schema"] = schema
    if session.in_transaction():
        await session.execute(_SET_PATH, {"path": _path(schema)})


async def get_db_tenant() -> AsyncGenerator[AsyncSession, None]:
    """A session scoped to the tenant chosen by TenantMiddleware."""
    async with AsyncSessionLocal() as session:
        await use_schema(session, tenant_schema.get())
        yield session


async def get_db_public() -> AsyncGenerator[AsyncSession, None]:
    """A session scoped to the public (platform-wide) schema."""
    async with AsyncSessionLocal() as session:
        await use_schema(session, "public")
        yield session
