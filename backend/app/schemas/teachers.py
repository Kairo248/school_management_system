from pydantic import BaseModel, EmailStr, Field


class TeacherCreate(BaseModel):
    """
    Admin creates a teacher account.

    Note: role is NOT accepted from the client.
    Backend always forces role = teacher.
    """

    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)


class TeacherUpdate(BaseModel):
    """Partial update for a teacher. Omitted fields stay unchanged."""

    email: EmailStr | None = None
    first_name: str | None = Field(default=None, min_length=1, max_length=100)
    last_name: str | None = Field(default=None, min_length=1, max_length=100)
    is_active: bool | None = None


class TeacherPasswordReset(BaseModel):
    """Admin sets a new password for a teacher."""

    new_password: str = Field(min_length=8, max_length=128)


class TeacherPublic(BaseModel):
    """Safe teacher response (no password_hash)."""

    id: int
    email: EmailStr
    first_name: str
    last_name: str
    is_active: bool

    model_config = {"from_attributes": True}
