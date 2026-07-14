"""
Модель курса.

Курс — это учебная программа с датами начала и окончания и количеством
занятий. Одна и та же группа студентов может учиться на нескольких курсах
одновременно, а один курс может вестись сразу несколькими преподавателями —
поэтому связи "курс ↔ группа" и "курс ↔ преподаватель" сделаны
многие-ко-многим (см. models/associations.py).

При удалении курса группы и преподаватели НЕ удаляются (они независимые
сущности, которые могут быть привязаны и к другим курсам) — удаляются
только сами связи и расписание/занятия этого курса.
"""

from sqlalchemy import Column, Integer, String, Date
from sqlalchemy.orm import relationship

from database import Base
from models.associations import course_groups, teacher_courses


class Course(Base):
    """
    Таблица курсов (courses).

    Поля:
        id           — первичный ключ.
        name         — название курса.
        description  — описание (необязательное).
        start_date   — дата начала курса (YYYY-MM-DD).
        end_date     — дата окончания курса (не раньше start_date).
        lesson_count — плановое количество занятий.
    """

    __tablename__ = "courses"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    description = Column(String, nullable=True)
    start_date = Column(Date, nullable=False)
    end_date = Column(Date, nullable=False)
    lesson_count = Column(Integer, nullable=False, default=0)

    # Группы, привязанные к этому курсу (многие-ко-многим).
    # Без cascade delete-orphan: удаление курса не должно удалять сами группы.
    groups = relationship("Group", secondary=course_groups, back_populates="courses")

    # Преподаватели, ведущие этот курс (многие-ко-многим).
    teachers = relationship("Teacher", secondary=teacher_courses, back_populates="courses")

    # Записи расписания курса. Удаление курса удаляет всё его расписание
    # (расписание — это конкретные занятия по датам, они принадлежат курсу).
    schedules = relationship(
        "Schedule",
        back_populates="course",
        cascade="all, delete-orphan",
    )

    def __repr__(self):
        return f"<Course id={self.id} name={self.name!r}>"
