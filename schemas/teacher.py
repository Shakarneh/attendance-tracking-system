"""
Pydantic-схемы для преподавателей.

Схемы описывают формат данных запросов и ответов API:
  - TeacherCreate — данные для создания профиля преподавателя;
  - TeacherUpdate — данные для редактирования (ФИО, кафедра);
  - TeacherOut    — данные преподавателя в ответе API.
"""

from pydantic import BaseModel, ConfigDict, Field

from schemas.user import UserOut


class TeacherCreate(BaseModel):
    """
    Данные для создания профиля преподавателя.

    Профиль привязывается к уже существующей учётной записи (user_id).
    Один пользователь может иметь только один профиль преподавателя.
    """

    user_id: int = Field(..., gt=0, description="ID существующего пользователя")
    full_name: str = Field(..., min_length=1, description="Полное имя (ФИО)")
    department: str | None = Field(None, description="Кафедра / отдел (необязательно)")


class TeacherUpdate(BaseModel):
    """
    Данные для редактирования профиля преподавателя.

    Привязка к пользователю (user_id) не меняется. Передавать можно
    только изменяемые поля — переданные значения заменят текущие.
    """

    full_name: str | None = Field(None, min_length=1, description="Полное имя (ФИО)")
    department: str | None = Field(None, description="Кафедра / отдел")


class TeacherOut(BaseModel):
    """Данные преподавателя в ответе API."""

    # from_attributes=True позволяет создавать схему напрямую из ORM-объекта.
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    full_name: str
    department: str | None = None
    # Связанная учётная запись (логин, роль, активность).
    user: UserOut
