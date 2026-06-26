from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from config import DATABASE_URL

# Создаём движок — он управляет подключением к базе данных
# connect_args нужен только для SQLite, чтобы разрешить многопоточность
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})

# Создаём фабрику сессий — через сессию мы общаемся с базой данных
# autocommit=False: изменения сохраняются только когда мы явно вызовем commit()
# autoflush=False: данные не отправляются в БД автоматически
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Базовый класс для всех моделей (таблиц)
# Все модели будут наследоваться от этого класса
Base = declarative_base()


def get_db():
    """
    Функция-генератор для получения сессии базы данных.
    Используется в каждом эндпоинте через Depends().
    После завершения запроса сессия автоматически закрывается.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()