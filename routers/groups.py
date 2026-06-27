"""
Роутер управления группами (CRUD).

Эндпоинты (доступны только администратору):
  - POST   /api/groups            — создать группу в курсе;
  - GET    /api/groups            — список групп (фильтр по курсу);
  - GET    /api/groups/{id}       — одна группа по ID;
  - PUT    /api/groups/{id}       — переименовать группу;
  - DELETE /api/groups/{id}       — удалить группу (если в ней нет студентов).

Ограничение: внутри одного курса не может быть двух групп с одинаковым
названием.
"""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from database import get_db
from models import Group, Course
from schemas import GroupCreate, GroupUpdate, GroupOut
from middleware.auth import require_admin

# Все эндпоинты этого роутера требуют прав администратора.
router = APIRouter(
    prefix="/api/groups",
    tags=["Группы"],
    dependencies=[Depends(require_admin)],
)


def _get_group_or_404(group_id: int, db: Session) -> Group:
    """Находит группу по ID или возбуждает 404."""
    group = db.query(Group).filter(Group.id == group_id).first()
    if group is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Группа не найдена",
        )
    return group


def _ensure_unique_name(course_id: int, name: str, db: Session, exclude_id: int | None = None) -> None:
    """
    Проверяет, что в курсе нет другой группы с таким же названием.

    Параметры:
        exclude_id — ID группы, которую нужно исключить из проверки
                     (используется при редактировании самой группы).

    Возбуждает 409, если имя уже занято.
    """
    query = db.query(Group).filter(Group.course_id == course_id, Group.name == name)
    if exclude_id is not None:
        query = query.filter(Group.id != exclude_id)
    if query.first() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="В этом курсе уже есть группа с таким названием",
        )


@router.post(
    "",
    response_model=GroupOut,
    status_code=status.HTTP_201_CREATED,
    summary="Создать группу",
)
def create_group(data: GroupCreate, db: Session = Depends(get_db)):
    """
    Создаёт группу внутри указанного курса.

    Тело запроса:
        {"name": "Группа А", "course_id": 1}

    Ответ (201): данные созданной группы.

    Ошибки:
        404 — курс с указанным course_id не найден;
        409 — в курсе уже есть группа с таким названием.
    """
    # Курс должен существовать.
    course = db.query(Course).filter(Course.id == data.course_id).first()
    if course is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Курс с указанным course_id не найден",
        )

    _ensure_unique_name(data.course_id, data.name, db)

    group = Group(name=data.name, course_id=data.course_id)
    db.add(group)
    db.commit()
    db.refresh(group)
    return group


@router.get(
    "",
    response_model=list[GroupOut],
    summary="Список групп",
)
def list_groups(
    course_id: int | None = Query(None, description="Фильтр: только группы этого курса"),
    db: Session = Depends(get_db),
):
    """
    Возвращает список групп. Можно отфильтровать по курсу.

    Параметры запроса:
        course_id — если указан, вернутся только группы этого курса.

    Ответ (200): массив групп.
    """
    query = db.query(Group)
    if course_id is not None:
        query = query.filter(Group.course_id == course_id)
    return query.order_by(Group.id).all()


@router.get(
    "/{group_id}",
    response_model=GroupOut,
    summary="Группа по ID",
)
def get_group(group_id: int, db: Session = Depends(get_db)):
    """
    Возвращает одну группу по её ID.

    Ответ (200): данные группы.
    Ошибки: 404 — группа не найдена.
    """
    return _get_group_or_404(group_id, db)


@router.put(
    "/{group_id}",
    response_model=GroupOut,
    summary="Переименовать группу",
)
def update_group(
    group_id: int,
    data: GroupUpdate,
    db: Session = Depends(get_db),
):
    """
    Меняет название группы.

    Ответ (200): обновлённые данные группы.

    Ошибки:
        404 — группа не найдена;
        409 — в курсе уже есть другая группа с таким названием.
    """
    group = _get_group_or_404(group_id, db)

    # Проверяем уникальность нового имени внутри того же курса.
    _ensure_unique_name(group.course_id, data.name, db, exclude_id=group.id)

    group.name = data.name
    db.commit()
    db.refresh(group)
    return group


@router.delete(
    "/{group_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Удалить группу",
)
def delete_group(group_id: int, db: Session = Depends(get_db)):
    """
    Удаляет группу, если в ней нет студентов.

    Ответ (204): группа удалена (тело ответа пустое).

    Ошибки:
        404 — группа не найдена;
        409 — в группе есть студенты (сначала их нужно удалить или перевести).
    """
    group = _get_group_or_404(group_id, db)

    # Нельзя удалить группу, в которой числятся студенты.
    if group.students:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Нельзя удалить группу: в ней есть студенты",
        )

    db.delete(group)
    db.commit()
    # При статусе 204 тело ответа не возвращается.
