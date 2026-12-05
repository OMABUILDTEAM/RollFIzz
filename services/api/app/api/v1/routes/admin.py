from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends

from app.api.deps import require_roles
from app.core.security import CurrentUser

router = APIRouter(tags=["admin"])


@router.get("/admin/whoami")
async def admin_whoami(
    user: Annotated[CurrentUser, Depends(require_roles("admin"))],
) -> dict[str, str | UUID]:
    """Guard-proof endpoint: only the admin role can reach it."""
    return {"id": user.id, "role": user.role}
