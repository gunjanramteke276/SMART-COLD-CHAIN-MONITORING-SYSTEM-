"""Request and response models."""

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.models.user import Role


class PHCOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    code: str
    name: str
    district: str
    state: str
    address: str | None = None
    contact_phone: str | None = None
    is_active: bool = True


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    employee_code: str
    full_name: str
    email: str | None = None
    role: Role
    is_active: bool
    must_change_password: bool
    phc_ids: list[str] = Field(default_factory=list)


class MeResponse(BaseModel):
    user: UserOut
    phcs: list[PHCOut]


class LoginRequest(BaseModel):
    employee_code: str = Field(min_length=3, max_length=20)
    password: str = Field(min_length=1, max_length=128)


class RefreshRequest(BaseModel):
    refresh_token: str = Field(min_length=10, max_length=500)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=1, max_length=128)


class TokenPair(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    must_change_password: bool
    user: UserOut


class UserUpdateRequest(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=120)
    email: EmailStr | None = None
    is_active: bool | None = None
    phc_ids: list[str] | None = Field(default=None, min_length=1, max_length=20)


class PasswordResetRequest(BaseModel):
    temporary_password: str = Field(min_length=1, max_length=128)


class UserCreateRequest(BaseModel):
    employee_code: str = Field(min_length=3, max_length=20, pattern=r"^[A-Za-z0-9_-]+$")
    full_name: str = Field(min_length=2, max_length=120)
    email: EmailStr | None = None
    role: Role
    phc_ids: list[str] = Field(min_length=1, max_length=20)
    temporary_password: str = Field(min_length=1, max_length=128)
