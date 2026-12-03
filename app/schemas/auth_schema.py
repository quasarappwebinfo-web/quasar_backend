from typing import Optional

from pydantic import Field, field_validator

from app.schemas.base import BaseSchema


class Token(BaseSchema):
    access_token: str
    token_type: str = "bearer"


class TokenData(BaseSchema):
    username: Optional[str] = None
    role_name: Optional[str] = None


class LoginRequest(BaseSchema):
    username: str = Field(..., min_length=1)
    password: str = Field(..., min_length=1)


class LoginResponse(BaseSchema):
    access_token: str
    token_type: str = "bearer"
    expires_in: int = Field(..., description="Segundos de vida del access token")
    user_id: int
    username: str
    name: str
    role_name: str
    is_super: int = 0
    has_full_access: bool = False
    permissions: list[str] = Field(default_factory=list)

def _email(value: str) -> str:
    text = value.strip()
    if "@" not in text or text.startswith("@") or text.endswith("@") or " " in text:
        raise ValueError("El correo no es válido")
    return text


class PasswordRecoveryRequest(BaseSchema):
    username: str = Field(..., min_length=1, max_length=255)
    email: str = Field(..., min_length=3, max_length=255)

    @field_validator("email")
    @classmethod
    def valid_email(cls, value: str) -> str:
        return _email(value)


class PasswordRecoveryConfirm(BaseSchema):
    username: str = Field(..., min_length=1, max_length=255)
    email: str = Field(..., min_length=3, max_length=255)
    code: str = Field(..., min_length=6, max_length=6, pattern=r"^\d{6}$")
    new_password: str = Field(..., min_length=8, max_length=255)

    @field_validator("email")
    @classmethod
    def valid_email(cls, value: str) -> str:
        return _email(value)


class AccessTokenResponse(BaseSchema):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
