from pydantic import BaseModel, EmailStr, Field
from typing import Optional
from datetime import datetime

from app.core.enums import UserRole


# === User Schemas ===
class UserBase(BaseModel):
    email: EmailStr
    full_name: Optional[str] = None


class UserCreate(UserBase):
    password: str = Field(..., min_length=6)


class UserResponse(UserBase):
    id: int
    is_active: bool
    created_at: datetime

    class Config:
        from_attributes = True


# === Company Schemas ===
class CompanyBase(BaseModel):
    name: str
    niche: Optional[str] = None


class CompanyCreate(CompanyBase):
    pass


class CompanyMemberCreate(BaseModel):
    user_id: int
    role: UserRole = UserRole.EMPLOYEE


class CompanyResponse(CompanyBase):
    id: int
    owner_id: int
    created_at: datetime

    class Config:
        from_attributes = True


class CompanyWithMembersResponse(CompanyResponse):
    members: list["MemberInfo"] = []


class MemberInfo(BaseModel):
    user_id: int
    user_email: str
    user_full_name: Optional[str]
    role: UserRole

    class Config:
        from_attributes = True


# === Auth Schemas ===
class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class TokenData(BaseModel):
    user_id: Optional[int] = None
    email: Optional[str] = None
