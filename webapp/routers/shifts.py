"""シフト（勤務予定）。"""
from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Form, HTTPException

from models.shifts import Shift
from models.user import User
from services.storage import PayrollRepository
from webapp.deps import get_repo, parse_year_month, require_admin, require_user, target_employee_id

router = APIRouter(prefix="/shifts", tags=["shifts"])


@router.get("/{year_month}")
def get_shifts(year_month: str, employee_id: str | None = None,
               user: User = Depends(require_user), repo: PayrollRepository = Depends(get_repo)):
    """社員は自分のシフトのみ。管理者は employee_id の指定が必須。"""
    target = target_employee_id(user, employee_id)
    return [
        {
            "shift_id": s.shift_id,
            "employee_id": s.employee_id,
            "shift_date": s.shift_date.isoformat(),
            "start_minute": s.start_minute,
            "end_minute": s.end_minute,
            "break_minutes": s.break_minutes,
            "note": s.note,
            "confirmed": s.confirmed,
        }
        for s in repo.shifts(target, parse_year_month(year_month))
    ]


@router.post("")
def upsert_shift(
    employee_id: str = Form(...),
    shift_date: str = Form(...),
    start_minute: int = Form(...),
    end_minute: int = Form(...),
    break_minutes: int = Form(0),
    note: str = Form(""),
    confirmed: int = Form(0),
    shift_id: int | None = Form(None),
    _: User = Depends(require_admin),
    repo: PayrollRepository = Depends(get_repo),
):
    if not (0 <= start_minute < 1440 and 0 <= end_minute < 1440) or break_minutes < 0:
        raise HTTPException(status_code=400, detail="invalid time")
    try:
        parsed = date.fromisoformat(shift_date)
    except ValueError as error:
        raise HTTPException(status_code=400, detail="shift_date must be YYYY-MM-DD") from error
    shift = Shift(
        employee_id=employee_id,
        shift_date=parsed,
        start_minute=start_minute,
        end_minute=end_minute,
        break_minutes=break_minutes,
        note=note,
        confirmed=bool(confirmed),
        shift_id=shift_id,
    )
    return {"ok": True, "shift_id": repo.save_shift(shift).shift_id}


@router.post("/delete")
def delete_shift(employee_id: str = Form(...), shift_id: int = Form(...),
                 _: User = Depends(require_admin), repo: PayrollRepository = Depends(get_repo)):
    repo.delete_shift(employee_id, shift_id)
    return {"ok": True}
