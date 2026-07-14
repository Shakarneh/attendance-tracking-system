"""
Роутер управления расписанием (CRUD + проверка конфликтов + авто-занятия).

Эндпоинты (доступны только администратору):
  - POST   /api/schedule        — создать запись расписания;
  - GET    /api/schedule        — список расписания с фильтрами;
  - GET    /api/schedule/{id}   — одна запись по ID;
  - PUT    /api/schedule/{id}   — редактировать запись (с повторной проверкой);
  - DELETE /api/schedule/{id}   — удалить запись (и связанное занятие).

Проверка конфликтов при создании/редактировании:
  - преподаватель не может вести два занятия в пересекающееся время;
  - у группы не может быть двух занятий в пересекающееся время.

Авто-занятия (Lesson):
  - при создании записи расписания создаётся связанное занятие;
  - при редактировании даты — у занятия обновляется дата;
  - при удалении записи — занятие удаляется (каскад в модели).
"""

from datetime import date as date_type, time as time_type

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from database import get_db
from models import Schedule, Course, Group, Teacher, Lesson, STATUS_PLANNED
from schemas import ScheduleCreate, ScheduleUpdate, ScheduleOut
from middleware.auth import require_admin

# Все эндпоинты этого роутера требуют прав администратора.
router = APIRouter(
    prefix="/api/schedule",
    tags=["Расписание"],
    dependencies=[Depends(require_admin)],
)


def _get_schedule_or_404(schedule_id: int, db: Session) -> Schedule:
    """Находит запись расписания по ID или возбуждает 404."""
    item = db.query(Schedule).filter(Schedule.id == schedule_id).first()
    if item is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Запись расписания не найдена",
        )
    return item


def _validate_refs(course_id: int, group_id: int, teacher_id: int, db: Session) -> None:
    """
    Проверяет существование курса, группы и преподавателя, а также то,
    что группа и преподаватель привязаны к указанному курсу (связь
    многие-ко-многим — см. models/associations.py).

    Ошибки:
        404 — курс, группа или преподаватель не найдены;
        422 — группа не привязана к курсу, либо преподаватель не привязан к курсу.
    """
    course = db.query(Course).filter(Course.id == course_id).first()
    if course is None:
        raise HTTPException(status_code=404, detail="Курс не найден")

    group = db.query(Group).filter(Group.id == group_id).first()
    if group is None:
        raise HTTPException(status_code=404, detail="Группа не найдена")

    teacher = db.query(Teacher).filter(Teacher.id == teacher_id).first()
    if teacher is None:
        raise HTTPException(status_code=404, detail="Преподаватель не найден")

    # Группа должна быть привязана к этому курсу (многие-ко-многим).
    if group.id not in {g.id for g in course.groups}:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Группа не привязана к указанному курсу. Сначала привяжите её "
                   "на странице курса или через POST /api/courses/{id}/groups/{group_id}",
        )

    # Преподаватель должен быть закреплён за этим курсом (многие-ко-многим).
    if teacher.id not in {t.id for t in course.teachers}:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Преподаватель не закреплён за указанным курсом. Сначала закрепите его "
                   "на странице курса или через POST /api/courses/{id}/teachers/{teacher_id}",
        )


def _check_conflicts(
    teacher_id: int,
    group_id: int,
    on_date: date_type,
    start_time: time_type,
    end_time: time_type,
    db: Session,
    exclude_id: int | None = None,
) -> None:
    """
    Проверяет, что новое занятие не пересекается по времени с существующими.

    Два занятия конфликтуют, если они в один день и их интервалы времени
    пересекаются: existing.start < new.end И existing.end > new.start.

    Проверяется отдельно занятость преподавателя и занятость группы.
    Параметр exclude_id исключает саму редактируемую запись из проверки.

    Возбуждает 409 при обнаружении конфликта.
    """
    # Базовое условие пересечения интервалов в один и тот же день.
    overlap = (
        db.query(Schedule)
        .filter(
            Schedule.date == on_date,
            Schedule.start_time < end_time,
            Schedule.end_time > start_time,
        )
    )
    if exclude_id is not None:
        overlap = overlap.filter(Schedule.id != exclude_id)

    # Конфликт по преподавателю.
    if overlap.filter(Schedule.teacher_id == teacher_id).first() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Преподаватель уже занят в это время",
        )

    # Конфликт по группе.
    if overlap.filter(Schedule.group_id == group_id).first() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="У группы уже есть занятие в это время",
        )


@router.post(
    "",
    response_model=ScheduleOut,
    status_code=status.HTTP_201_CREATED,
    summary="Создать запись расписания",
)
def create_schedule(data: ScheduleCreate, db: Session = Depends(get_db)):
    """
    Создаёт запись расписания и связанное с ней занятие (Lesson).

    Тело запроса:
        {"course_id": 1, "group_id": 1, "teacher_id": 1,
         "date": "2026-06-15", "start_time": "09:00", "end_time": "10:30",
         "classroom": "А-101"}

    Ответ (201): данные созданной записи.

    Ошибки:
        404 — курс / группа / преподаватель не найдены;
        409 — конфликт: преподаватель или группа уже заняты в это время;
        422 — группа не из этого курса или время окончания не позже начала.
    """
    _validate_refs(data.course_id, data.group_id, data.teacher_id, db)
    _check_conflicts(data.teacher_id, data.group_id, data.date, data.start_time, data.end_time, db)

    item = Schedule(
        course_id=data.course_id,
        group_id=data.group_id,
        teacher_id=data.teacher_id,
        date=data.date,
        start_time=data.start_time,
        end_time=data.end_time,
        classroom=data.classroom,
    )
    db.add(item)
    db.flush()  # получаем item.id до commit, чтобы привязать занятие

    # Авто-создание занятия по записи расписания.
    lesson = Lesson(schedule_id=item.id, date=item.date, status=STATUS_PLANNED)
    db.add(lesson)

    db.commit()
    db.refresh(item)
    return item


@router.get(
    "",
    response_model=list[ScheduleOut],
    summary="Список расписания (с фильтрами)",
)
def list_schedule(
    course_id: int | None = Query(None, description="Фильтр по курсу"),
    group_id: int | None = Query(None, description="Фильтр по группе"),
    teacher_id: int | None = Query(None, description="Фильтр по преподавателю"),
    date_from: date_type | None = Query(None, description="Дата с (включительно)"),
    date_to: date_type | None = Query(None, description="Дата по (включительно)"),
    db: Session = Depends(get_db),
):
    """
    Возвращает список записей расписания с необязательными фильтрами.

    Параметры запроса (все необязательны, комбинируются):
        course_id, group_id, teacher_id — фильтры по сущностям;
        date_from, date_to             — диапазон дат (включительно).

    Ответ (200): массив записей расписания, отсортированный по дате и времени.
    """
    query = db.query(Schedule)
    if course_id is not None:
        query = query.filter(Schedule.course_id == course_id)
    if group_id is not None:
        query = query.filter(Schedule.group_id == group_id)
    if teacher_id is not None:
        query = query.filter(Schedule.teacher_id == teacher_id)
    if date_from is not None:
        query = query.filter(Schedule.date >= date_from)
    if date_to is not None:
        query = query.filter(Schedule.date <= date_to)
    return query.order_by(Schedule.date, Schedule.start_time).all()


@router.get(
    "/{schedule_id}",
    response_model=ScheduleOut,
    summary="Запись расписания по ID",
)
def get_schedule(schedule_id: int, db: Session = Depends(get_db)):
    """
    Возвращает одну запись расписания по её ID.

    Ответ (200): данные записи.
    Ошибки: 404 — запись не найдена.
    """
    return _get_schedule_or_404(schedule_id, db)


@router.put(
    "/{schedule_id}",
    response_model=ScheduleOut,
    summary="Редактировать запись расписания",
)
def update_schedule(
    schedule_id: int,
    data: ScheduleUpdate,
    db: Session = Depends(get_db),
):
    """
    Редактирует запись расписания с повторной проверкой конфликтов.

    Если меняется дата — у связанного занятия обновляется дата.

    Ответ (200): обновлённые данные записи.

    Ошибки:
        404 — запись / курс / группа / преподаватель не найдены;
        409 — конфликт по времени с другой записью;
        422 — группа не из курса или время окончания не позже начала.
    """
    item = _get_schedule_or_404(schedule_id, db)

    # Вычисляем итоговые значения полей (новые, если переданы, иначе текущие).
    course_id = data.course_id if data.course_id is not None else item.course_id
    group_id = data.group_id if data.group_id is not None else item.group_id
    teacher_id = data.teacher_id if data.teacher_id is not None else item.teacher_id
    new_date = data.date if data.date is not None else item.date
    start_time = data.start_time if data.start_time is not None else item.start_time
    end_time = data.end_time if data.end_time is not None else item.end_time

    # Время окончания должно быть позже времени начала.
    if end_time <= start_time:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Время окончания должно быть позже времени начала",
        )

    _validate_refs(course_id, group_id, teacher_id, db)
    _check_conflicts(teacher_id, group_id, new_date, start_time, end_time, db, exclude_id=item.id)

    # Применяем изменения.
    item.course_id = course_id
    item.group_id = group_id
    item.teacher_id = teacher_id
    item.date = new_date
    item.start_time = start_time
    item.end_time = end_time
    if data.classroom is not None:
        item.classroom = data.classroom

    # Синхронизируем дату связанного занятия.
    if item.lesson is not None:
        item.lesson.date = new_date

    db.commit()
    db.refresh(item)
    return item


@router.delete(
    "/{schedule_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Удалить запись расписания",
)
def delete_schedule(schedule_id: int, db: Session = Depends(get_db)):
    """
    Удаляет запись расписания вместе со связанным занятием.

    Примечание: учёт посещаемости — часть другого разработчика (Рома).
    Когда появится таблица посещаемости, здесь нужно добавить проверку,
    что по занятию ещё не отмечена посещаемость.

    Ответ (204): запись удалена (тело ответа пустое).
    Ошибки: 404 — запись не найдена.
    """
    item = _get_schedule_or_404(schedule_id, db)
    # Связанное занятие удаляется каскадно (настроено в модели Schedule).
    db.delete(item)
    db.commit()
    # При статусе 204 тело ответа не возвращается.
