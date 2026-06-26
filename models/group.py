"""
Модель учебной группы.

Группа принадлежит одному курсу и содержит студентов.
Внутри одного курса не может быть двух групп с одинаковым названием
(проверяется в роутере при создании/редактировании).
"""

from sqlalchemy import Column, Integer, String, ForeignKey, UniqueConstraint
from sqlalchemy.orm import relationship

from database import Base


class Group(Base):
    """
    Таблица групп (groups).

    Поля:
        id        — первичный ключ.
        name      — название группы.
        course_id — ссылка на курс (courses.id).

    Ограничение: пара (course_id, name) уникальна — внутри одного курса
    не может быть двух групп с одинаковым именем.
    """

    __tablename__ = "groups"
    __table_args__ = (
        UniqueConstraint("course_id", "name", name="uq_group_name_per_course"),
    )

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    course_id = Column(Integer, ForeignKey("courses.id"), nullable=False)

    # Курс, которому принадлежит группа.
    course = relationship("Course", back_populates="groups")

    # Студенты группы. Каскад нужен, чтобы удаление курса корректно
    # удаляло группы вместе со студентами. Прямое удаление группы в роутере
    # дополнительно проверяет, что в группе нет студентов.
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
        return f"<Group id={self.id} name={self.name!r} course_id={self.course_id}>"
