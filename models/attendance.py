"""
Модель отметки посещаемости.

Каждая запись — это отметка одного студента на одном конкретном занятии
(Lesson): присутствовал он или нет. Отмечает посещаемость преподаватель,
который ведёт это занятие (через /api/lessons/{id}/attendance). Администратор
может позже отредактировать отметку — тогда фиксируется причина изменения
и кто его сделал (см. также models/attendance_log.py — история изменений).

Ограничение: пара (lesson_id, student_id) уникальна — на одном занятии
у одного студента может быть только одна отметка (повторная отметка
обновляет существующую запись, а не создаёт новую).
"""

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String, UniqueConstraint, func
from sqlalchemy.orm import relationship

from database import Base


class AttendanceRecord(Base):
    """
    Таблица отметок посещаемости (attendance_records).

    Поля:
        id             — первичный ключ.
        lesson_id      — ссылка на занятие (lessons.id).
        student_id     — ссылка на студента (students.id).
        present        — True, если студент присутствовал, False — если отсутствовал.
        reason         — причина отсутствия/изменения (заполняется при редактировании администратором).
        marked_at      — когда отметка была изначально сохранена преподавателем.
        updated_by_id  — кто последний раз изменил отметку (users.id), если менялась после сохранения.
        updated_at     — когда отметка была изменена в последний раз.

    Ограничение: уникальная пара (lesson_id, student_id).
    """

    __tablename__ = "attendance_records"
    __table_args__ = (
        UniqueConstraint("lesson_id", "student_id", name="uq_attendance_lesson_student"),
    )

    id = Column(Integer, primary_key=True, index=True)
    lesson_id = Column(Integer, ForeignKey("lessons.id"), nullable=False, index=True)
    student_id = Column(Integer, ForeignKey("students.id"), nullable=False, index=True)
    present = Column(Boolean, nullable=False, default=False)
    reason = Column(String, nullable=True)
    marked_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
    updated_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    updated_at = Column(DateTime(timezone=True), nullable=True)

    lesson = relationship("Lesson", back_populates="attendance_records")
    student = relationship("Student", back_populates="attendance_records")

    def __repr__(self):
        return (
            f"<AttendanceRecord lesson_id={self.lesson_id} "
            f"student_id={self.student_id} present={self.present}>"
        )
