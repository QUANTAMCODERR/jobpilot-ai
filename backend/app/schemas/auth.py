from pydantic import BaseModel


class CurrentUserResponse(BaseModel):
    id: str
    email: str | None = None
    role: str | None = None
    full_name: str | None = None