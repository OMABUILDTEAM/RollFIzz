from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.deps import get_current_user
from app.core.security import CurrentUser
from app.schemas.me import MeResponse

router = APIRouter(tags=["identity"])


@router.get("/me", response_model=MeResponse)
async def me(user: Annotated[CurrentUser, Depends(get_current_user)]) -> MeResponse:
    return MeResponse(
        id=user.id,
        role=user.role,  # type: ignore[arg-type]
        email=user.email,
        full_name=user.full_name,
        college_id=user.college_id,
    )
