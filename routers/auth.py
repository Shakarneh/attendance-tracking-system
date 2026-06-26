"""
Роутер авторизации.

Эндпоинты:
  - POST /api/login — вход по логину и паролю, возвращает JWT-токен.
  - GET  /api/me    — данные текущего пользователя по токену.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from database import get_db
from models import User
from schemas import Token, UserOut
from utils.security import verify_password, create_access_token
from middleware.auth import get_current_user

router = APIRouter(prefix="/api", tags=["Авторизация"])


@router.post("/login", response_model=Token, summary="Вход в систему")
def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
):
    """
    Проверяет логин и пароль, возвращает JWT-токен доступа.

    Поля формы:
        username — логин пользователя;
        password — пароль в открытом виде.

    Ответ (200):
        {"access_token": "<JWT>", "token_type": "bearer"}

    Ошибки:
        401 — неверный логин или пароль;
        403 — учётная запись заблокирована.
    """
    user = db.query(User).filter(User.username == form_data.username).first()

    # Одинаковая ошибка для несуществующего пользователя и неверного пароля —
    # чтобы нельзя было определить, какие логины существуют.
    if user is None or not verify_password(form_data.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Неверный логин или пароль",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Учётная запись заблокирована",
        )

    # В токен кладём id пользователя (sub) и его роль.
    access_token = create_access_token(data={"sub": str(user.id), "role": user.role})
    return Token(access_token=access_token, token_type="bearer")


@router.get("/me", response_model=UserOut, summary="Текущий пользователь")
def read_me(current_user: User = Depends(get_current_user)):
    """
    Возвращает данные пользователя, которому принадлежит токен.

    Требует заголовок: Authorization: Bearer <token>.

    Ответ (200):
        {"id": 1, "username": "admin", "role": "admin", "is_active": true}
    """
    return current_user
