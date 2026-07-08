"""
Модель студента.

Студент принадлежит одной группе. Студенты не входят в систему
(роли "студент" нет) — их посещаемость отмечает преподаватель.
"""

from sqlalchemy import Column, Integer, String, ForeignKey
from sqlalchemy.orm import relationship

from database import Base


class Student(Base):
    """
    Таблица студентов (students).

    Поля:
        id        — первичный ключ.
        full_name — полное имя студента (ФИО).
        group_id  — ссылка на группу (groups.id).
    """

    __tablename__ = "students"

    id = Column(Integer, primary_key=True, index=True)
    full_name = Column(String, nullable=False, index=True)
    group_id = Column(Integer, ForeignKey("groups.id"), nullable=False)

    # Группа, в которой состоит студент.
    group = relationship("Group", back_populates="students")

    # Отметки посещаемости этого студента по всем занятиям.
    # Удаление студента удаляет все его отметки посещаемости.
    attendance_records = relationship(
        "AttendanceRecord",
        back_populates="student",
        cascade="all, delete-orphan",
    )

    def __repr__(self):
        return f"<Student id={self.id} full_name={self.full_name!r}>"
