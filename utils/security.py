"""
Утилиты безопасности: хеширование паролей и работа с JWT-токенами.

Пароли хешируются алгоритмом bcrypt (через passlib) — в базе хранится
только хеш. JWT-токен выдаётся при входе и содержит идентификатор
пользователя и его роль; на каждом защищённом запросе токен проверяется.
"""

from datetime import datetime, timedelta, timezone

import bcrypt
from jose import jwt, JWTError

from config import SECRET_KEY, ALGORITHM, ACCESS_TOKEN_EXPIRE_MINUTES

# bcrypt работает с байтами и не принимает пароли длиннее 72 байт.
# Усекаем пароль до этого предела, чтобы избежать ошибки на длинных паролях.
_BCRYPT_MAX_BYTES = 72


def _to_bcrypt_bytes(password: str) -> bytes:
    """Кодирует пароль в байты и усекает до лимита bcrypt (72 байта)."""
    return password.encode("utf-8")[:_BCRYPT_MAX_BYTES]


def hash_password(password: str) -> str:
    """
    Возвращает bcrypt-хеш пароля.

    Параметры:
        password — пароль в открытом виде.
    Возвращает:
        строку-хеш для сохранения в базе данных.
    """
    hashed = bcrypt.hashpw(_to_bcrypt_bytes(password), bcrypt.gensalt())
    return hashed.decode("utf-8")


def verify_password(plain_password: str, password_hash: str) -> bool:
    """
    Проверяет, соответствует ли открытый пароль сохранённому хешу.

    Параметры:
        plain_password — введённый пользователем пароль.
        password_hash  — хеш из базы данных.
    Возвращает:
        True, если пароль верный, иначе False.
    """
    try:
        return bcrypt.checkpw(
            _to_bcrypt_bytes(plain_password),
            password_hash.encode("utf-8"),
        )
    except ValueError:
        # Некорректный формат хеша в базе — считаем пароль неверным.
        return False


def create_access_token(data: dict, expires_minutes: int | None = None) -> str:
    """
    Создаёт подписанный JWT-токен.

    Параметры:
        data            — данные для записи в токен (например, {"sub": "1", "role": "admin"}).
        expires_minutes — время жизни токена в минутах (по умолчанию из config).
    Возвращает:
        строку JWT-токена.
    """
    to_encode = data.copy()
    minutes = expires_minutes if expires_minutes is not None else ACCESS_TOKEN_EXPIRE_MINUTES
    expire = datetime.now(timezone.utc) + timedelta(minutes=minutes)
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)


def decode_access_token(token: str) -> dict | None:
    """
    Проверяет и расшифровывает JWT-токен.

    Параметры:
        token — строка JWT-токена.
    Возвращает:
        словарь с данными токена, если токен валиден и не истёк;
        None — если токен недействителен или просрочен.
    """
    try:
        return jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    except JWTError:
        return None
