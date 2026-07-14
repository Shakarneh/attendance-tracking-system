"""
Таблицы связей "многие-ко-многим".

Раньше группа принадлежала ровно одному курсу (Group.course_id), а связь
преподавателя с курсом вообще нигде не фиксировалась явно — преподаватель
привязывался к курсу только через конкретную запись расписания. Это не
отражало реальную ситуацию: одна и та же группа студентов учится сразу на
нескольких курсах, а один преподаватель ведёт несколько курсов.

Здесь определены две association-таблицы (без отдельных ORM-моделей —
это просто таблицы-связки, доступ к ним идёт через relationship(secondary=...)
в Course/Group/Teacher):

  - course_groups  — какие группы привязаны к какому курсу;
  - teacher_courses — какие курсы ведёт какой преподаватель.
"""

from sqlalchemy import Table, Column, Integer, ForeignKey, UniqueConstraint

from database import Base

course_groups = Table(
    "course_groups",
    Base.metadata,
    Column("id", Integer, primary_key=True),
    Column("course_id", Integer, ForeignKey("courses.id"), nullable=False),
    Column("group_id", Integer, ForeignKey("groups.id"), nullable=False),
    UniqueConstraint("course_id", "group_id", name="uq_course_group"),
)

teacher_courses = Table(
    "teacher_courses",
    Base.metadata,
    Column("id", Integer, primary_key=True),
    Column("teacher_id", Integer, ForeignKey("teachers.id"), nullable=False),
    Column("course_id", Integer, ForeignKey("courses.id"), nullable=False),
    UniqueConstraint("teacher_id", "course_id", name="uq_teacher_course"),
)
