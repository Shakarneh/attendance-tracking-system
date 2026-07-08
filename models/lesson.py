"""
Модель занятия.

Занятие создаётся автоматически на основе записи расписания (Schedule).
Преподаватель указывает тему занятия и отмечает посещаемость студентов
(см. models/attendance.py — AttendanceRecord).
"""

from sqlalchemy import Column, DateTime, Integer, String, Date, ForeignKey
from sqlalchemy.orm import relationship

from database import Base

# Возможные статусы занятия.
STATUS_PLANNED = "запланировано"   # занятие ещё не проведено
STATUS_DONE = "проведено"          # занятие проведено, посещаемость отмечена
STATUS_CANCELLED = "отменено"      # занятие отменено


class Lesson(Base):
    """
    Таблица занятий (lessons).

    Поля:
        id           — первичный ключ.
        schedule_id  — ссылка на запись расписания (schedule.id), уникальная.
        date         — дата занятия (копируется из расписания).
        topic        — тема занятия (заполняет преподаватель при сохранении посещаемости).
        notes        — заметки преподавателя о занятии (необязательно).
        status       — статус: "запланировано" / "проведено" / "отменено".
        marked_by_id — кто последний раз сохранил посещаемость (users.id).
        submitted_at — когда посещаемость была сохранена в последний раз.
    """

    __tablename__ = "lessons"

    id = Column(Integer, primary_key=True, index=True)
    schedule_id = Column(Integer, ForeignKey("schedule.id"), unique=True, nullable=False)
    date = Column(Date, nullable=False)
    topic = Column(String, nullable=True)
    notes = Column(String, nullable=True)
    status = Column(String, nullable=False, default=STATUS_PLANNED)
    marked_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    submitted_at = Column(DateTime(timezone=True), nullable=True)

    # Запись расписания, по которой создано это занятие.
    schedule = relationship("Schedule", back_populates="lesson")

    # Отметки посещаемости студентов на этом занятии.
    # Удаление занятия удаляет все связанные отметки.
    attendance_records = relationship(
        "AttendanceRecord",
        back_populates="lesson",
        cascade="all, delete-orphan",
    )

    def __repr__(self):
        return f"<Lesson id={self.id} date={self.date} status={self.status!r}>"
