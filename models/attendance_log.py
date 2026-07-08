"""
Модель истории изменений посещаемости (аудит-лог).

Каждая запись фиксирует одно изменение отметки посещаемости, сделанное
администратором: кто изменил, когда, что было и что стало, и по какой
причине. Используется эндпоинтом PUT /api/attendance/{id} — исходная
отметка (AttendanceRecord) хранит только текущее состояние, а история
всех правок хранится здесь.
"""

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String, func
from sqlalchemy.orm import relationship

from database import Base


class AttendanceLog(Base):
    """
    Таблица истории изменений посещаемости (attendance_logs).

    Поля:
        id                   — первичный ключ.
        attendance_record_id — ссылка на изменённую отметку (attendance_records.id).
        changed_by_id        — кто внёс изменение (users.id), обычно администратор.
        old_present          — значение present до изменения (null, если запись только создана).
        new_present          — значение present после изменения.
        reason               — причина изменения/отсутствия, указанная при правке.
        changed_at           — когда изменение было сделано.
    """

    __tablename__ = "attendance_logs"

    id = Column(Integer, primary_key=True, index=True)
    attendance_record_id = Column(Integer, ForeignKey("attendance_records.id"), nullable=False, index=True)
    changed_by_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    old_present = Column(Boolean, nullable=True)
    new_present = Column(Boolean, nullable=False)
    reason = Column(String, nullable=True)
    changed_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    changed_by = relationship("User")

    def __repr__(self):
        return f"<AttendanceLog record_id={self.attendance_record_id} changed_by_id={self.changed_by_id}>"
