"""
Пакет Pydantic-схем (модели запросов и ответов API).

Импортируйте схемы из этого пакета: from schemas import UserOut, Token, ...
"""

from schemas.user import UserCreate, UserOut, Token
from schemas.teacher import TeacherCreate, TeacherUpdate, TeacherOut

__all__ = [
    "UserCreate",
    "UserOut",
    "Token",
    "TeacherCreate",
    "TeacherUpdate",
    "TeacherOut",
]
