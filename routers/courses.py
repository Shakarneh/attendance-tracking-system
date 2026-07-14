"""
Роутер управления курсами (CRUD + управление связями с группами/преподавателями).

Эндпоинты (доступны только администратору):
  - POST   /api/courses                    — создать курс;
  - GET    /api/courses                    — список курсов с пагинацией (20 на страницу);
  - GET    /api/courses/{id}                — один курс по ID;
  - PUT    /api/courses/{id}                — редактировать курс;
  - DELETE /api/courses/{id}                — удалить курс (группы и преподаватели НЕ удаляются);
  - POST   /api/courses/{id}/groups/{gid}   — привязать группу к курсу;
  - DELETE /api/courses/{id}/groups/{gid}   — отвязать группу от курса;
  - POST   /api/courses/{id}/teachers/{tid} — закрепить преподавателя за курсом;
  - DELETE /api/courses/{id}/teachers/{tid} — снять преподавателя с курса.

Проверка: дата окончания курса не может быть раньше даты начала.

Группа может учиться на нескольких курсах, курс может вести несколько
преподавателей — связи многие-ко-многим (см. models/associations.py).
Управлять ими можно и через эти эндпоинты, и через GroupCreate/Update и
TeacherCreate/Update (поле course_ids) — что удобнее в конкретном месте UI.
"""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from database import get_db
from models import Course, Group, Teacher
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


def _to_out(course: Course) -> CourseOut:
    """Собирает CourseOut вручную (списки групп/преподавателей — вычисляемые поля)."""
    return CourseOut(
        id=course.id,
        name=course.name,
        description=course.description,
        start_date=course.start_date,
        end_date=course.end_date,
        lesson_count=course.lesson_count,
        group_ids=[g.id for g in course.groups],
        group_names=[g.name for g in course.groups],
        teacher_ids=[t.id for t in course.teachers],
        teacher_names=[t.full_name for t in course.teachers],
    )


@router.post(
    "",
    response_model=CourseOut,
    status_code=status.HTTP_201_CREATED,
    summary="Создать курс",
)
def create_course(data: CourseCreate, db: Session = Depends(get_db)):
    """
    Создаёт новый курс (без групп/преподавателей — их привязывают отдельно).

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
    return _to_out(course)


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
    return CoursePage(items=[_to_out(c) for c in items], total=total, page=page, page_size=PAGE_SIZE)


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
    return _to_out(_get_course_or_404(course_id, db))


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
    return _to_out(course)


@router.delete(
    "/{course_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Удалить курс",
)
def delete_course(course_id: int, db: Session = Depends(get_db)):
    """
    Удаляет курс.

    Группы и преподаватели, привязанные к курсу, НЕ удаляются (они
    независимые сущности и могут быть привязаны к другим курсам) —
    удаляются только сами связи. Каскадно удаляются расписание курса и
    связанные занятия (посещаемость этих занятий удаляется вместе с ними).

    Ответ (204): курс удалён (тело ответа пустое).
    Ошибки: 404 — курс не найден.
    """
    course = _get_course_or_404(course_id, db)
    db.delete(course)
    db.commit()
    # При статусе 204 тело ответа не возвращается.


# ---------------------------------------------------------------------------
# Управление связями курс↔группа и курс↔преподаватель
# ---------------------------------------------------------------------------

@router.post(
    "/{course_id}/groups/{group_id}",
    response_model=CourseOut,
    summary="Привязать группу к курсу",
)
def attach_group(course_id: int, group_id: int, db: Session = Depends(get_db)):
    """Привязывает группу к курсу. Ошибки: 404 — курс/группа не найдены."""
    course = _get_course_or_404(course_id, db)
    group = db.query(Group).filter(Group.id == group_id).first()
    if group is None:
        raise HTTPException(status_code=404, detail="Группа не найдена")
    if group not in course.groups:
        course.groups.append(group)
        db.commit()
        db.refresh(course)
    return _to_out(course)


@router.delete(
    "/{course_id}/groups/{group_id}",
    response_model=CourseOut,
    summary="Отвязать группу от курса",
)
def detach_group(course_id: int, group_id: int, db: Session = Depends(get_db)):
    """Отвязывает группу от курса (саму группу не удаляет). Ошибки: 404."""
    course = _get_course_or_404(course_id, db)
    group = db.query(Group).filter(Group.id == group_id).first()
    if group is None:
        raise HTTPException(status_code=404, detail="Группа не найдена")
    if group in course.groups:
        course.groups.remove(group)
        db.commit()
        db.refresh(course)
    return _to_out(course)


@router.post(
    "/{course_id}/teachers/{teacher_id}",
    response_model=CourseOut,
    summary="Закрепить преподавателя за курсом",
)
def attach_teacher(course_id: int, teacher_id: int, db: Session = Depends(get_db)):
    """Закрепляет преподавателя за курсом. Ошибки: 404 — курс/преподаватель не найдены."""
    course = _get_course_or_404(course_id, db)
    teacher = db.query(Teacher).filter(Teacher.id == teacher_id).first()
    if teacher is None:
        raise HTTPException(status_code=404, detail="Преподаватель не найден")
    if teacher not in course.teachers:
        course.teachers.append(teacher)
        db.commit()
        db.refresh(course)
    return _to_out(course)


@router.delete(
    "/{course_id}/teachers/{teacher_id}",
    response_model=CourseOut,
    summary="Снять преподавателя с курса",
)
def detach_teacher(course_id: int, teacher_id: int, db: Session = Depends(get_db)):
    """Снимает преподавателя с курса (самого преподавателя не удаляет). Ошибки: 404."""
    course = _get_course_or_404(course_id, db)
    teacher = db.query(Teacher).filter(Teacher.id == teacher_id).first()
    if teacher is None:
        raise HTTPException(status_code=404, detail="Преподаватель не найден")
    if teacher in course.teachers:
        course.teachers.remove(teacher)
        db.commit()
        db.refresh(course)
    return _to_out(course)
