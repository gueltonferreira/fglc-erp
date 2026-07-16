from pydantic import BaseModel, EmailStr, Field

from app.schemas.user import validate_password_strength


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(min_length=1)
    new_password: str = Field(min_length=8, max_length=128)

    def validate_new_password(self) -> str:
        return validate_password_strength(self.new_password)


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = 'bearer'
    role: str | None = None
    permissions: list[str] = []
    must_change_password: bool = False


class RefreshTokenRequest(BaseModel):
    refresh_token: str
