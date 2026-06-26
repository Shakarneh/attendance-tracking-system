"""
Модель расписания.

Запись расписания связывает курс, группу и преподавателя с конкретной
датой и временем проведения занятия. При создании записи расписания
автоматически создаётся связанное занятие (Lesson).

Проверка конфликтов (в роутере):
  - преподаватель не может вести два занятия в одно и то же время;
  - у группы не может быть двух занятий в одно и то же время.
"""

from sqlalchemy import Column, Integer, String, Date, Time, ForeignKey
from sqlalchemy.orm import relationship

from database import Base


class Schedule(Base):
    """
    Таблица расписания (schedule).

    Поля:
        id         — первичный ключ.
        course_id  — ссылка на курс (courses.id).
        group_id   — ссылка на группу (groups.id).
        teacher_id — ссылка на преподавателя (teachers.id).
        date       — дата занятия (YYYY-MM-DD).
        start_time — время начала (HH:MM).
        end_time   — время окончания (HH:MM).
        classroom  — аудитория (необязательное поле).
    """

    __tablename__ = "schedule"

    id = Column(Integer, primary_key=True, index=True)
    course_id = Column(Integer, ForeignKey("courses.id"), nullable=False)
    group_id = Column(Integer, ForeignKey("groups.id"), nullable=False)
    teacher_id = Column(Integer, ForeignKey("teachers.id"), nullable=False)
    date = Column(Date, nullable=False, index=True)
    start_time = Column(Time, nullable=False)
    end_time = Column(Time, nullable=False)
    classroom = Column(String, nullable=True)

    # Связанные сущности.
    course = relationship("Course", back_populates="schedules")
    group = relationship("Group", back_populates="schedules")
    teacher = relationship("Teacher", back_populates="schedules")

    # Занятие, автоматически созданное по этой записи расписания.
    # Удаление записи расписания удаляет связанное занятие.
    lesson = relationship(
        "Lesson",
        back_populates="schedule",
        uselist=False,
        cascade="all, delete-orphan",
    )

    def __repr__(self):
        return (
            f"<Schedule id={self.id} date={self.date} "
            f"start_time={self.start_time} teacher_id={self.teacher_id}>"
        )
