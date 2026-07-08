"""
Роутер управления пользователями.

Эндпоинты (доступны только администратору):
  - POST /api/users                — создать учётную запись пользователя.
  - GET  /api/users                — список пользователей (логин, роль).
  - PUT  /api/users/{id}/password  — сбросить пароль пользователя.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from database import get_db
from models import User, ROLE_ADMIN, ROLE_TEACHER
from schemas import UserCreate, UserOut, PasswordResetRequest
from middleware.auth import require_admin
from utils.security import hash_password

# Все эндпоинты этого роутера требуют прав администратора.
router = APIRouter(
    prefix="/api/users",
    tags=["Пользователи"],
    dependencies=[Depends(require_admin)],
)

@router.post(
    "",
    response_model=UserOut,
    status_code=status.HTTP_201_CREATED,
    summary="Создать пользователя",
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
    if data.role not in (ROLE_ADMIN, ROLE_TEACHER):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Роль должна быть 'admin' или 'teacher'",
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


@router.get("", response_model=list[UserOut], summary="Список пользователей")
def list_users(db: Session = Depends(get_db)):
    """
    Возвращает всех пользователей (логин, роль, активность), без паролей.
    Полезно, чтобы узнать логин, соответствующий нужному преподавателю
    (см. также GET /api/teachers — там username виден вместе с ФИО).
    """
    return db.query(User).order_by(User.username).all()


@router.put(
    "/{user_id}/password",
    response_model=UserOut,
    summary="Сбросить пароль пользователя",
)
def reset_password(user_id: int, data: PasswordResetRequest, db: Session = Depends(get_db)):
    """
    Администратор задаёт новый пароль для пользователя (например, если
    исходный пароль преподавателя неизвестен). Полезно, чтобы зайти под
    конкретным преподавателем: сбросить ему пароль на новый, известный вам,
    и войти на /login с его логином.

    Ошибки: 404 — пользователь не найден.
    """
    user = db.query(User).filter(User.id == user_id).first()
    if user is None:
        raise HTTPException(status_code=404, detail="Пользователь не найден")

    user.password_hash = hash_password(data.new_password)
    db.commit()
    db.refresh(user)
    return user

