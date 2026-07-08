"""
Pydantic-схемы для пользователей и авторизации.

Схемы описывают формат данных запросов и ответов API:
  - UserCreate — данные для создания пользователя;
  - UserOut    — данные пользователя в ответе (без пароля);
  - Token      — ответ с JWT-токеном при входе.
"""

from pydantic import BaseModel, ConfigDict, Field


class UserCreate(BaseModel):
    """Данные для создания нового пользователя."""

    username: str = Field(..., min_length=1, description="Логин для входа")
    password: str = Field(..., min_length=1, description="Пароль в открытом виде")
    role: str = Field("teacher", description="Роль: 'admin' или 'teacher'")


class UserOut(BaseModel):
    """Данные пользователя в ответе API (без пароля)."""

    # from_attributes=True позволяет создавать схему напрямую из ORM-объекта.
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    role: str
    is_active: bool


class Token(BaseModel):
    """Ответ с токеном доступа при успешном входе."""

    access_token: str = Field(..., description="JWT-токен доступа")
    token_type: str = Field("bearer", description="Тип токена (всегда 'bearer')")


class PasswordResetRequest(BaseModel):
    """Тело запроса на сброс пароля пользователя администратором."""

    new_password: str = Field(..., min_length=6, description="Новый пароль (минимум 6 символов)")
