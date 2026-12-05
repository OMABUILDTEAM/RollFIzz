from typing import Literal
from uuid import UUID

from pydantic import BaseModel

Role = Literal["student", "interviewer", "admin", "college"]


class MeResponse(BaseModel):
    id: UUID
    role: Role
    email: str
    full_name: str | None = None
    college_id: UUID | None = None
