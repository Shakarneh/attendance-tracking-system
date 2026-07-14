"""
Pydantic-схемы для учебных групп.

Схемы описывают формат данных запросов и ответов API:
  - GroupCreate — данные для создания группы (с курсами, к которым сразу привязать);
  - GroupUpdate — данные для редактирования (название и/или список курсов);
  - GroupOut    — данные группы в ответе API.

Группа — независимая сущность, привязанная к курсам многие-ко-многим
(одна группа может учиться сразу на нескольких курсах).
"""

from pydantic import BaseModel, ConfigDict, Field


class GroupCreate(BaseModel):
    """
    Данные для создания новой группы.

    Название группы уникально глобально. course_ids — необязательный
    список курсов, к которым сразу привязать группу (можно оставить пустым
    и привязать позже через PUT).
    """

    name: str = Field(..., min_length=1, description="Название группы")
    course_ids: list[int] = Field(default_factory=list, description="Курсы, к которым привязать группу")


class GroupUpdate(BaseModel):
    """
    Данные для редактирования группы.

    Оба поля необязательны. Если передан course_ids — он ПОЛНОСТЬЮ заменяет
    текущий список курсов группы (а не добавляется к нему).
    """

    name: str | None = Field(None, min_length=1, description="Новое название группы")
    course_ids: list[int] | None = Field(None, description="Новый список курсов группы (заменяет текущий)")


class GroupOut(BaseModel):
    """Данные группы в ответе API."""

    # from_attributes=True позволяет создавать схему напрямую из ORM-объекта.
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    course_ids: list[int] = Field(default_factory=list)
    course_names: list[str] = Field(default_factory=list)
