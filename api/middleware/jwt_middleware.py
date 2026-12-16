import hmac
import os

from fastapi import Depends, Header, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import text

from api.db.database import AsyncSessionLocal
from api.db.tenant import tenant_schema, use_schema
from api.utils.security import decode_jwt_token

reusable_oauth2 = HTTPBearer(scheme_name="Bearer", auto_error=False)


def _unauthorized(detail: str) -> HTTPException:
    return HTTPException(status.HTTP_401_UNAUTHORIZED, detail, {"WWW-Authenticate": "Bearer"})


async def get_current_user(
    auth: HTTPAuthorizationCredentials | None = Depends(reusable_oauth2),
) -> dict:
    """Authentication: who is calling, and do they belong to this tenant?"""
    if auth is None:
        raise _unauthorized("Authentication credentials were not provided")
    payload = decode_jwt_token(auth.credentials)

    schema = tenant_schema.get()
    if schema == "public" or schema != payload.get("tenant"):
        raise _unauthorized("Token is not valid for this workspace")

    # Read the role from the database, so a demoted or deleted user loses
    # access immediately instead of when the token expires.
    async with AsyncSessionLocal() as session:
        await use_schema(session, schema)
        row = (await session.execute(
            text("SELECT role::text, is_owner FROM users WHERE id = :id"),
            {"id": payload.get("sub")},
        )).first()
    if row is None:
        raise _unauthorized("User no longer exists")
    return {**payload, "role": row[0], "is_owner": bool(row[1])}


async def require_admin(user: dict = Depends(get_current_user)) -> dict:
    """Authorization: is this user an admin of their own organisation?"""
    if user["role"] != "ROLE_ADMIN":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Admin role required")
    return user


async def require_platform_admin(x_platform_key: str | None = Header(None)) -> None:
    """For operations across all tenants. A tenant admin must not pass this."""
    expected = os.getenv("PLATFORM_ADMIN_KEY")
    if not expected or not x_platform_key or not hmac.compare_digest(
        x_platform_key.encode(), expected.encode()
    ):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Platform admin key required")
