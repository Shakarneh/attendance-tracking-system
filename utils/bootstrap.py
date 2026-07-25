"""
Инициализация данных при первом запуске.

create_default_admin() создаёт администратора по умолчанию, если в системе
ещё нет ни одного администратора. Логин и пароль берутся из config.py.
Пароль сохраняется в виде bcrypt-хеша.
"""

from sqlalchemy.orm import Session

from database import SessionLocal
from models import User, ROLE_ADMIN
from config import DEFAULT_ADMIN_LOGIN, DEFAULT_ADMIN_PASSWORD
from utils.security import hash_password


def create_default_admin() -> None:
    """
    Создаёт администратора по умолчанию, если администраторов ещё нет.

    Вызывается один раз при запуске приложения. Если администратор уже
    существует — ничего не делает (повторный запуск безопасен).
    """
    db: Session = SessionLocal()
    try:
        existing_admin = db.query(User).filter(User.role == ROLE_ADMIN).first()
        if existing_admin is not None:
            return

        admin = User(
            username=DEFAULT_ADMIN_LOGIN,
            password_hash=hash_password(DEFAULT_ADMIN_PASSWORD),
            role=ROLE_ADMIN,
            is_active=True,
        )
        db.add(admin)
        db.commit()
        # Сообщение латиницей, чтобы не падать на Windows-консоли (cp1252).
        print(f"[startup] Default admin created: login '{DEFAULT_ADMIN_LOGIN}'")
    finally:
        db.close()
