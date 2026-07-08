"""
Роутер посещаемости.

Эндпоинты преподавателя:
  - GET  /api/teacher/lessons              — список занятий преподавателя
    (по умолчанию — на сегодня; фильтры по дате и статусу).
  - GET  /api/teacher/lessons/history      — история проведённых занятий
    (постранично, по 20 записей; фильтр по диапазону дат).
  - GET  /api/lessons/{lesson_id}/attendance — список студентов занятия
    с их текущими отметками (для отметки посещаемости).
  - POST /api/lessons/{lesson_id}/attendance — сохранить посещаемость занятия
    (тема обязательна; статус занятия переводится в "проведено").

Эндпоинты администратора:
  - PUT    /api/attendance/{record_id} — изменить отметку (с причиной, с логированием).
  - DELETE /api/attendance/{record_id} — удалить отметку (требует confirm=true).

Доступ к занятию (GET/POST .../attendance):
  - администратор — к любому занятию;
  - преподаватель — только к занятиям, которые ведёт он сам
    (Schedule.teacher_id == его профиль преподавателя).
"""

from datetime import date as date_type, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from database import get_db
from models import (
    AttendanceLog,
    AttendanceRecord,
    Course,
    Group,
    Lesson,
    Schedule,
    Student,
    Teacher,
    User,
    ROLE_ADMIN,
    STATUS_CANCELLED,
    STATUS_DONE,
)
from schemas import (
    AttendanceEditRequest,
    AttendanceMarkRequest,
    AttendanceOut,
    AttendanceRecordOut,
    AttendanceStudentOut,
    LessonHistoryItem,
    LessonHistoryPage,
    LessonOut,
)
from middleware.auth import get_current_user, require_admin

router = APIRouter(tags=["Посещаемость"])


# ---------------------------------------------------------------------------
# Общие помощники
# ---------------------------------------------------------------------------

def _get_lesson_or_404(lesson_id: int, db: Session) -> Lesson:
    """Находит занятие по ID или возбуждает 404."""
    lesson = db.query(Lesson).filter(Lesson.id == lesson_id).first()
    if lesson is None:
        raise HTTPException(status_code=404, detail="Занятие не найдено")
    return lesson


def _get_teacher_profile(current_user: User, db: Session) -> Teacher:
    """Возвращает профиль преподавателя текущего пользователя или 403."""
    teacher = db.query(Teacher).filter(Teacher.user_id == current_user.id).first()
    if teacher is None:
        raise HTTPException(status_code=403, detail="У вас нет профиля преподавателя")
    return teacher


def _check_access(lesson: Lesson, current_user: User, db: Session) -> None:
    """
    Проверяет, что текущий пользователь может отмечать/смотреть посещаемость
    этого занятия: администратор — всегда, преподаватель — только если он
    ведёт это занятие по расписанию.
    """
    if current_user.role == ROLE_ADMIN:
        return

    schedule = lesson.schedule
    if schedule is None:
        raise HTTPException(status_code=404, detail="Занятие не привязано к расписанию")

    teacher = db.query(Teacher).filter(Teacher.user_id == current_user.id).first()
    if teacher is None or schedule.teacher_id != teacher.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Вы можете отмечать посещаемость только своих занятий",
        )


def _resolve_date_filter(date_param: str | None) -> date_type | None:
    """
    Разбирает параметр date: "today", "tomorrow" или "YYYY-MM-DD".
    Возвращает None, если фильтр по конкретной дате не задан (не должно
    происходить для /teacher/lessons — там по умолчанию всегда "today").
    """
    if date_param is None or date_param == "today":
        return date_type.today()
    if date_param == "tomorrow":
        return date_type.today() + timedelta(days=1)
    try:
        return datetime.strptime(date_param, "%Y-%m-%d").date()
    except ValueError:
        raise HTTPException(
            status_code=422,
            detail="Некорректный формат даты: используйте 'today', 'tomorrow' или YYYY-MM-DD",
        )


# ---------------------------------------------------------------------------
# 1. Список занятий преподавателя
# ---------------------------------------------------------------------------

@router.get(
    "/api/teacher/lessons",
    response_model=list[LessonOut],
    summary="Список занятий текущего преподавателя",
)
def list_teacher_lessons(
    date: str | None = Query(None, description="'today' (по умолчанию), 'tomorrow' или YYYY-MM-DD"),
    lesson_status: str | None = Query(
        None, alias="status", description="Фильтр по статусу: запланировано/проведено/отменено"
    ),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Возвращает занятия текущего преподавателя. По умолчанию — только на
    сегодня. Поддерживает фильтр по дате (today/tomorrow/конкретная дата)
    и по статусу занятия.
    """
    teacher = _get_teacher_profile(current_user, db)
    target_date = _resolve_date_filter(date)

    q = (
        db.query(Schedule)
        .join(Schedule.lesson)
        .filter(Schedule.teacher_id == teacher.id)
    )
    if target_date is not None:
        q = q.filter(Schedule.date == target_date)
    if lesson_status is not None:
        q = q.join(Lesson, Schedule.lesson).filter(Lesson.status == lesson_status)

    schedules = q.order_by(Schedule.date, Schedule.start_time).all()

    return [
        LessonOut(
            id=sch.lesson.id,
            date=sch.date,
            start_time=sch.start_time,
            end_time=sch.end_time,
            course_id=sch.course_id,
            course_name=sch.course.name if sch.course else "-",
            group_id=sch.group_id,
            group_name=sch.group.name if sch.group else "-",
            classroom=sch.classroom,
            topic=sch.lesson.topic,
            status=sch.lesson.status,
        )
        for sch in schedules
        if sch.lesson is not None
    ]


# ---------------------------------------------------------------------------
# 4. История занятий
# ---------------------------------------------------------------------------

@router.get(
    "/api/teacher/lessons/history",
    response_model=LessonHistoryPage,
    summary="История занятий преподавателя",
)
def teacher_lessons_history(
    date_from: date_type | None = Query(None, description="Начало периода (YYYY-MM-DD)"),
    date_to: date_type | None = Query(None, description="Конец периода (YYYY-MM-DD)"),
    page: int = Query(1, ge=1),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    История всех занятий преподавателя, постранично (по 20 записей),
    отсортирована от новых к старым. Для каждого занятия показывает
    дату, группу, тему и количество отмеченных присутствующих.
    """
    teacher = _get_teacher_profile(current_user, db)
    page_size = 20

    q = db.query(Schedule).join(Schedule.lesson).filter(Schedule.teacher_id == teacher.id)
    if date_from is not None:
        q = q.filter(Schedule.date >= date_from)
    if date_to is not None:
        q = q.filter(Schedule.date <= date_to)

    total = q.count()
    schedules = (
        q.order_by(Schedule.date.desc(), Schedule.start_time.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )

    items = []
    for sch in schedules:
        lesson = sch.lesson
        total_students = db.query(Student).filter(Student.group_id == sch.group_id).count()
        present_count = (
            db.query(AttendanceRecord)
            .filter(AttendanceRecord.lesson_id == lesson.id, AttendanceRecord.present.is_(True))
            .count()
        )
        items.append(
            LessonHistoryItem(
                id=lesson.id,
                date=sch.date,
                group_name=sch.group.name if sch.group else "-",
                course_name=sch.course.name if sch.course else "-",
                topic=lesson.topic,
                present_count=present_count,
                total_students=total_students,
                status=lesson.status,
            )
        )

    return LessonHistoryPage(items=items, total=total, page=page, page_size=page_size)


# ---------------------------------------------------------------------------
# 2 и 3. Отметка посещаемости занятия
# ---------------------------------------------------------------------------

@router.get(
    "/api/lessons/{lesson_id}/attendance",
    response_model=AttendanceOut,
    summary="Посещаемость занятия",
)
def get_attendance(
    lesson_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Возвращает список студентов группы этого занятия (по алфавиту) вместе
    с их текущими отметками. Если отметка ещё не сделана — present=null.
    """
    lesson = _get_lesson_or_404(lesson_id, db)
    _check_access(lesson, current_user, db)

    group = lesson.schedule.group if lesson.schedule else None
    students = (
        db.query(Student).filter(Student.group_id == group.id).order_by(Student.full_name).all()
        if group is not None
        else []
    )

    records = {
        rec.student_id: rec
        for rec in db.query(AttendanceRecord).filter(AttendanceRecord.lesson_id == lesson_id).all()
    }

    result = [
        AttendanceStudentOut(
            student_id=student.id,
            full_name=student.full_name,
            present=records[student.id].present if student.id in records else None,
            reason=records[student.id].reason if student.id in records else None,
            marked_at=records[student.id].marked_at if student.id in records else None,
        )
        for student in students
    ]
    return AttendanceOut(lesson_id=lesson_id, topic=lesson.topic, notes=lesson.notes, status=lesson.status, students=result)


@router.post(
    "/api/lessons/{lesson_id}/attendance",
    response_model=AttendanceOut,
    summary="Сохранить посещаемость занятия",
)
def save_attendance(
    lesson_id: int,
    payload: AttendanceMarkRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Сохраняет отметки посещаемости для занятия (upsert по каждому студенту),
    тему занятия и заметки преподавателя. После сохранения статус занятия
    автоматически становится "проведено", фиксируется, кто и когда сохранил.

    Ошибки:
        400 — занятие ещё не наступило (дата в будущем) или отменено;
        403 — преподаватель пытается отметить чужое занятие;
        404 — занятие или один из студентов не найден.
    """
    lesson = _get_lesson_or_404(lesson_id, db)
    _check_access(lesson, current_user, db)

    if lesson.status == STATUS_CANCELLED:
        raise HTTPException(status_code=400, detail="Нельзя отметить посещаемость отменённого занятия")
    if lesson.date > date_type.today():
        raise HTTPException(status_code=400, detail="Нельзя отметить посещаемость занятия, которое ещё не наступило")

    group = lesson.schedule.group if lesson.schedule else None
    valid_student_ids = (
        {s.id for s in db.query(Student.id).filter(Student.group_id == group.id).all()}
        if group is not None
        else set()
    )

    existing = {
        rec.student_id: rec
        for rec in db.query(AttendanceRecord).filter(AttendanceRecord.lesson_id == lesson_id).all()
    }

    for item in payload.items:
        if item.student_id not in valid_student_ids:
            raise HTTPException(
                status_code=404,
                detail=f"Студент {item.student_id} не найден в группе этого занятия",
            )
        if item.student_id in existing:
            existing[item.student_id].present = item.present
        else:
            db.add(AttendanceRecord(lesson_id=lesson_id, student_id=item.student_id, present=item.present))

    lesson.topic = payload.topic
    lesson.notes = payload.notes
    lesson.status = STATUS_DONE
    lesson.marked_by_id = current_user.id
    lesson.submitted_at = datetime.utcnow()

    db.commit()

    return get_attendance(lesson_id, db, current_user)


# ---------------------------------------------------------------------------
# 8 и 9. Редактирование и удаление отметки администратором
# ---------------------------------------------------------------------------

def _get_attendance_record_or_404(record_id: int, db: Session) -> AttendanceRecord:
    record = db.query(AttendanceRecord).filter(AttendanceRecord.id == record_id).first()
    if record is None:
        raise HTTPException(status_code=404, detail="Отметка посещаемости не найдена")
    return record


@router.put(
    "/api/attendance/{record_id}",
    response_model=AttendanceRecordOut,
    summary="Изменить отметку посещаемости (администратор)",
    dependencies=[Depends(require_admin)],
)
def edit_attendance_record(
    record_id: int,
    payload: AttendanceEditRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Изменяет отметку посещаемости конкретного студента. Каждое изменение
    логируется (кто, когда, что было и что стало, по какой причине) в
    таблице attendance_logs.
    """
    record = _get_attendance_record_or_404(record_id, db)

    db.add(
        AttendanceLog(
            attendance_record_id=record.id,
            changed_by_id=current_user.id,
            old_present=record.present,
            new_present=payload.present,
            reason=payload.reason,
        )
    )

    record.present = payload.present
    record.reason = payload.reason
    record.updated_by_id = current_user.id
    record.updated_at = datetime.utcnow()

    db.commit()
    db.refresh(record)
    return record


@router.delete(
    "/api/attendance/{record_id}",
    status_code=204,
    summary="Удалить отметку посещаемости (администратор)",
    dependencies=[Depends(require_admin)],
)
def delete_attendance_record(
    record_id: int,
    confirm: bool = Query(False, description="Подтверждение удаления — обязательно true"),
    db: Session = Depends(get_db),
):
    """
    Удаляет отметку посещаемости. Требует явного подтверждения (`confirm=true`
    в query-параметрах), чтобы исключить случайное удаление.
    """
    record = _get_attendance_record_or_404(record_id, db)
    if not confirm:
        raise HTTPException(
            status_code=400,
            detail="Для удаления передайте параметр confirm=true",
        )
    db.delete(record)
    db.commit()
