"""
Лёгкие миграции схемы БД.

Base.metadata.create_all() создаёт только отсутствующие таблицы — если
таблица уже существует, новые колонки в неё сама SQLAlchemy не добавит,
а тип связи (например, одиночный внешний ключ vs таблица многие-ко-многим)
и подавно не поменяет. Чтобы не заставлять разработчика вручную накатывать
SQL при обновлении кода, здесь реализованы простые идемпотентные миграции:
безопасно запускать их многократно — уже применённые изменения просто
пропускаются.

Что делает run_migrations():
  1. Добавляет отсутствующие колонки в lessons / attendance_records
     (появились вместе с моделью посещаемости).
  2. Переносит группы с модели "1 группа — 1 курс" (колонка groups.course_id)
     на модель "многие-ко-многим" (таблица course_groups): переносит
     существующие связи, разруливает дублирующиеся названия групп (раньше
     уникальность была в рамках курса, теперь — глобальная) и пересоздаёт
     таблицу groups уже без колонки course_id.
  3. Наполняет таблицу teacher_courses (тоже многие-ко-многим) на основе
     уже существующих записей расписания — чтобы то, что раньше вело
     занятия, не потеряло доступ к своим курсам после миграции.
"""

from sqlalchemy import text
from sqlalchemy.engine import Engine

# Колонки, которые должны существовать в каждой таблице.
# Формат: (таблица, колонка, SQL-тип для ALTER TABLE).
REQUIRED_COLUMNS = [
    ("lessons", "notes", "TEXT"),
    ("lessons", "marked_by_id", "INTEGER"),
    ("lessons", "submitted_at", "DATETIME"),
    ("attendance_records", "reason", "TEXT"),
    ("attendance_records", "updated_by_id", "INTEGER"),
    ("attendance_records", "updated_at", "DATETIME"),
]


def _table_exists(conn, table: str) -> bool:
    row = conn.execute(
        text("SELECT name FROM sqlite_master WHERE type='table' AND name=:table"),
        {"table": table},
    ).first()
    return row is not None


def _existing_columns(conn, table: str) -> set[str]:
    rows = conn.execute(text(f"PRAGMA table_info({table})")).fetchall()
    return {row[1] for row in rows}


def _migrate_columns(conn) -> None:
    """Добавляет отсутствующие колонки посещаемости (см. REQUIRED_COLUMNS)."""
    for table, column, sql_type in REQUIRED_COLUMNS:
        if not _table_exists(conn, table):
            # Таблицы ещё нет — её создаст Base.metadata.create_all()
            # уже с нужной колонкой, миграция не нужна.
            continue
        if column in _existing_columns(conn, table):
            continue
        conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {column} {sql_type}"))


def _migrate_group_course_relation(conn) -> None:
    """
    Переносит группы с "1 группа — 1 курс" на "многие-ко-многим".

    Если в таблице groups всё ещё есть колонка course_id — значит, миграция
    ещё не применялась:
      1. Копируем существующие связи group.course_id в таблицу course_groups.
      2. Разруливаем дублирующиеся названия групп (уникальность была в
         рамках курса, стала — глобальной): вторая и последующие группы
         с одинаковым именем получают суффикс " (2)", " (3)" и т.д.
      3. Пересоздаём таблицу groups уже без колонки course_id (SQLite не
         умеет удалять/менять колонки через ALTER TABLE — только пересозданием).
    """
    if not _table_exists(conn, "groups"):
        return
    if "course_id" not in _existing_columns(conn, "groups"):
        return  # уже мигрировано

    # 1. Переносим существующие связи группа→курс в course_groups.
    conn.execute(text(
        "INSERT OR IGNORE INTO course_groups (course_id, group_id) "
        "SELECT course_id, id FROM groups WHERE course_id IS NOT NULL"
    ))

    # 2. Разруливаем дублирующиеся имена групп перед тем, как сделать имя
    #    глобально уникальным.
    rows = conn.execute(text("SELECT id, name FROM groups ORDER BY id")).fetchall()
    seen: dict[str, int] = {}
    for group_id, name in rows:
        seen[name] = seen.get(name, 0) + 1
        if seen[name] > 1:
            new_name = f"{name} ({seen[name]})"
            conn.execute(
                text("UPDATE groups SET name = :name WHERE id = :id"),
                {"name": new_name, "id": group_id},
            )

    # 3. Пересоздаём таблицу groups без колонки course_id.
    conn.execute(text(
        "CREATE TABLE groups_new (id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE)"
    ))
    conn.execute(text("INSERT INTO groups_new (id, name) SELECT id, name FROM groups"))
    conn.execute(text("DROP TABLE groups"))
    conn.execute(text("ALTER TABLE groups_new RENAME TO groups"))


def _migrate_teacher_course_relation(conn) -> None:
    """
    Наполняет таблицу teacher_courses на основе истории расписания.

    Раньше связь преподаватель↔курс нигде явно не хранилась — преподаватель
    привязывался к курсу только через конкретные записи расписания. Чтобы
    после перехода на многие-ко-многим уже существующие расписания не
    сломались проверкой "преподаватель не привязан к курсу", переносим
    все уникальные пары (teacher_id, course_id), которые встречаются в
    расписании, в teacher_courses. Идемпотентно (INSERT OR IGNORE) —
    можно запускать при каждом старте.
    """
    if not _table_exists(conn, "schedule") or not _table_exists(conn, "teacher_courses"):
        return
    conn.execute(text(
        "INSERT OR IGNORE INTO teacher_courses (teacher_id, course_id) "
        "SELECT DISTINCT teacher_id, course_id FROM schedule"
    ))


def _cleanup_orphan_rows(conn) -> None:
    """
    Удаляет "осиротевшие" строки, оставшиеся после пересоздания таблиц.

    Пересоздание таблицы groups (см. _migrate_group_course_relation) может
    очистить таблицу schedule, при этом связанные занятия в lessons остаются
    и продолжают ссылаться на уже несуществующие записи расписания.

    Из-за этого следующая запись расписания получает id=1 (нумерация в пустой
    таблице начинается заново), код создаёт для неё занятие с schedule_id=1,
    а такое занятие уже есть — срабатывает UNIQUE-ограничение
    lessons.schedule_id, сервер отвечает 500, а фронтенд показывает
    "Ошибка соединения с сервером".

    Поэтому после миграций удаляем занятия без расписания, а вместе с ними —
    отметки посещаемости, ссылающиеся на удалённые занятия. Идемпотентно.
    """
    if _table_exists(conn, "lessons") and _table_exists(conn, "schedule"):
        conn.execute(text(
            "DELETE FROM lessons "
            "WHERE schedule_id NOT IN (SELECT id FROM schedule)"
        ))

    if _table_exists(conn, "attendance_records") and _table_exists(conn, "lessons"):
        conn.execute(text(
            "DELETE FROM attendance_records "
            "WHERE lesson_id NOT IN (SELECT id FROM lessons)"
        ))


def run_migrations(engine: Engine) -> None:
    """Приводит уже существующую базу данных в соответствие с текущими моделями."""
    with engine.begin() as conn:
        _migrate_columns(conn)
        _migrate_group_course_relation(conn)
        _migrate_teacher_course_relation(conn)
        # Чистим "хвосты" после пересоздания таблиц — иначе добавление
        # занятия в расписание падает с 500 (UNIQUE lessons.schedule_id).
        _cleanup_orphan_rows(conn)
