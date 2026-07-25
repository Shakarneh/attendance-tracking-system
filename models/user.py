"""
Модель пользователя системы.

Пользователь — это учётная запись для входа в систему (логин + пароль).
У каждого пользователя есть роль: администратор или преподаватель.
Пароль никогда не хранится в открытом виде — только его bcrypt-хеш.
"""

from sqlalchemy import Column, Integer, String, Boolean
from sqlalchemy.orm import relationship

from database import Base

# Возможные роли пользователя в системе.
# В системе только две роли (по требованию заказчика).
ROLE_ADMIN = "admin"
ROLE_TEACHER = "teacher"
ROLE_CURATOR = "curator"

# Роли с правами преподавателя (преподаватель и куратор — одинаковые права).
TEACHER_LEVEL_ROLES = (ROLE_TEACHER, ROLE_CURATOR)


class User(Base):
    """
    Таблица пользователей (users).

    Поля:
        id            — первичный ключ.
        username      — логин для входа (уникальный).
        password_hash — bcrypt-хеш пароля (открытый пароль не хранится).
        role          — роль: "admin" или "teacher".
        is_active     — активна ли учётная запись (False = доступ заблокирован).
    """

    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, unique=True, nullable=False, index=True)
    password_hash = Column(String, nullable=False)
    role = Column(String, nullable=False, default=ROLE_TEACHER)
    is_active = Column(Boolean, nullable=False, default=True)

    # Связь "один к одному" с преподавателем.
    # Если пользователь — преподаватель, здесь будет его профиль.
    # Удаление пользователя удаляет связанный профиль преподавателя.
    teacher = relationship(
        "Teacher",
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan",
    )

    def __repr__(self):
        return f"<User id={self.id} username={self.username!r} role={self.role!r}>"
