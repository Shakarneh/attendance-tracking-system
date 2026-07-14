"""
Роутер отчётов.

Эндпоинты (доступны только администратору):
  - GET /api/reports/summary         — сводный отчёт по посещаемости (JSON).
  - GET /api/reports/summary/export  — тот же отчёт, экспорт в CSV (UTF-8 с BOM).
  - GET /api/reports/exam            — итоговый отчёт для зачёта (JSON).
  - GET /api/reports/exam/export     — тот же отчёт, экспорт в Excel (.xlsx)
    с цветовой индикацией и жирными заголовками.

Оба отчёта строятся на основе реальных отметок посещаемости
(AttendanceRecord), которые проставляет преподаватель через
POST /api/lessons/{id}/attendance. Учитываются только занятия со статусом
"проведено" — то есть те, для которых посещаемость уже была сохранена.
"""

import csv
import io
from datetime import date as date_type, datetime as datetime_type

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from sqlalchemy.orm import Session

from database import get_db
from models import AttendanceRecord, Course, Group, Lesson, Schedule, Student, Teacher, STATUS_DONE, course_groups
from schemas import ExamReportRow, SummaryReportRow
from middleware.auth import require_admin

router = APIRouter(prefix="/api/reports", tags=["Отчеты"], dependencies=[Depends(require_admin)])

HEADER_FILL = PatternFill(start_color="4F46E5", end_color="4F46E5", fill_type="solid")
HEADER_FONT = Font(color="FFFFFF", bold=True)
THIN_BORDER = Border(*(Side(style="thin", color="D1D5DB"),) * 4)
CENTER = Alignment(horizontal="center", vertical="center", wrap_text=True)

GREEN_FILL = PatternFill(start_color="C6EFCE", end_color="C6EFCE", fill_type="solid")
YELLOW_FILL = PatternFill(start_color="FFEB9C", end_color="FFEB9C", fill_type="solid")
RED_FILL = PatternFill(start_color="FFC7CE", end_color="FFC7CE", fill_type="solid")


def _status_color(percent: float) -> str:
    """green (>=80%) / yellow (70-79%) / red (<70%)."""
    if percent >= 80:
        return "green"
    if percent >= 70:
        return "yellow"
    return "red"


def _fill_for_color(color: str) -> PatternFill:
    return {"green": GREEN_FILL, "yellow": YELLOW_FILL, "red": RED_FILL}[color]


def _validate_filters(db: Session, course_id: int, group_id: int | None, teacher_id: int | None) -> None:
    if db.query(Course).filter(Course.id == course_id).first() is None:
        raise HTTPException(status_code=404, detail="Курс не найден")
    if group_id is not None and db.query(Group).filter(Group.id == group_id).first() is None:
        raise HTTPException(status_code=404, detail="Группа не найдена")
    if teacher_id is not None and db.query(Teacher).filter(Teacher.id == teacher_id).first() is None:
        raise HTTPException(status_code=404, detail="Преподаватель не найден")


def _collect_summary_rows(
    db: Session,
    course_id: int,
    group_id: int | None,
    teacher_id: int | None,
    date_from: date_type | None,
    date_to: date_type | None,
) -> list[SummaryReportRow]:
    """
    Считает сводную посещаемость по студентам курса. Учитываются только
    проведённые занятия (status="проведено") в рамках фильтров.
    """
    lessons_q = (
        db.query(Schedule)
        .join(Schedule.lesson)
        .filter(Schedule.course_id == course_id, Lesson.status == STATUS_DONE)
    )
    if group_id is not None:
        lessons_q = lessons_q.filter(Schedule.group_id == group_id)
    if teacher_id is not None:
        lessons_q = lessons_q.filter(Schedule.teacher_id == teacher_id)
    if date_from is not None:
        lessons_q = lessons_q.filter(Schedule.date >= date_from)
    if date_to is not None:
        lessons_q = lessons_q.filter(Schedule.date <= date_to)
    schedules = lessons_q.all()

    lessons_by_group: dict[int, list[int]] = {}
    for sch in schedules:
        lessons_by_group.setdefault(sch.group_id, []).append(sch.lesson.id)

    students_q = (
        db.query(Student)
        .join(Group, Student.group_id == Group.id)
        .join(course_groups, course_groups.c.group_id == Group.id)
        .filter(course_groups.c.course_id == course_id)
    )
    if group_id is not None:
        students_q = students_q.filter(Student.group_id == group_id)
    students = students_q.order_by(Group.name, Student.full_name).all()

    rows: list[SummaryReportRow] = []
    for student in students:
        lesson_ids = lessons_by_group.get(student.group_id, [])
        total_lessons = len(lesson_ids)
        present_count = 0
        absent_count = 0
        if lesson_ids:
            records = (
                db.query(AttendanceRecord)
                .filter(AttendanceRecord.lesson_id.in_(lesson_ids), AttendanceRecord.student_id == student.id)
                .all()
            )
            present_count = sum(1 for r in records if r.present)
            absent_count = sum(1 for r in records if not r.present)
        percent = round(present_count / total_lessons * 100, 1) if total_lessons else 0.0
        rows.append(
            SummaryReportRow(
                student_id=student.id,
                full_name=student.full_name,
                group_name=student.group.name if student.group else "-",
                present_count=present_count,
                absent_count=absent_count,
                total_lessons=total_lessons,
                percent=percent,
                status_color=_status_color(percent),
            )
        )
    return rows


def _collect_exam_rows(db: Session, course_id: int, threshold: float) -> list[ExamReportRow]:
    """Итоговый отчёт для зачёта: список всех студентов курса и допуск по порогу."""
    summary = _collect_summary_rows(db, course_id, None, None, None, None)
    rows = []
    for r in summary:
        allowed = r.percent >= threshold
        reason = None if allowed else f"Посещаемость {r.percent}% ниже порога {threshold}%"
        rows.append(
            ExamReportRow(
                student_id=r.student_id,
                full_name=r.full_name,
                group_name=r.group_name,
                present_count=r.present_count,
                total_lessons=r.total_lessons,
                percent=r.percent,
                allowed=allowed,
                reason=reason,
            )
        )
    return rows


# ---------------------------------------------------------------------------
# 5. Сводный отчёт по посещаемости
# ---------------------------------------------------------------------------

@router.get("/summary", response_model=list[SummaryReportRow], summary="Сводный отчёт по посещаемости")
def summary_report(
    course_id: int = Query(..., gt=0, description="Курс (обязательно)"),
    group_id: int | None = Query(None, gt=0),
    teacher_id: int | None = Query(None, gt=0),
    date_from: date_type | None = Query(None),
    date_to: date_type | None = Query(None),
    db: Session = Depends(get_db),
):
    _validate_filters(db, course_id, group_id, teacher_id)
    return _collect_summary_rows(db, course_id, group_id, teacher_id, date_from, date_to)


@router.get("/summary/export", summary="Экспорт сводного отчёта в CSV")
def summary_report_export(
    course_id: int = Query(..., gt=0, description="Курс (обязательно)"),
    group_id: int | None = Query(None, gt=0),
    teacher_id: int | None = Query(None, gt=0),
    date_from: date_type | None = Query(None),
    date_to: date_type | None = Query(None),
    db: Session = Depends(get_db),
):
    """Экспорт сводного отчёта: CSV, разделитель — запятая, кодировка UTF-8 с BOM."""
    _validate_filters(db, course_id, group_id, teacher_id)
    rows = _collect_summary_rows(db, course_id, group_id, teacher_id, date_from, date_to)

    buffer = io.StringIO()
    buffer.write("\ufeff")  # BOM, чтобы Excel корректно определил UTF-8
    writer = csv.writer(buffer, delimiter=",")
    writer.writerow(["ФИО", "Группа", "Присутствий", "Пропусков", "Всего занятий", "Процент посещаемости", "Статус"])
    for r in rows:
        writer.writerow([
            r.full_name, r.group_name, r.present_count, r.absent_count,
            r.total_lessons, f"{r.percent}%", r.status_color,
        ])

    data = buffer.getvalue().encode("utf-8")
    return StreamingResponse(
        io.BytesIO(data),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="summary_report.csv"'},
    )


# ---------------------------------------------------------------------------
# 6. Итоговый отчёт для зачёта
# ---------------------------------------------------------------------------

@router.get("/exam", response_model=list[ExamReportRow], summary="Итоговый отчёт для зачёта")
def exam_report(
    course_id: int = Query(..., gt=0, description="Курс (обязательно)"),
    threshold: float = Query(70, ge=0, le=100, description="Порог посещаемости, % (по умолчанию 70)"),
    db: Session = Depends(get_db),
):
    _validate_filters(db, course_id, None, None)
    return _collect_exam_rows(db, course_id, threshold)


@router.get("/exam/export", summary="Экспорт итогового отчёта для зачёта в Excel")
def exam_report_export(
    course_id: int = Query(..., gt=0, description="Курс (обязательно)"),
    threshold: float = Query(70, ge=0, le=100, description="Порог посещаемости, % (по умолчанию 70)"),
    db: Session = Depends(get_db),
):
    """Экспорт итогового отчёта для зачёта: .xlsx с цветовой индикацией и жирными заголовками."""
    _validate_filters(db, course_id, None, None)
    rows = _collect_exam_rows(db, course_id, threshold)
    course = db.query(Course).filter(Course.id == course_id).first()

    wb = Workbook()
    ws = wb.active
    ws.title = "Допуск к зачёту"
    ws.append([f"Итоговый отчёт для зачёта — {course.name if course else ''} (порог {threshold}%)"])
    ws.merge_cells("A1:F1")
    ws["A1"].font = Font(bold=True, size=13)
    ws.append([])

    headers = ["ФИО", "Группа", "Посещений", "Всего занятий", "% посещаемости", "Допуск", "Причина недопуска"]
    ws.append(headers)
    header_row = ws.max_row
    for col in range(1, len(headers) + 1):
        cell = ws.cell(row=header_row, column=col)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = CENTER
        cell.border = THIN_BORDER

    for r in rows:
        ws.append([
            r.full_name, r.group_name, r.present_count, r.total_lessons,
            f"{r.percent}%", "Да" if r.allowed else "Нет", r.reason or "-",
        ])
        row_idx = ws.max_row
        color = _status_color(r.percent)
        for col in range(1, len(headers) + 1):
            cell = ws.cell(row=row_idx, column=col)
            cell.border = THIN_BORDER
            cell.fill = _fill_for_color(color)

    if not rows:
        ws.append(["Нет студентов, подходящих под выбранные фильтры"])
        ws.merge_cells(start_row=ws.max_row, start_column=1, end_row=ws.max_row, end_column=len(headers))

    ws.freeze_panes = f"A{header_row + 1}"
    for i, width in enumerate([30, 16, 14, 16, 16, 10, 34], start=1):
        ws.column_dimensions[get_column_letter(i)].width = width

    buffer = io.BytesIO()
    wb.save(buffer)
    buffer.seek(0)

    return StreamingResponse(
        buffer,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="exam_report.xlsx"'},
    )


# ---------------------------------------------------------------------------
# Универсальный Excel-экспорт (как в предыдущей версии): курс необязателен,
# фильтры курс/группа/преподаватель/месяц, два листа — "Студенты" и "Занятия".
# ---------------------------------------------------------------------------

def _parse_month(month: str | None) -> tuple[date_type, date_type] | None:
    """Разбирает параметр month="YYYY-MM" в диапазон дат [начало, конец)."""
    if not month:
        return None
    try:
        year, mon = (int(part) for part in month.split("-"))
        start = date_type(year, mon, 1)
    except (ValueError, TypeError):
        raise HTTPException(status_code=422, detail="Некорректный формат периода, ожидается YYYY-MM")
    end = date_type(year + 1, 1, 1) if mon == 12 else date_type(year, mon + 1, 1)
    return start, end


@router.get("/export", summary="Экспорт отчёта по посещаемости в Excel (курс необязателен)")
def export_report(
    course_id: int | None = Query(None, gt=0, description="Фильтр по курсу"),
    group_id: int | None = Query(None, gt=0, description="Фильтр по группе"),
    teacher_id: int | None = Query(None, gt=0, description="Фильтр по преподавателю"),
    month: str | None = Query(None, description="Период YYYY-MM, например 2026-07"),
    db: Session = Depends(get_db),
):
    """
    Формирует .xlsx с двумя листами:

    1. "Студенты" — ФИО, группа, курс, присутствий/пропусков/% (по реальным
       отметкам AttendanceRecord среди проведённых занятий в рамках фильтров).
    2. "Занятия" — список занятий по фильтрам (курс/группа/преподаватель/
       период) с датой, временем, аудиторией, темой и статусом.
    """
    if course_id is not None and db.query(Course).filter(Course.id == course_id).first() is None:
        raise HTTPException(status_code=404, detail="Курс не найден")
    if group_id is not None and db.query(Group).filter(Group.id == group_id).first() is None:
        raise HTTPException(status_code=404, detail="Группа не найдена")
    if teacher_id is not None and db.query(Teacher).filter(Teacher.id == teacher_id).first() is None:
        raise HTTPException(status_code=404, detail="Преподаватель не найден")

    period = _parse_month(month)

    lessons_q = db.query(Schedule).join(Schedule.lesson)
    if course_id is not None:
        lessons_q = lessons_q.filter(Schedule.course_id == course_id)
    if group_id is not None:
        lessons_q = lessons_q.filter(Schedule.group_id == group_id)
    if teacher_id is not None:
        lessons_q = lessons_q.filter(Schedule.teacher_id == teacher_id)
    if period is not None:
        start, end = period
        lessons_q = lessons_q.filter(Schedule.date >= start, Schedule.date < end)
    schedules = lessons_q.order_by(Schedule.date, Schedule.start_time).all()

    # Только проведённые занятия учитываются в посещаемости студентов.
    done_lesson_ids_by_group: dict[int, list[int]] = {}
    for sch in schedules:
        if sch.lesson.status == STATUS_DONE:
            done_lesson_ids_by_group.setdefault(sch.group_id, []).append(sch.lesson.id)

    students_q = db.query(Student).join(Group)
    if group_id is not None:
        students_q = students_q.filter(Student.group_id == group_id)
    if course_id is not None:
        students_q = students_q.join(course_groups, course_groups.c.group_id == Group.id).filter(
            course_groups.c.course_id == course_id
        )
    students = students_q.order_by(Group.name, Student.full_name).all()

    wb = Workbook()

    # ===== Лист 1: Студенты =====
    ws1 = wb.active
    ws1.title = "Студенты"
    ws1.append(["Отчёт по посещаемости — сформирован " + datetime_type.now().strftime("%d.%m.%Y %H:%M")])
    ws1.merge_cells("A1:G1")
    ws1["A1"].font = Font(bold=True, size=13)
    ws1.append([])
    headers1 = ["ФИО студента", "Группа", "Курс", "Присутствовал", "Отсутствовал", "% посещаемости", "Допуск к зачёту"]
    ws1.append(headers1)
    header_row1 = ws1.max_row
    for col in range(1, len(headers1) + 1):
        cell = ws1.cell(row=header_row1, column=col)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = CENTER
        cell.border = THIN_BORDER

    for student in students:
        group = student.group
        if course_id is not None:
            course_display = next((c.name for c in group.courses if c.id == course_id), "-") if group else "-"
        else:
            course_display = ", ".join(c.name for c in group.courses) if group else "-"
        lesson_ids = done_lesson_ids_by_group.get(student.group_id, [])
        present_count = 0
        absent_count = 0
        if lesson_ids:
            records = (
                db.query(AttendanceRecord)
                .filter(AttendanceRecord.lesson_id.in_(lesson_ids), AttendanceRecord.student_id == student.id)
                .all()
            )
            present_count = sum(1 for r in records if r.present)
            absent_count = sum(1 for r in records if not r.present)
        marked_total = present_count + absent_count
        percent = round(present_count / marked_total * 100, 1) if marked_total else None
        allowed = "Допущен" if (percent is not None and percent >= 70) else ("Не допущен" if percent is not None else "-")
        row = [
            student.full_name,
            group.name if group else "-",
            course_display,
            present_count,
            absent_count,
            f"{percent}%" if percent is not None else "нет отметок",
            allowed,
        ]
        ws1.append(row)
        for col in range(1, len(headers1) + 1):
            ws1.cell(row=ws1.max_row, column=col).border = THIN_BORDER

    if not students:
        ws1.append(["Нет студентов, подходящих под выбранные фильтры"])
        ws1.merge_cells(start_row=ws1.max_row, start_column=1, end_row=ws1.max_row, end_column=len(headers1))

    ws1.freeze_panes = f"A{header_row1 + 1}"
    for i, width in enumerate([30, 16, 28, 16, 16, 16, 16], start=1):
        ws1.column_dimensions[get_column_letter(i)].width = width

    # ===== Лист 2: Занятия =====
    ws2 = wb.create_sheet("Занятия")
    headers2 = ["Дата", "Начало", "Окончание", "Курс", "Группа", "Преподаватель", "Аудитория", "Тема", "Статус"]
    ws2.append(headers2)
    for col in range(1, len(headers2) + 1):
        cell = ws2.cell(row=1, column=col)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = CENTER
        cell.border = THIN_BORDER

    for sch in schedules:
        lesson = sch.lesson
        ws2.append([
            sch.date.strftime("%d.%m.%Y"),
            sch.start_time.strftime("%H:%M"),
            sch.end_time.strftime("%H:%M"),
            sch.course.name if sch.course else "-",
            sch.group.name if sch.group else "-",
            sch.teacher.full_name if sch.teacher else "-",
            sch.classroom or "-",
            (lesson.topic if lesson and lesson.topic else "-"),
            (lesson.status if lesson else "-"),
        ])
        for col in range(1, len(headers2) + 1):
            ws2.cell(row=ws2.max_row, column=col).border = THIN_BORDER

    if not schedules:
        ws2.append(["Нет занятий, подходящих под выбранные фильтры"])
        ws2.merge_cells(start_row=ws2.max_row, start_column=1, end_row=ws2.max_row, end_column=len(headers2))

    ws2.freeze_panes = "A2"
    for i, width in enumerate([12, 9, 10, 26, 14, 26, 12, 30, 16], start=1):
        ws2.column_dimensions[get_column_letter(i)].width = width

    buffer = io.BytesIO()
    wb.save(buffer)
    buffer.seek(0)

    filename = "attendance_report"
    if month:
        filename += f"_{month}"
    filename += ".xlsx"

    return StreamingResponse(
        buffer,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
