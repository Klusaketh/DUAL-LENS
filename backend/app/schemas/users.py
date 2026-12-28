import uuid
from typing import Annotated

from app.models.enums import UserRole
from app.schemas.common import RequestModel, ResponseModel, text_field


class LoginRequest(RequestModel):
    email: Annotated[str, text_field(3, 320)]
    password: Annotated[str, text_field(1, 200)]


class UserOut(ResponseModel):
    id: uuid.UUID
    email: str
    full_name: str
    role: UserRole
    is_active: bool


class LoginResponse(ResponseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class LogoutRequest(RequestModel):
    everywhere: bool = False


class UserUpdate(RequestModel):
    full_name: Annotated[str, text_field(1, 120)]


class AccountDeletion(RequestModel):
    email: Annotated[str, text_field(3, 320)]


class RoleUpdate(RequestModel):
    role: UserRole


class StatusUpdate(RequestModel):
    is_active: bool


class PersonOut(ResponseModel):
    id: uuid.UUID
    full_name: str
    email: str
