from typing import Literal
from pydantic import BaseModel, EmailStr, Field


class UserRegister(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=4, max_length=128)
    department: str = Field(default="Computer Science", max_length=120)
    year_of_study: str | None = Field(default="1st Year", max_length=40)
    member_code: str | None = Field(default=None, max_length=32)


class UserLogin(BaseModel):
    email: EmailStr
    password: str = Field(min_length=4, max_length=128)
    expected_role: Literal["student", "admin"] | None = None


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class UserOut(BaseModel):
    id: int
    member_code: str
    name: str
    email: str
    role: str
    department: str
    year_of_study: str | None
    status: str

    model_config = {"from_attributes": True}


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class ProfileUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    email: EmailStr | None = None
    department: str | None = Field(default=None, max_length=120)
    year_of_study: str | None = Field(default=None, max_length=40)


class AdminUserUpdate(BaseModel):
    role: Literal["student", "admin"] | None = None
    status: Literal["Active", "Suspended"] | None = None
