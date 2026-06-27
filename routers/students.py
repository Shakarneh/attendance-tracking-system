"""
Роутер управления студентами (CRUD + импорт из CSV).

Эндпоинты (доступны только администратору):
  - POST   /api/students          — добавить студента в группу;
  - POST   /api/students/import   — массовый импорт студентов из CSV;
  - GET    /api/students          — список студентов (фильтр по группе, поиск по ФИО);
  - GET    /api/students/{id}     — один студент по ID;
  - PUT    /api/students/{id}     — редактировать студента;
  - DELETE /api/students/{id}     — удалить студента из группы.
"""

import csv
import io

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from sqlalchemy.orm import Session

from database import get_db
from models import Student, Group
from schemas import StudentCreate, StudentUpdate, StudentOut, StudentImportResult
from middleware.auth import require_admin

# Все эндпоинты этого роутера требуют прав администратора.
router = APIRouter(
    prefix="/api/students",
    tags=["Студенты"],
    dependencies=[Depends(require_admin)],
)


def _get_student_or_404(student_id: int, db: Session) -> Student:
    """Находит студента по ID или возбуждает 404."""
    student = db.query(Student).filter(Student.id == student_id).first()
    if student is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Студент не найден",
        )
    return student


def _ensure_group_exists(group_id: int, db: Session) -> Group:
    """Проверяет, что группа существует, иначе возбуждает 404."""
    group = db.query(Group).filter(Group.id == group_id).first()
    if group is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Группа с указанным group_id не найдена",
        )
    return group


@router.post(
    "",
    response_model=StudentOut,
    status_code=status.HTTP_201_CREATED,
    summary="Добавить студента",
)
def create_student(data: StudentCreate, db: Session = Depends(get_db)):
    """
    Добавляет студента в группу.

    Тело запроса:
        {"full_name": "Иванов Иван", "group_id": 1}

    Ответ (201): данные добавленного студента.
    Ошибки: 404 — группа с указанным group_id не найдена.
    """
    _ensure_group_exists(data.group_id, db)

    student = Student(full_name=data.full_name, group_id=data.group_id)
    db.add(student)
    db.commit()
    db.refresh(student)
    return student


@router.post(
    "/import",
    response_model=StudentImportResult,
    status_code=status.HTTP_201_CREATED,
    summary="Импорт студентов из CSV",
)
def import_students(
    group_id: int = Form(..., description="ID группы, в которую импортировать студентов"),
    file: UploadFile = File(..., description="CSV-файл: один столбец с ФИО"),
    db: Session = Depends(get_db),
):
    """
    Массово добавляет студентов в группу из CSV-файла.

    Формат файла: один столбец с ФИО, по одному студенту в строке.
    Первая строка-заголовок ("full_name" / "ФИО") при наличии пропускается.
    Пустые строки игнорируются.

    Поля формы (multipart/form-data):
        group_id — ID группы;
        file     — CSV-файл.

    Ответ (201):
        {"imported": 3, "items": [...]}

    Ошибки:
        404 — группа не найдена;
        422 — файл не CSV или пустой (нет ни одного ФИО).
    """
    _ensure_group_exists(group_id, db)

    # Читаем файл и декодируем как UTF-8 (с поддержкой BOM от Excel).
    raw = file.file.read()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Файл должен быть в кодировке UTF-8",
        )

    # Разбираем CSV. Берём только первый столбец каждой строки (ФИО).
    reader = csv.reader(io.StringIO(text))
    names: list[str] = []
    for row in reader:
        if not row:
            continue
        name = row[0].strip()
        if not name:
            continue
        # Пропускаем строку-заголовок, если она есть.
        if name.lower() in ("full_name", "фио", "имя"):
            continue
        names.append(name)

    if not names:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="В файле не найдено ни одного ФИО",
        )

    students = [Student(full_name=name, group_id=group_id) for name in names]
    db.add_all(students)
    db.commit()
    for student in students:
        db.refresh(student)

    return StudentImportResult(imported=len(students), items=students)


@router.get(
    "",
    response_model=list[StudentOut],
    summary="Список студентов",
)
def list_students(
    group_id: int | None = Query(None, description="Фильтр: только студенты этой группы"),
    search: str | None = Query(None, description="Поиск по части ФИО"),
    db: Session = Depends(get_db),
):
    """
    Возвращает список студентов. Можно фильтровать по группе и искать по ФИО.

    Параметры запроса:
        group_id — если указан, вернутся только студенты этой группы;
        search   — если указан, вернутся студенты, в ФИО которых встречается
                   эта подстрока (без учёта регистра).

    Ответ (200): массив студентов.
    """
    query = db.query(Student)
    if group_id is not None:
        query = query.filter(Student.group_id == group_id)
    if search:
        query = query.filter(Student.full_name.ilike(f"%{search}%"))
    return query.order_by(Student.full_name).all()


@router.get(
    "/{student_id}",
    response_model=StudentOut,
    summary="Студент по ID",
)
def get_student(student_id: int, db: Session = Depends(get_db)):
    """
    Возвращает одного студента по его ID.

    Ответ (200): данные студента.
    Ошибки: 404 — студент не найден.
    """
    return _get_student_or_404(student_id, db)


@router.put(
    "/{student_id}",
    response_model=StudentOut,
    summary="Редактировать студента",
)
def update_student(
    student_id: int,
    data: StudentUpdate,
    db: Session = Depends(get_db),
):
    """
    Редактирует ФИО студента и/или переводит его в другую группу.

    Ответ (200): обновлённые данные студента.

    Ошибки:
        404 — студент не найден или новая группа не найдена.
    """
    student = _get_student_or_404(student_id, db)

    if data.full_name is not None:
        student.full_name = data.full_name
    if data.group_id is not None:
        # Новая группа должна существовать.
        _ensure_group_exists(data.group_id, db)
        student.group_id = data.group_id

    db.commit()
    db.refresh(student)
    return student


@router.delete(
    "/{student_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Удалить студента",
)
def delete_student(student_id: int, db: Session = Depends(get_db)):
    """
    Удаляет студента из группы.

    Ответ (204): студент удалён (тело ответа пустое).
    Ошибки: 404 — студент не найден.
    """
    student = _get_student_or_404(student_id, db)
    db.delete(student)
    db.commit()
    # При статусе 204 тело ответа не возвращается.
