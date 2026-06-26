"""
Модель курса.

Курс — это учебная программа с датами начала и окончания и количеством занятий.
Внутри курса создаются группы и расписание.
При удалении курса каскадно удаляются связанные группы, расписание и занятия.
"""

from sqlalchemy import Column, Integer, String, Date
from sqlalchemy.orm import relationship

from database import Base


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

    # Группы внутри курса. Удаление курса удаляет все его группы.
    groups = relationship(
        "Group",
        back_populates="course",
        cascade="all, delete-orphan",
    )

    # Записи расписания курса. Удаление курса удаляет всё его расписание.
    schedules = relationship(
        "Schedule",
        back_populates="course",
        cascade="all, delete-orphan",
    )

    def __repr__(self):
        return f"<Course id={self.id} name={self.name!r}>"
