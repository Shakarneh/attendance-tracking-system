"""
Pydantic-схемы для посещаемости, списка занятий и отчётов.
"""

from datetime import date as date_type, datetime, time as time_type

from pydantic import BaseModel, ConfigDict, Field


# ---------------------------------------------------------------------------
# Занятия преподавателя
# ---------------------------------------------------------------------------

class LessonOut(BaseModel):
    """Одно занятие в списке занятий преподавателя."""

    id: int
    date: date_type
    start_time: time_type
    end_time: time_type
    course_id: int
    course_name: str
    group_id: int
    group_name: str
    classroom: str | None = None
    topic: str | None = None
    status: str


class LessonHistoryItem(BaseModel):
    """Одна запись в истории проведённых занятий."""

    id: int
    date: date_type
    group_name: str
    course_name: str
    topic: str | None = None
    present_count: int
    total_students: int
    status: str


class LessonHistoryPage(BaseModel):
    """Страница истории занятий (постранично, по 20 записей)."""

    items: list[LessonHistoryItem]
    total: int
    page: int
    page_size: int


# ---------------------------------------------------------------------------
# Отметка посещаемости
# ---------------------------------------------------------------------------

class AttendanceMark(BaseModel):
    """Отметка одного студента на занятии."""

    student_id: int = Field(..., gt=0, description="ID студента")
    present: bool = Field(..., description="True — присутствовал, False — отсутствовал")


class AttendanceMarkRequest(BaseModel):
    """Тело запроса на сохранение отметок посещаемости занятия."""

    topic: str = Field(..., min_length=1, description="Тема занятия (обязательно)")
    notes: str | None = Field(None, description="Заметки преподавателя о занятии (необязательно)")
    items: list[AttendanceMark] = Field(..., description="Отметки по студентам группы этого занятия")


class AttendanceStudentOut(BaseModel):
    """Текущее состояние отметки студента для конкретного занятия."""

    student_id: int
    full_name: str
    present: bool | None = Field(None, description="null — отметка ещё не проставлена")
    reason: str | None = None
    marked_at: datetime | None = None


class AttendanceOut(BaseModel):
    """Посещаемость занятия целиком."""

    model_config = ConfigDict(from_attributes=True)

    lesson_id: int
    topic: str | None = None
    notes: str | None = None
    status: str
    students: list[AttendanceStudentOut]


class AttendanceEditRequest(BaseModel):
    """Тело запроса на редактирование отметки администратором."""

    present: bool = Field(..., description="Новое значение присутствия")
    reason: str | None = Field(None, description="Причина отсутствия/изменения")


class AttendanceRecordOut(BaseModel):
    """Отметка посещаемости в ответе API (после создания/редактирования)."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    lesson_id: int
    student_id: int
    present: bool
    reason: str | None = None
    marked_at: datetime
    updated_at: datetime | None = None


# ---------------------------------------------------------------------------
# Отчёты
# ---------------------------------------------------------------------------

class SummaryReportRow(BaseModel):
    """Одна строка сводного отчёта по посещаемости."""

    student_id: int
    full_name: str
    group_name: str
    present_count: int
    absent_count: int
    total_lessons: int
    percent: float
    status_color: str = Field(..., description="green | yellow | red")


class ExamReportRow(BaseModel):
    """Одна строка итогового отчёта для зачёта."""

    student_id: int
    full_name: str
    group_name: str
    present_count: int
    total_lessons: int
    percent: float
    allowed: bool
    reason: str | None = Field(None, description="Причина недопуска (если не допущен)")
