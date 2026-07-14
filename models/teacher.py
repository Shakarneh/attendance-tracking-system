"""
Модель преподавателя.

Преподаватель — это профиль с дополнительными данными (ФИО, кафедра),
привязанный к учётной записи пользователя (User) с ролью "teacher".
Один пользователь — один преподаватель. Один преподаватель может вести
несколько курсов, а один курс могут вести несколько преподавателей —
связь многие-ко-многим (см. models/associations.py).
"""

from sqlalchemy import Column, Integer, String, ForeignKey
from sqlalchemy.orm import relationship

from database import Base
from models.associations import teacher_courses


class Teacher(Base):
    """
    Таблица преподавателей (teachers).

    Поля:
        id         — первичный ключ.
        user_id    — ссылка на учётную запись (users.id), уникальная.
        full_name  — полное имя преподавателя (ФИО).
        department — кафедра / отдел (необязательное поле).
    """

    __tablename__ = "teachers"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), unique=True, nullable=False)
    full_name = Column(String, nullable=False)
    department = Column(String, nullable=True)

    # Учётная запись этого преподавателя.
    user = relationship("User", back_populates="teacher")

    # Курсы, которые ведёт этот преподаватель (многие-ко-многим).
    courses = relationship("Course", secondary=teacher_courses, back_populates="teachers")

    # Занятия в расписании, которые ведёт этот преподаватель.
    # Без каскадного удаления: перед удалением преподавателя в роутере
    # проверяем, что у него нет запланированных занятий.
    schedules = relationship("Schedule", back_populates="teacher")

    def __repr__(self):
        return f"<Teacher id={self.id} full_name={self.full_name!r}>"
