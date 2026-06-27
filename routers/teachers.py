"""
Роутер управления преподавателями (CRUD).

Эндпоинты (доступны только администратору):
  - POST   /api/teachers        — создать профиль преподавателя;
  - GET    /api/teachers        — список всех преподавателей;
  - GET    /api/teachers/{id}   — один преподаватель по ID;
  - PUT    /api/teachers/{id}   — редактировать ФИО / кафедру;
  - DELETE /api/teachers/{id}   — удалить (если нет занятий в расписании).

Профиль преподавателя привязан к учётной записи пользователя (User)
с ролью "teacher". Один пользователь — один профиль преподавателя.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from database import get_db
from models import User, Teacher, ROLE_TEACHER
from schemas import TeacherCreate, TeacherUpdate, TeacherOut
from middleware.auth import require_admin

# Все эндпоинты этого роутера требуют прав администратора (require_admin).
router = APIRouter(
    prefix="/api/teachers",
    tags=["Преподаватели"],
    dependencies=[Depends(require_admin)],
)


def _get_teacher_or_404(teacher_id: int, db: Session) -> Teacher:
    """
    Находит преподавателя по ID или возбуждает 404.

    Вспомогательная функция, чтобы не повторять поиск в каждом эндпоинте.
    """
    teacher = db.query(Teacher).filter(Teacher.id == teacher_id).first()
    if teacher is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Преподаватель не найден",
        )
    return teacher


@router.post(
    "",
    response_model=TeacherOut,
    status_code=status.HTTP_201_CREATED,
    summary="Создать преподавателя",
)
def create_teacher(data: TeacherCreate, db: Session = Depends(get_db)):
    """
    Создаёт профиль преподавателя, привязанный к существующему пользователю.

    Тело запроса:
        {"user_id": 2, "full_name": "Иванов Иван", "department": "Кафедра ИТ"}

    Ответ (201): данные созданного преподавателя.

    Ошибки:
        404 — пользователь с указанным user_id не найден;
        409 — у пользователя уже есть профиль преподавателя;
        422 — роль пользователя не "teacher".
    """
    # Пользователь должен существовать.
    user = db.query(User).filter(User.id == data.user_id).first()
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Пользователь с указанным user_id не найден",
        )

    # Привязывать профиль преподавателя можно только к пользователю-преподавателю.
    if user.role != ROLE_TEACHER:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Роль пользователя должна быть 'teacher'",
        )

    # У одного пользователя может быть только один профиль (user_id уникален).
    existing = db.query(Teacher).filter(Teacher.user_id == data.user_id).first()
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="У этого пользователя уже есть профиль преподавателя",
        )

    teacher = Teacher(
        user_id=data.user_id,
        full_name=data.full_name,
        department=data.department,
    )
    db.add(teacher)
    db.commit()
    db.refresh(teacher)
    return teacher


@router.get(
    "",
    response_model=list[TeacherOut],
    summary="Список преподавателей",
)
def list_teachers(db: Session = Depends(get_db)):
    """
    Возвращает список всех преподавателей.

    Ответ (200): массив объектов преподавателей.
    """
    return db.query(Teacher).order_by(Teacher.id).all()


@router.get(
    "/{teacher_id}",
    response_model=TeacherOut,
    summary="Преподаватель по ID",
)
def get_teacher(teacher_id: int, db: Session = Depends(get_db)):
    """
    Возвращает одного преподавателя по его ID.

    Ответ (200): данные преподавателя.
    Ошибки: 404 — преподаватель не найден.
    """
    return _get_teacher_or_404(teacher_id, db)


@router.put(
    "/{teacher_id}",
    response_model=TeacherOut,
    summary="Редактировать преподавателя",
)
def update_teacher(
    teacher_id: int,
    data: TeacherUpdate,
    db: Session = Depends(get_db),
):
    """
    Редактирует ФИО и/или кафедру преподавателя.

    Тело запроса (передавать можно только изменяемые поля):
        {"full_name": "Петров Пётр", "department": "Кафедра математики"}

    Ответ (200): обновлённые данные преподавателя.
    Ошибки: 404 — преподаватель не найден.
    """
    teacher = _get_teacher_or_404(teacher_id, db)

    # Обновляем только те поля, которые были переданы в запросе.
    if data.full_name is not None:
        teacher.full_name = data.full_name
    if data.department is not None:
        teacher.department = data.department

    db.commit()
    db.refresh(teacher)
    return teacher


@router.delete(
    "/{teacher_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Удалить преподавателя",
)
def delete_teacher(teacher_id: int, db: Session = Depends(get_db)):
    """
    Удаляет преподавателя, если у него нет занятий в расписании.

    Ответ (204): преподаватель удалён (тело ответа пустое).

    Ошибки:
        404 — преподаватель не найден;
        409 — у преподавателя есть занятия в расписании (сначала их нужно
              переназначить или удалить).
    """
    teacher = _get_teacher_or_404(teacher_id, db)

    # Нельзя удалить преподавателя, за которым закреплены занятия.
    if teacher.schedules:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Нельзя удалить преподавателя: у него есть занятия в расписании",
        )

    db.delete(teacher)
    db.commit()
    # При статусе 204 тело ответа не возвращается.
