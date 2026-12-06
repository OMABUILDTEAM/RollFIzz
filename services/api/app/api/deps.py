from collections.abc import Awaitable, Callable
from typing import Annotated
from uuid import UUID

import structlog
from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError, unauthorized
from app.core.security import CurrentUser
from app.db.models import Profile
from app.db.session import get_session

SessionDep = Annotated[AsyncSession, Depends(get_session)]


async def get_current_user(request: Request, session: SessionDep) -> CurrentUser:
    authorization = request.headers.get("Authorization", "")
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        raise unauthorized()

    verifier = request.app.state.token_verifier
    claims = verifier.verify(token.strip())

    try:
        user_id = UUID(str(claims["sub"]))
    except (KeyError, ValueError) as exc:
        raise unauthorized("Invalid authentication token") from exc

    profile = await session.get(Profile, user_id)
    if profile is None:
        raise AppError(
            "profile_missing",
            "No profile exists for this account. Contact support.",
            403,
        )

    user = CurrentUser(
        id=profile.id,
        role=profile.role,
        email=profile.email,
        full_name=profile.full_name,
        college_id=profile.college_id,
    )
    structlog.contextvars.bind_contextvars(user_id=str(user.id), role=user.role)
    return user


def require_roles(*roles: str) -> Callable[..., Awaitable[CurrentUser]]:
    async def guard(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
        if user.role not in roles:
            raise AppError("forbidden", "You do not have access to this resource", 403)
        return user

    return guard


async def require_college_scope(
    college_id: UUID,
    user: CurrentUser = Depends(get_current_user),
) -> CurrentUser:
    """Use on every college route so one college can never read another's rows."""
    if user.role != "college" or user.college_id != college_id:
        raise AppError("forbidden", "You do not have access to this resource", 403)
    return user
