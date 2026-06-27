"""
Роутер управления курсами (CRUD).

Эндпоинты (доступны только администратору):
  - POST   /api/courses       — создать курс;
  - GET    /api/courses       — список курсов с пагинацией (20 на страницу);
  - GET    /api/courses/{id}  — один курс по ID;
  - PUT    /api/courses/{id}  — редактировать курс;
  - DELETE /api/courses/{id}  — удалить курс (каскадно: группы, расписание, занятия).

Проверка: дата окончания курса не может быть раньше даты начала.
"""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from database import get_db
from models import Course
from schemas import CourseCreate, CourseUpdate, CourseOut, CoursePage
from middleware.auth import require_admin

# Количество курсов на одной странице списка (по требованию ТЗ).
PAGE_SIZE = 20

# Все эндпоинты этого роутера требуют прав администратора.
router = APIRouter(
    prefix="/api/courses",
    tags=["Курсы"],
    dependencies=[Depends(require_admin)],
)


def _get_course_or_404(course_id: int, db: Session) -> Course:
    """Находит курс по ID или возбуждает 404."""
    course = db.query(Course).filter(Course.id == course_id).first()
    if course is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Курс не найден",
        )
    return course


@router.post(
    "",
    response_model=CourseOut,
    status_code=status.HTTP_201_CREATED,
    summary="Создать курс",
)
def create_course(data: CourseCreate, db: Session = Depends(get_db)):
    """
    Создаёт новый курс.

    Тело запроса:
        {"name": "Python с нуля", "description": "...",
         "start_date": "2026-06-01", "end_date": "2026-07-01", "lesson_count": 10}

    Ответ (201): данные созданного курса.

    Ошибки:
        422 — дата окончания раньше даты начала (или другие ошибки валидации).
    """
    course = Course(
        name=data.name,
        description=data.description,
        start_date=data.start_date,
        end_date=data.end_date,
        lesson_count=data.lesson_count,
    )
    db.add(course)
    db.commit()
    db.refresh(course)
    return course


@router.get(
    "",
    response_model=CoursePage,
    summary="Список курсов (с пагинацией)",
)
def list_courses(
    page: int = Query(1, ge=1, description="Номер страницы (с 1)"),
    db: Session = Depends(get_db),
):
    """
    Возвращает страницу списка курсов (по 20 на страницу).

    Параметры запроса:
        page — номер страницы (по умолчанию 1).

    Ответ (200):
        {"items": [...], "total": 42, "page": 1, "page_size": 20}
    """
    total = db.query(Course).count()
    items = (
        db.query(Course)
        .order_by(Course.id)
        .offset((page - 1) * PAGE_SIZE)
        .limit(PAGE_SIZE)
        .all()
    )
    return CoursePage(items=items, total=total, page=page, page_size=PAGE_SIZE)


@router.get(
    "/{course_id}",
    response_model=CourseOut,
    summary="Курс по ID",
)
def get_course(course_id: int, db: Session = Depends(get_db)):
    """
    Возвращает один курс по его ID.

    Ответ (200): данные курса.
    Ошибки: 404 — курс не найден.
    """
    return _get_course_or_404(course_id, db)


@router.put(
    "/{course_id}",
    response_model=CourseOut,
    summary="Редактировать курс",
)
def update_course(
    course_id: int,
    data: CourseUpdate,
    db: Session = Depends(get_db),
):
    """
    Редактирует поля курса (любое подмножество полей).

    Ответ (200): обновлённые данные курса.

    Ошибки:
        404 — курс не найден;
        422 — после изменений дата окончания оказалась раньше даты начала.
    """
    course = _get_course_or_404(course_id, db)

    # Применяем только переданные поля.
    if data.name is not None:
        course.name = data.name
    if data.description is not None:
        course.description = data.description
    if data.start_date is not None:
        course.start_date = data.start_date
    if data.end_date is not None:
        course.end_date = data.end_date
    if data.lesson_count is not None:
        course.lesson_count = data.lesson_count

    # Проверяем корректность дат с учётом уже применённых изменений.
    if course.end_date < course.start_date:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Дата окончания не может быть раньше даты начала",
        )

    db.commit()
    db.refresh(course)
    return course


@router.delete(
    "/{course_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Удалить курс",
)
def delete_course(course_id: int, db: Session = Depends(get_db)):
    """
    Удаляет курс вместе со всеми связанными данными.

    Каскадно удаляются: группы курса, студенты этих групп, записи
    расписания и связанные занятия (настроено в моделях).

    Ответ (204): курс удалён (тело ответа пустое).
    Ошибки: 404 — курс не найден.
    """
    course = _get_course_or_404(course_id, db)
    db.delete(course)
    db.commit()
    # При статусе 204 тело ответа не возвращается.
