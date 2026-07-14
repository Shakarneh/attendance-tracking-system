"""
Модель учебной группы.

Группа — независимая сущность (реальная группа студентов), которая может
учиться сразу на нескольких курсах (связь многие-ко-многим, см.
models/associations.py). Название группы уникально глобально (а не в
рамках курса, как было раньше) — это та же самая группа людей, к какому
бы курсу её ни привязали.
"""

from sqlalchemy import Column, Integer, String
from sqlalchemy.orm import relationship

from database import Base
from models.associations import course_groups


class Group(Base):
    """
    Таблица групп (groups).

    Поля:
        id   — первичный ключ.
        name — название группы (уникально).
    """

    __tablename__ = "groups"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False, unique=True)

    # Курсы, на которые записана эта группа (многие-ко-многим).
    courses = relationship("Course", secondary=course_groups, back_populates="groups")

    # Студенты группы. Каскад нужен, чтобы удаление группы (после проверки
    # в роутере, что студентов нет) корректно чистило связи.
    students = relationship(
        "Student",
        back_populates="group",
        cascade="all, delete-orphan",
    )

    # Записи расписания для этой группы.
    schedules = relationship(
        "Schedule",
        back_populates="group",
        cascade="all, delete-orphan",
    )

    def __repr__(self):
        return f"<Group id={self.id} name={self.name!r}>"
