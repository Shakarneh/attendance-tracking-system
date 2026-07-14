"""
Pydantic-схемы для курсов.

Схемы описывают формат данных запросов и ответов API:
  - CourseCreate — данные для создания курса;
  - CourseUpdate — данные для редактирования курса;
  - CourseOut    — данные курса в ответе API;
  - CoursePage   — страница списка курсов (с информацией о пагинации).
"""

from datetime import date

from pydantic import BaseModel, ConfigDict, Field, model_validator


class CourseCreate(BaseModel):
    """
    Данные для создания нового курса.

    Проверка: дата окончания не может быть раньше даты начала.
    """

    name: str = Field(..., min_length=1, description="Название курса")
    description: str | None = Field(None, description="Описание курса (необязательно)")
    start_date: date = Field(..., description="Дата начала (YYYY-MM-DD)")
    end_date: date = Field(..., description="Дата окончания (YYYY-MM-DD)")
    lesson_count: int = Field(0, ge=0, description="Плановое количество занятий")

    @model_validator(mode="after")
    def check_dates(self) -> "CourseCreate":
        """Проверяет, что дата окончания не раньше даты начала."""
        if self.end_date < self.start_date:
            raise ValueError("Дата окончания не может быть раньше даты начала")
        return self


class CourseUpdate(BaseModel):
    """
    Данные для редактирования курса.

    Все поля необязательны — переданные значения заменят текущие.
    Корректность пары дат проверяется в роутере (с учётом текущих значений).
    """

    name: str | None = Field(None, min_length=1, description="Название курса")
    description: str | None = Field(None, description="Описание курса")
    start_date: date | None = Field(None, description="Дата начала (YYYY-MM-DD)")
    end_date: date | None = Field(None, description="Дата окончания (YYYY-MM-DD)")
    lesson_count: int | None = Field(None, ge=0, description="Плановое количество занятий")


class CourseOut(BaseModel):
    """Данные курса в ответе API."""

    # from_attributes=True позволяет создавать схему напрямую из ORM-объекта.
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str | None = None
    start_date: date
    end_date: date
    lesson_count: int
    group_ids: list[int] = Field(default_factory=list)
    group_names: list[str] = Field(default_factory=list)
    teacher_ids: list[int] = Field(default_factory=list)
    teacher_names: list[str] = Field(default_factory=list)


class CoursePage(BaseModel):
    """
    Страница списка курсов.

    Поля:
        items     — курсы на текущей странице;
        total     — всего курсов в базе;
        page      — номер текущей страницы (с 1);
        page_size — количество элементов на странице.
    """

    items: list[CourseOut]
    total: int
    page: int
    page_size: int
