"""
Пакет Pydantic-схем (модели запросов и ответов API).

Импортируйте схемы из этого пакета: from schemas import UserOut, Token, ...
"""

from schemas.user import UserCreate, UserOut, Token, PasswordResetRequest
from schemas.teacher import TeacherCreate, TeacherUpdate, TeacherOut
from schemas.course import CourseCreate, CourseUpdate, CourseOut, CoursePage
from schemas.group import GroupCreate, GroupUpdate, GroupOut
from schemas.student import StudentCreate, StudentUpdate, StudentOut, StudentImportResult
from schemas.schedule import ScheduleCreate, ScheduleUpdate, ScheduleOut
from schemas.attendance import (
    AttendanceMark,
    AttendanceMarkRequest,
    AttendanceStudentOut,
    AttendanceOut,
    AttendanceEditRequest,
    AttendanceRecordOut,
    LessonOut,
    LessonHistoryItem,
    LessonHistoryPage,
    SummaryReportRow,
    ExamReportRow,
)

__all__ = [
    "UserCreate",
    "UserOut",
    "Token",
    "PasswordResetRequest",
    "TeacherCreate",
    "TeacherUpdate",
    "TeacherOut",
    "CourseCreate",
    "CourseUpdate",
    "CourseOut",
    "CoursePage",
    "GroupCreate",
    "GroupUpdate",
    "GroupOut",
    "StudentCreate",
    "StudentUpdate",
    "StudentOut",
    "StudentImportResult",
    "ScheduleCreate",
    "ScheduleUpdate",
    "ScheduleOut",
    "AttendanceMark",
    "AttendanceMarkRequest",
    "AttendanceStudentOut",
    "AttendanceOut",
    "AttendanceEditRequest",
    "AttendanceRecordOut",
    "LessonOut",
    "LessonHistoryItem",
    "LessonHistoryPage",
    "SummaryReportRow",
    "ExamReportRow",
]
