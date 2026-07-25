"""
Pydantic-схемы для расписания.

Схемы описывают формат данных запросов и ответов API:
  - ScheduleCreate — данные для создания записи расписания;
  - ScheduleUpdate — данные для редактирования записи;
  - ScheduleOut    — данные записи расписания в ответе API.

Дата передаётся в формате YYYY-MM-DD, время — в формате HH:MM.
"""

from datetime import date as date_type, time as time_type

from pydantic import BaseModel, ConfigDict, Field, model_validator


class ScheduleCreate(BaseModel):
    """
    Данные для создания записи расписания.

    Проверка: время окончания должно быть позже времени начала.
    Проверка конфликтов (занятость преподавателя/группы) выполняется в роутере.
    """

    course_id: int = Field(..., gt=0, description="ID курса")
    group_id: int = Field(..., gt=0, description="ID группы")
    teacher_id: int = Field(..., gt=0, description="ID преподавателя")
    date: date_type = Field(..., description="Дата занятия (YYYY-MM-DD)")
    start_time: time_type = Field(..., description="Время начала (HH:MM)")
    end_time: time_type = Field(..., description="Время окончания (HH:MM)")
    classroom: str | None = Field(None, description="Аудитория (необязательно)")

    @model_validator(mode="after")
    def check_times(self) -> "ScheduleCreate":
        """Проверяет, что время окончания позже времени начала."""
        if self.end_time <= self.start_time:
            raise ValueError("Время окончания должно быть позже времени начала")
        return self


class ScheduleUpdate(BaseModel):
    """
    Данные для редактирования записи расписания.

    Все поля необязательны — переданные значения заменят текущие.
    Корректность времени и отсутствие конфликтов проверяются в роутере
    (с учётом текущих значений записи).
    """

    course_id: int | None = Field(None, gt=0, description="ID курса")
    group_id: int | None = Field(None, gt=0, description="ID группы")
    teacher_id: int | None = Field(None, gt=0, description="ID преподавателя")
    date: date_type | None = Field(None, description="Дата занятия (YYYY-MM-DD)")
    start_time: time_type | None = Field(None, description="Время начала (HH:MM)")
    end_time: time_type | None = Field(None, description="Время окончания (HH:MM)")
    classroom: str | None = Field(None, description="Аудитория")


class ScheduleOut(BaseModel):
    """Данные записи расписания в ответе API."""

    # from_attributes=True позволяет создавать схему напрямую из ORM-объекта.
    model_config = ConfigDict(from_attributes=True)

    id: int
    course_id: int
    group_id: int
    teacher_id: int
    date: date_type
    start_time: time_type
    end_time: time_type
    classroom: str | None = None

    # Человекочитаемые имена (только для чтения) — берутся из связей модели
    # Schedule (course.name / group.name / teacher.full_name). ID-поля выше
    # оставлены без изменений, чтобы не ломать существующий фронтенд.
    course_name: str | None = None
    group_name: str | None = None
    teacher_name: str | None = None
