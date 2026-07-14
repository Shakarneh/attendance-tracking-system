"""
Пакет моделей базы данных.

Здесь импортируются все модели, чтобы SQLAlchemy "увидел" их и создал
соответствующие таблицы при вызове Base.metadata.create_all().
Импортируйте модели из этого пакета: from models import User, Course, ...
"""

from models.associations import course_groups, teacher_courses
from models.user import User, ROLE_ADMIN, ROLE_TEACHER
from models.teacher import Teacher
from models.course import Course
from models.group import Group
from models.student import Student
from models.schedule import Schedule
from models.lesson import (
    Lesson,
    STATUS_PLANNED,
    STATUS_DONE,
    STATUS_CANCELLED,
)
from models.attendance import AttendanceRecord
from models.attendance_log import AttendanceLog

__all__ = [
    "User",
    "ROLE_ADMIN",
    "ROLE_TEACHER",
    "Teacher",
    "Course",
    "Group",
    "Student",
    "Schedule",
    "Lesson",
    "STATUS_PLANNED",
    "STATUS_DONE",
    "STATUS_CANCELLED",
    "AttendanceRecord",
    "AttendanceLog",
    "course_groups",
    "teacher_courses",
]
