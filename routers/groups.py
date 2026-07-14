"""
Роутер управления группами (CRUD).

Эндпоинты (доступны только администратору):
  - POST   /api/groups            — создать группу (можно сразу с курсами);
  - GET    /api/groups            — список групп (фильтр по курсу);
  - GET    /api/groups/{id}       — одна группа по ID;
  - PUT    /api/groups/{id}       — переименовать и/или поменять список курсов;
  - DELETE /api/groups/{id}       — удалить группу (если в ней нет студентов).

Группа — независимая сущность, привязанная к курсам многие-ко-многим:
одна и та же группа может учиться сразу на нескольких курсах. Название
группы уникально глобально (не в рамках курса, как было раньше).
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


def _get_courses_or_404(course_ids: list[int], db: Session) -> list[Course]:
    """Находит все курсы по списку ID или возбуждает 404, если какого-то нет."""
    if not course_ids:
        return []
    courses = db.query(Course).filter(Course.id.in_(course_ids)).all()
    found_ids = {c.id for c in courses}
    missing = set(course_ids) - found_ids
    if missing:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Курсы не найдены: {sorted(missing)}",
        )
    return courses


def _ensure_unique_name(name: str, db: Session, exclude_id: int | None = None) -> None:
    """Проверяет, что название группы свободно (уникально глобально)."""
    query = db.query(Group).filter(Group.name == name)
    if exclude_id is not None:
        query = query.filter(Group.id != exclude_id)
    if query.first() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Группа с таким названием уже существует",
        )


def _to_out(group: Group) -> GroupOut:
    """Собирает GroupOut вручную (course_ids/course_names — вычисляемые поля)."""
    return GroupOut(
        id=group.id,
        name=group.name,
        course_ids=[c.id for c in group.courses],
        course_names=[c.name for c in group.courses],
    )


@router.post(
    "",
    response_model=GroupOut,
    status_code=status.HTTP_201_CREATED,
    summary="Создать группу",
)
def create_group(data: GroupCreate, db: Session = Depends(get_db)):
    """
    Создаёт группу, при желании сразу привязав её к курсам.

    Тело запроса:
        {"name": "ИТ-232", "course_ids": [1, 2]}

    Ответ (201): данные созданной группы.

    Ошибки:
        404 — один из указанных course_ids не найден;
        409 — группа с таким названием уже существует.
    """
    _ensure_unique_name(data.name, db)
    courses = _get_courses_or_404(data.course_ids, db)

    group = Group(name=data.name)
    group.courses = courses
    db.add(group)
    db.commit()
    db.refresh(group)
    return _to_out(group)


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
        course_id — если указан, вернутся только группы, привязанные к этому курсу.

    Ответ (200): массив групп.
    """
    query = db.query(Group)
    if course_id is not None:
        query = query.filter(Group.courses.any(Course.id == course_id))
    groups = query.order_by(Group.id).all()
    return [_to_out(g) for g in groups]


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
    return _to_out(_get_group_or_404(group_id, db))


@router.put(
    "/{group_id}",
    response_model=GroupOut,
    summary="Редактировать группу",
)
def update_group(
    group_id: int,
    data: GroupUpdate,
    db: Session = Depends(get_db),
):
    """
    Меняет название группы и/или список привязанных курсов.

    Если передан course_ids — он полностью заменяет текущий список курсов
    группы (а не добавляется к нему).

    Ответ (200): обновлённые данные группы.

    Ошибки:
        404 — группа или один из course_ids не найден;
        409 — название уже занято другой группой.
    """
    group = _get_group_or_404(group_id, db)

    if data.name is not None:
        _ensure_unique_name(data.name, db, exclude_id=group.id)
        group.name = data.name

    if data.course_ids is not None:
        group.courses = _get_courses_or_404(data.course_ids, db)

    db.commit()
    db.refresh(group)
    return _to_out(group)


@router.delete(
    "/{group_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Удалить группу",
)
def delete_group(group_id: int, db: Session = Depends(get_db)):
    """
    Удаляет группу, если в ней нет студентов.

    Связи с курсами (course_groups) удаляются автоматически вместе с группой.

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
