"""
Роутер управления пользователями.

Эндпоинты (доступны только администратору):
  - POST /api/users — создать учётную запись пользователя.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from database import get_db
from models import User, ROLE_ADMIN, ROLE_TEACHER , ROLE_CURATOR
from schemas import UserCreate, UserOut
from middleware.auth import require_admin
from utils.security import hash_password

# Все эндпоинты этого роутера требуют прав администратора.
router = APIRouter(
    prefix="/api/users",
    tags=["Пользователи"],
    dependencies=[Depends(require_admin)],
)

@router.post(
    "",                                        # путь: "" + префикс "/api/users"
    response_model=UserOut,                    # ответ фильтруется через UserOut
    status_code=status.HTTP_201_CREATED,       # код успеха: 201
    summary="Создать пользователя",            # подпись в /docs
)
def create_user(data: UserCreate, db: Session = Depends(get_db)):
    """
    Создаёт учётную запись пользователя (логин + пароль + роль).

    Тело запроса:
        {"username": "teacher1", "password": "teacher123", "role": "teacher"}

    Ответ (201): данные созданного пользователя (без пароля).

    Ошибки:
        409 — логин уже занят;
        422 — недопустимая роль.
    """
    # Роль должна быть одной из допустимых.
    if data.role not in (ROLE_ADMIN, ROLE_TEACHER , ROLE_CURATOR):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Роль должна быть 'admin' или 'teacher' или 'curator'",
        )

    # Логин должен быть свободен.
    existing = db.query(User).filter(User.username == data.username).first()
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Пользователь с таким логином уже существует",
        )

    # Создаём пользователя. Пароль сохраняем только в виде bcrypt-хеша.
    user = User(
        username=data.username,
        password_hash=hash_password(data.password),
        role=data.role,
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user

