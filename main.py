from fastapi import FastAPI
from database import engine, Base

# Импортируем пакет моделей, чтобы SQLAlchemy зарегистрировал все таблицы
# до вызова Base.metadata.create_all() ниже.
import models  # noqa: F401

from utils.bootstrap import create_default_admin
from routers import auth, teachers, courses, groups, students, schedule

# Создаём экземпляр приложения FastAPI
# title и description отображаются на странице документации /docs
app = FastAPI(
    title="Система учета посещаемости",
    description="API для учета посещаемости студентов корпоративного обучения",
    version="1.0.0"
)

# Создаём все таблицы в базе данных при запуске
# Если таблицы уже существуют — ничего не произойдёт
Base.metadata.create_all(bind=engine)


@app.on_event("startup")
def on_startup():
    """
    Действия при запуске приложения.
    Создаёт администратора по умолчанию, если его ещё нет.
    """
    create_default_admin()


# Подключаем роутеры (группы эндпоинтов)
app.include_router(auth.router)
app.include_router(teachers.router)
app.include_router(courses.router)
app.include_router(groups.router)
app.include_router(students.router)
app.include_router(schedule.router)


@app.get("/")
def root():
    """
    Корневой эндпоинт — проверка что сервер работает.
    Откройте http://127.0.0.1:8000/ в браузере — увидите это сообщение.
    """
    return {"message": "Система учета посещаемости работает"}