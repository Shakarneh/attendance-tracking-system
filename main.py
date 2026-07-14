import os
import re

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from database import engine, Base
from config import BASE_DIR

# Импортируем пакет моделей, чтобы SQLAlchemy зарегистрировал все таблицы
# до вызова Base.metadata.create_all() ниже.
import models  # noqa: F401

from utils.bootstrap import create_default_admin
from utils.migrations import run_migrations
from routers import auth, users, teachers, courses, groups, students, schedule, reports, attendance

# Папка с фронтендом (HTML/CSS/JS).
STATIC_DIR = os.path.join(BASE_DIR, "static")

# Создаём экземпляр приложения FastAPI
# title и description отображаются на странице документации /docs
app = FastAPI(
    title="Система учета посещаемости",
    description="API для учета посещаемости студентов корпоративного обучения",
    version="1.0.0"
)

# Настройка CORS — разрешаем фронтенду обращаться к API из браузера.
# Без этого браузер блокирует запросы, если фронт открыт на другом адресе/порту
# (например, Live Server на http://127.0.0.1:5500).
# Токен передаётся в заголовке Authorization (Bearer), куки не используются,
# поэтому allow_credentials можно оставить False, а источники разрешить любые.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],          # для разработки: любой источник
    allow_credentials=False,
    allow_methods=["*"],          # GET, POST, PUT, DELETE и т.д.
    allow_headers=["*"],          # в т.ч. Authorization и Content-Type
)

# Создаём все таблицы в базе данных при запуске
# Если таблицы уже существуют — ничего не произойдёт
Base.metadata.create_all(bind=engine)
run_migrations(engine)


@app.on_event("startup")
def on_startup():
    """
    Действия при запуске приложения.
    Создаёт администратора по умолчанию, если его ещё нет.
    """
    create_default_admin()


# Подключаем роутеры (группы эндпоинтов)
app.include_router(auth.router)
app.include_router(users.router)
app.include_router(teachers.router)
app.include_router(courses.router)
app.include_router(groups.router)
app.include_router(students.router)
app.include_router(schedule.router)
app.include_router(reports.router)
app.include_router(attendance.router)

# Отдаём статические файлы фронтенда (css, js, картинки) по адресу /static.
# Например, файл static/css/style.css будет доступен как /static/css/style.css.
if os.path.isdir(STATIC_DIR):
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/")
def root():
    """
    Корневой эндпоинт — отдаёт стартовую страницу фронтенда.

    Порядок: static/index.html → static/login.html → JSON-сообщение.
    Так приложение работает с одного сервера (http://127.0.0.1:8000),
    а если фронтенда ещё нет — по JSON видно, что API работает.
    """
    for page in ("index.html", "login.html"):
        path = os.path.join(STATIC_DIR, page)
        if os.path.isfile(path):
            return FileResponse(path)
    return {"message": "Система учета посещаемости работает"}


def _serve_frontend_page(subdir: str, page: str) -> FileResponse:
    """
    Отдаёт HTML-страницу фронтенда из static/<subdir>/<page>.html.

    Фронтенд использует «чистые» адреса без .html (например /admin/dashboard),
    поэтому бэкенд сопоставляет их с файлами в папке static.
    В имени страницы разрешены только буквы, цифры, «-» и «_» —
    защита от выхода за пределы папки static (например, "../").
    """
    if not re.fullmatch(r"[A-Za-z0-9_-]+", page):
        raise HTTPException(status_code=404, detail="Страница не найдена")
    path = os.path.join(STATIC_DIR, subdir, f"{page}.html")
    if os.path.isfile(path):
        return FileResponse(path)
    raise HTTPException(status_code=404, detail="Страница не найдена")


@app.get("/login")
def login_page():
    """
    Страница входа.

    Фронтенд (logout() и checkAuth() на всех страницах админки/преподавателя)
    перенаправляет неавторизованных пользователей на "/login". Раньше такого
    маршрута не было — существовал только "/", отдававший login.html, поэтому
    после выхода из системы пользователь попадал на страницу 404 (страничку
    с ошибкой), а по кнопке "Назад" браузер показывал предыдущую страницу
    из кэша (bfcache) без валидного токена, из-за чего переходы по ссылкам
    внутри неё снова вели на несуществующий "/login" и, соответственно,
    на страницу ошибки.
    """
    path = os.path.join(STATIC_DIR, "login.html")
    if os.path.isfile(path):
        return FileResponse(path)
    raise HTTPException(status_code=404, detail="Страница входа не найдена")


@app.get("/admin/{page}")
def admin_page(page: str):
    """Страницы админ-панели: /admin/dashboard → static/admin/dashboard.html."""
    return _serve_frontend_page("admin", page)


@app.get("/teacher/{page}")
def teacher_page(page: str):
    """Страницы преподавателя: /teacher/history → static/teacher/history.html."""
    return _serve_frontend_page("teacher", page)