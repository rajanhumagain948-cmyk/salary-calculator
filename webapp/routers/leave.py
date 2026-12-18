"""有給休暇の申請・承認。"""
from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Form, HTTPException

from models.leave_request import LeaveRequest
from models.user import User
from services.leave_service import leave_summary
from services.storage import PayrollRepository
from webapp.deps import get_repo, require_admin, require_employee

router = APIRouter(prefix="/leave", tags=["leave"])


def request_to_dict(r: LeaveRequest, name: str = "") -> dict:
    return {
        "request_id": r.request_id,
        "employee_id": r.employee_id,
        "employee_name": name,
        "leave_date": r.leave_date.isoformat(),
        "reason": r.reason,
        "status": r.status,
        "created_at": r.created_at.isoformat() if r.created_at else None,
    }


@router.get("/mine")
def my_leave(user: User = Depends(require_employee), repo: PayrollRepository = Depends(get_repo)):
    employee = repo.employee(user.employee_id)  # type: ignore[arg-type]
    requests = repo.leave_requests(user.employee_id)
    return {
        "summary": leave_summary(employee, requests, date.today()) if employee else None,
        "requests": [request_to_dict(r) for r in requests],
    }


@router.post("")
def request_leave(leave_date: str = Form(...), reason: str = Form(""), user: User = Depends(require_employee),
                  repo: PayrollRepository = Depends(get_repo)):
    try:
        parsed = date.fromisoformat(leave_date)
    except ValueError as error:
        raise HTTPException(status_code=400, detail="leave_date must be YYYY-MM-DD") from error
    existing = repo.leave_requests(user.employee_id)
    if any(r.leave_date == parsed and r.status != "却下" for r in existing):
        raise HTTPException(status_code=409, detail="同じ日の申請がすでにあります。")
    saved = repo.save_leave_request(LeaveRequest(user.employee_id, parsed, reason.strip()))  # type: ignore[arg-type]
    repo.audit("有給申請", saved.employee_id, parsed.isoformat())
    return {"ok": True, "request": request_to_dict(saved)}


@router.get("")
def list_leave(status: str | None = None, _: User = Depends(require_admin), repo: PayrollRepository = Depends(get_repo)):
    names = {e.employee_id: e.name for e in repo.employees()}
    requests = repo.leave_requests()
    if status:
        requests = [r for r in requests if r.status == status]
    return [request_to_dict(r, names.get(r.employee_id, "")) for r in requests]


@router.get("/summary/{employee_id}")
def employee_leave_summary(employee_id: str, _: User = Depends(require_admin),
                           repo: PayrollRepository = Depends(get_repo)):
    employee = repo.employee(employee_id)
    if employee is None:
        raise HTTPException(status_code=404, detail="employee not found")
    return leave_summary(employee, repo.leave_requests(employee_id), date.today())


@router.post("/{request_id}/status")
def update_status(request_id: int, status: str = Form(...), _: User = Depends(require_admin),
                  repo: PayrollRepository = Depends(get_repo)):
    if status not in ("承認", "却下"):
        raise HTTPException(status_code=400, detail="status must be 承認 or 却下")
    target = next((r for r in repo.leave_requests() if r.request_id == request_id), None)
    if target is None:
        raise HTTPException(status_code=404, detail="request not found")
    repo.update_leave_status(request_id, status)
    repo.audit(f"有給{status}", target.employee_id, target.leave_date.isoformat())
    return {"ok": True}
