"""
Pydantic-схемы для студентов.

Схемы описывают формат данных запросов и ответов API:
  - StudentCreate       — данные для добавления студента в группу;
  - StudentUpdate       — данные для редактирования студента;
  - StudentOut          — данные студента в ответе API;
  - StudentImportResult — результат массового импорта студентов из CSV.
"""

from pydantic import BaseModel, ConfigDict, Field


class StudentCreate(BaseModel):
    """Данные для добавления студента в группу."""

    full_name: str = Field(..., min_length=1, description="Полное имя студента (ФИО)")
    group_id: int = Field(..., gt=0, description="ID группы, в которую добавляется студент")


class StudentUpdate(BaseModel):
    """
    Данные для редактирования студента.

    Можно изменить ФИО и/или перевести студента в другую группу.
    Переданные поля заменят текущие значения.
    """

    full_name: str | None = Field(None, min_length=1, description="Полное имя (ФИО)")
    group_id: int | None = Field(None, gt=0, description="ID новой группы")


class StudentOut(BaseModel):
    """Данные студента в ответе API."""

    # from_attributes=True позволяет создавать схему напрямую из ORM-объекта.
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    group_id: int


class StudentImportResult(BaseModel):
    """
    Результат массового импорта студентов из CSV-файла.

    Поля:
        imported — сколько студентов добавлено;
        items    — список добавленных студентов.
    """

    imported: int
    items: list[StudentOut]
