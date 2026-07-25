"""
Зависимости (dependencies) для проверки авторизации и ролей.

Используются в эндпоинтах через Depends():
  - get_current_user — достаёт пользователя из JWT-токена;
  - require_admin    — пропускает только администратора;
  - require_teacher  — пропускает только преподавателя.

Токен передаётся в заголовке Authorization: Bearer <token>.
"""

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from database import get_db
from models import User, ROLE_ADMIN, TEACHER_LEVEL_ROLES 
from utils.security import decode_access_token

# Схема OAuth2: FastAPI будет искать токен в заголовке Authorization
# и покажет кнопку "Authorize" в документации /docs.
# tokenUrl указывает на эндпоинт входа.
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="api/login")


def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> User:
    """
    Возвращает текущего пользователя по JWT-токену.

    Шаги:
        1. Расшифровать токен.
        2. Найти пользователя по id из токена.
        3. Проверить, что учётная запись активна.

    Ошибки:
        401 — токен отсутствует/недействителен или пользователь не найден;
        403 — учётная запись заблокирована (is_active = False).
    """
    credentials_error = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Недействительный токен авторизации",
        headers={"WWW-Authenticate": "Bearer"},
    )

    payload = decode_access_token(token)
    if payload is None:
        raise credentials_error

    user_id = payload.get("sub")
    if user_id is None:
        raise credentials_error

    user = db.query(User).filter(User.id == int(user_id)).first()
    if user is None:
        raise credentials_error

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Учётная запись заблокирована",
        )

    return user


def require_admin(current_user: User = Depends(get_current_user)) -> User:
    """
    Пропускает только администратора.

    Возвращает пользователя, если его роль — "admin".
    Иначе возбуждает 403 (доступ запрещён).
    """
    if current_user.role != ROLE_ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Доступ только для администратора",
        )
    return current_user


def require_teacher(current_user: User = Depends(get_current_user)) -> User:
    """
    Пропускает только преподавателя.

    Возвращает пользователя, если его роль — "teacher".
    Иначе возбуждает 403 (доступ запрещён).
    """
    if current_user.role not in TEACHER_LEVEL_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Доступ только для преподавателя",
        )
    return current_user
