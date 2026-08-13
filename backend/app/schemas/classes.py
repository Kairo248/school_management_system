from pydantic import BaseModel, EmailStr, Field


class ClassCreate(BaseModel):
    grade: int = Field(ge=1, le=13)
    class_name: str = Field(min_length=1, max_length=50)
    teacher_id: int | None = None


class ClassUpdate(BaseModel):
    grade: int | None = Field(default=None, ge=1, le=13)
    class_name: str | None = Field(default=None, min_length=1, max_length=50)
    teacher_id: int | None = None
    is_active: bool | None = None
    clear_teacher: bool = False  # explicitly unassign teacher


class ClassTeacherSummary(BaseModel):
    id: int
    email: EmailStr
    first_name: str
    last_name: str
    is_active: bool

    model_config = {"from_attributes": True}


class ClassPublic(BaseModel):
    id: int
    grade: int
    class_name: str
    teacher_id: int | None
    is_active: bool
    teacher: ClassTeacherSummary | None = None

    model_config = {"from_attributes": True}
