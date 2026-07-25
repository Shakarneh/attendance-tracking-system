"""
Модель занятия.

Занятие создаётся автоматически на основе записи расписания (Schedule).
Преподаватель указывает тему занятия и отмечает посещаемость
(посещаемость — часть Ромы, здесь не реализуется).
"""

from sqlalchemy import Column, Integer, String, Date, ForeignKey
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
        id          — первичный ключ.
        schedule_id — ссылка на запись расписания (schedule.id), уникальная.
        date        — дата занятия (копируется из расписания).
        topic       — тема занятия (заполняет преподаватель).
        status      — статус: "запланировано" / "проведено" / "отменено".
    """

    __tablename__ = "lessons"

    id = Column(Integer, primary_key=True, index=True)
    schedule_id = Column(Integer, ForeignKey("schedule.id"), unique=True, nullable=False)
    date = Column(Date, nullable=False)
    topic = Column(String, nullable=True)
    status = Column(String, nullable=False, default=STATUS_PLANNED)

    # Запись расписания, по которой создано это занятие.
    schedule = relationship("Schedule", back_populates="lesson")

    def __repr__(self):
        return f"<Lesson id={self.id} date={self.date} status={self.status!r}>"
