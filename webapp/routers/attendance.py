"""勤怠記録と打刻。給与確定済みの月は編集できない。"""
from __future__ import annotations

from datetime import date, datetime

from fastapi import APIRouter, Depends, Form, HTTPException

from models.break_record import BreakRecord
from models.user import User
from models.work_record import WorkRecord
from services.storage import PayrollRepository
from webapp.deps import (get_repo, normalize_input, parse_year_month, require_employee, require_user,
                         target_employee_id)
from webapp.serializers import work_record_to_dict

router = APIRouter(prefix="/attendance", tags=["attendance"])

CLOCK_ORDER: dict[str | None, set[str]] = {
    None: {"clock_in"},
    "clock_in": {"break_start", "clock_out"},
    "break_start": {"break_end"},
    "break_end": {"break_start", "clock_out"},
    "clock_out": set(),
}


def ensure_month_open(repo: PayrollRepository, employee_id: str, work_date: date) -> None:
    result = repo.payroll_result(employee_id, work_date.strftime("%Y-%m"))
    if result is not None and result.finalized:
        raise HTTPException(status_code=409, detail="この月の給与は確定済みのため、勤怠を変更できません。")


def _minute_of(value: str) -> int:
    moment = datetime.fromisoformat(value)
    return moment.hour * 60 + moment.minute


@router.get("/today/events")
def attendance_today_events(user: User = Depends(require_employee), repo: PayrollRepository = Depends(get_repo)):
    today = date.today()
    return {"date": today.isoformat(), "employee_id": user.employee_id,
            "events": repo.attendance_events(user.employee_id, today)}  # type: ignore[arg-type]


@router.get("/{year_month}")
def get_attendance(year_month: str, employee_id: str | None = None,
                   user: User = Depends(require_user), repo: PayrollRepository = Depends(get_repo)):
    target = target_employee_id(user, employee_id)
    return [work_record_to_dict(r) for r in repo.work_records(target, parse_year_month(year_month))]


@router.post("")
def save_attendance(
    work_date: str = Form(...),
    start_minute: int = Form(...),
    end_minute: int = Form(...),
    break_minutes: int = Form(0),
    is_holiday: int = Form(0),
    employee_id: str = Form(""),
    record_id: int | None = Form(None),
    user: User = Depends(require_user),
    repo: PayrollRepository = Depends(get_repo),
):
    target = target_employee_id(user, employee_id)
    try:
        parsed_date = date.fromisoformat(normalize_input(work_date))
    except ValueError as error:
        raise HTTPException(status_code=400, detail="work_date must be YYYY-MM-DD") from error
    if not 0 <= start_minute < 1440:
        raise HTTPException(status_code=400, detail="invalid start_minute")
    if not 0 <= end_minute < 1440:
        raise HTTPException(status_code=400, detail="invalid end_minute")
    if break_minutes < 0:
        raise HTTPException(status_code=400, detail="invalid break_minutes")
    ensure_month_open(repo, target, parsed_date)
    record = WorkRecord(
        employee_id=target,
        work_date=parsed_date,
        start_minute=start_minute,
        end_minute=end_minute,
        is_holiday=bool(is_holiday),
        break_total_minutes=break_minutes,
        record_id=record_id,
    )
    if record.actual_break_minutes > record.span_minutes:
        raise HTTPException(status_code=400, detail="break time exceeds work span")
    return {"ok": True, "record_id": repo.save_work_record(record).record_id}


@router.post("/delete")
def delete_attendance(record_id: int = Form(...), employee_id: str = Form(""),
                      user: User = Depends(require_user), repo: PayrollRepository = Depends(get_repo)):
    target = target_employee_id(user, employee_id)
    record = next((r for r in repo.work_records(target, "") if r.record_id == record_id), None)
    if record is not None:
        ensure_month_open(repo, target, record.work_date)
    repo.delete_work_record(target, record_id)
    return {"ok": True}


@router.post("/clock")
def attendance_clock(event_type: str = Form(...), user: User = Depends(require_employee),
                     repo: PayrollRepository = Depends(get_repo)):
    employee_id: str = user.employee_id  # type: ignore[assignment]
    if event_type not in CLOCK_ORDER or event_type is None:
        raise HTTPException(status_code=400, detail="invalid event_type")
    today = date.today()
    ensure_month_open(repo, employee_id, today)
    events = repo.attendance_events(employee_id, today)
    last = str(events[-1]["event_type"]) if events else None
    if event_type not in CLOCK_ORDER[last]:
        raise HTTPException(status_code=409, detail="invalid attendance event order")

    event_id = repo.save_attendance_event(employee_id=employee_id, event_type=event_type, method="web")
    record_id = None
    if event_type == "clock_out":
        events = repo.attendance_events(employee_id, today)
        clock_in = next(e for e in events if e["event_type"] == "clock_in")
        breaks: list[BreakRecord] = []
        break_start: int | None = None
        for event in events:
            minute = _minute_of(str(event["event_at"]))
            if event["event_type"] == "break_start":
                break_start = minute
            elif event["event_type"] == "break_end" and break_start is not None:
                breaks.append(BreakRecord(start_minute=break_start, end_minute=minute))
                break_start = None
        existing = next((r for r in repo.work_records(employee_id, today.strftime("%Y-%m"))
                         if r.work_date == today), None)
        record = WorkRecord(
            employee_id=employee_id,
            work_date=today,
            start_minute=_minute_of(str(clock_in["event_at"])),
            end_minute=_minute_of(str(events[-1]["event_at"])),
            breaks=breaks,
            break_total_minutes=sum(b.minutes for b in breaks),
            record_id=existing.record_id if existing else None,
        )
        record_id = repo.save_work_record(record).record_id
    return {"ok": True, "event_id": event_id, "event_type": event_type, "record_id": record_id}
