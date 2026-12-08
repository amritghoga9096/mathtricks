"""Auth request/response schemas (Pydantic v2)."""

from pydantic import BaseModel, EmailStr, Field, field_validator


def _validate_password(v: str) -> str:
    if not 8 <= len(v) <= 128:
        raise ValueError("password must be 8-128 characters")
    if v.strip() != v or not v.strip():
        raise ValueError("password must not be blank")
    if v.isdigit():
        raise ValueError("password must not be only digits")
    return v


class RegisterIn(BaseModel):
    email: EmailStr
    password: str
    display_name: str = Field(min_length=2, max_length=80)

    @field_validator("password")
    @classmethod
    def password_strength(cls, v: str) -> str:
        return _validate_password(v)


class VerifyEmailIn(BaseModel):
    token: str = Field(min_length=16, max_length=256)


class ResendVerificationIn(BaseModel):
    email: EmailStr


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class RefreshIn(BaseModel):
    refresh_token: str = Field(min_length=16, max_length=256)


class LogoutIn(BaseModel):
    refresh_token: str = Field(min_length=16, max_length=256)


class ForgotPasswordIn(BaseModel):
    email: EmailStr


class ResetPasswordIn(BaseModel):
    token: str = Field(min_length=16, max_length=256)
    new_password: str

    @field_validator("new_password")
    @classmethod
    def password_strength(cls, v: str) -> str:
        return _validate_password(v)


class GoogleLoginIn(BaseModel):
    id_token: str = Field(min_length=16, max_length=4096)


class AdminLoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class MfaChallengeIn(BaseModel):
    mfa_token: str = Field(min_length=16, max_length=512)
    code: str = Field(min_length=6, max_length=6)

    @field_validator("code")
    @classmethod
    def digits_only(cls, v: str) -> str:
        if not v.isdigit():
            raise ValueError("code must be 6 digits")
        return v


class MfaCodeIn(BaseModel):
    code: str = Field(min_length=6, max_length=6)

    @field_validator("code")
    @classmethod
    def digits_only(cls, v: str) -> str:
        if not v.isdigit():
            raise ValueError("code must be 6 digits")
        return v


class UserOut(BaseModel):
    id: str
    email: str
    display_name: str
    email_verified: bool
    mfa_enabled: bool
    roles: list[str]
    permissions: list[str]


class TokenOut(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserOut


class MfaRequiredOut(BaseModel):
    mfa_required: bool = True
    mfa_token: str


class MessageOut(BaseModel):
    message: str


class SessionOut(BaseModel):
    family_id: str
    created_at: str
    last_activity: str
    device_info: dict | None
    active: bool
