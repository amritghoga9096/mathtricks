"""Auth request/response schemas (Pydantic v2)."""

from pydantic import BaseModel, EmailStr, Field, field_validator

MIN_PASSWORD_LEN = 8
MAX_PASSWORD_LEN = 128


def password_rules_text() -> str:
    """Human wording for the same rules — used by HTML forms."""
    return (
        f"Use {MIN_PASSWORD_LEN}-{MAX_PASSWORD_LEN} characters, "
        "not only digits, with no leading or trailing spaces."
    )


def password_problem(value: str) -> str | None:
    """Return a user-facing problem, or None when the password is fine.

    Shared by the API schemas and the server-rendered reset form so the
    rules live in exactly one place.
    """
    if not MIN_PASSWORD_LEN <= len(value) <= MAX_PASSWORD_LEN:
        return f"Password must be {MIN_PASSWORD_LEN}-{MAX_PASSWORD_LEN} characters."
    if value.strip() != value or not value.strip():
        return "Password must not be blank or have leading/trailing spaces."
    if value.isdigit():
        return "Password must not be only digits."
    return None


def _validate_password(v: str) -> str:
    problem = password_problem(v)
    if problem is not None:
        raise ValueError(problem)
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
