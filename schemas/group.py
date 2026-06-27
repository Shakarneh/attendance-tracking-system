"""
Pydantic-схемы для учебных групп.

Схемы описывают формат данных запросов и ответов API:
  - GroupCreate — данные для создания группы;
  - GroupUpdate — данные для редактирования (название группы);
  - GroupOut    — данные группы в ответе API.
"""

from pydantic import BaseModel, ConfigDict, Field


class GroupCreate(BaseModel):
    """
    Данные для создания новой группы внутри курса.

    Внутри одного курса не может быть двух групп с одинаковым названием
    (проверяется в роутере).
    """

    name: str = Field(..., min_length=1, description="Название группы")
    course_id: int = Field(..., gt=0, description="ID курса, которому принадлежит группа")


class GroupUpdate(BaseModel):
    """
    Данные для редактирования группы.

    Меняется только название (курс группы не переносится).
    """

    name: str = Field(..., min_length=1, description="Новое название группы")


class GroupOut(BaseModel):
    """Данные группы в ответе API."""

    # from_attributes=True позволяет создавать схему напрямую из ORM-объекта.
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    course_id: int
