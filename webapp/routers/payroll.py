"""給与計算・確定・給与明細PDF。"""
from __future__ import annotations

import csv
from decimal import Decimal, InvalidOperation
from io import StringIO
from typing import Literal
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field

from models.allowance import Allowance
from models.deduction import OtherDeduction
from models.transportation import Transportation
from models.user import User
from services.payroll_runner import EmployeeNotFound, run_payroll
from services.payslip_service import payslip_pdf_bytes
from services.storage import PayrollRepository
from webapp.deps import get_repo, parse_year_month, require_admin, require_employee, require_user
from webapp.serializers import payroll_to_dict

router = APIRouter(tags=["payroll"])


class AllowanceIn(BaseModel):
    name: str = Field(min_length=1)
    amount: str
    taxable: bool = True


class DeductionIn(BaseModel):
    name: str = Field(min_length=1)
    amount: str


class TransportIn(BaseModel):
    method: Literal["なし", "月額固定", "日額", "実費"] = "なし"
    unit_amount: str = "0"
    attendance_days: int = 0
    taxable: bool = False


class MonthlyInputsIn(BaseModel):
    allowances: list[AllowanceIn] = []
    deductions: list[DeductionIn] = []
    transport: TransportIn = TransportIn()


def _money(value: str) -> Decimal:
    try:
        amount = Decimal(value or "0")
    except InvalidOperation as error:
        raise HTTPException(status_code=400, detail=f"金額の形式が不正です: {value}") from error
    if amount < 0:
        raise HTTPException(status_code=400, detail="金額は0円以上で入力してください。")
    return amount


def _calculate(repo: PayrollRepository, employee_id: str, year_month: str):
    try:
        return run_payroll(repo, employee_id, year_month)
    except EmployeeNotFound as error:
        raise HTTPException(status_code=404, detail="employee not found") from error
    except (ValueError, FileNotFoundError) as error:
        raise HTTPException(status_code=400, detail=str(error)) from error


def _ensure_not_finalized(repo: PayrollRepository, employee_id: str, year_month: str) -> None:
    saved = repo.payroll_result(employee_id, year_month)
    if saved is not None and saved.finalized:
        raise HTTPException(status_code=409, detail="確定済みです。修正する場合は確定を取り消してください。")


@router.get("/payroll/{year_month}")
def payroll_month(year_month: str, _: User = Depends(require_admin), repo: PayrollRepository = Depends(get_repo)):
    """全従業員の月次の状況（未計算 / 計算済 / 確定）。"""
    year_month = parse_year_month(year_month)
    saved = {r.employee_id: r for r in repo.payroll_results(year_month)}
    items = []
    for employee in repo.employees():
        result = saved.get(employee.employee_id)
        items.append({
            "employee_id": employee.employee_id,
            "name": employee.name,
            "status": "未計算" if result is None else ("確定" if result.finalized else "計算済"),
            "gross_pay": str(result.gross_pay) if result else None,
            "net_pay": str(result.net_pay) if result else None,
        })
    return items


@router.get("/payroll/{year_month}/ledger.csv")
def payroll_ledger(year_month: str, _: User = Depends(require_admin), repo: PayrollRepository = Depends(get_repo)):
    year_month = parse_year_month(year_month)
    names = {e.employee_id: e.name for e in repo.employees()}
    buffer = StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["社員番号", "氏名", "対象年月", "総支給額", "控除合計", "差引支給額", "確定状態"])
    for result in repo.payroll_results(year_month):
        writer.writerow([result.employee_id, names.get(result.employee_id, ""), year_month, result.gross_pay,
                         result.total_deductions, result.net_pay, "確定" if result.finalized else "未確定"])
    filename = quote(f"給与台帳_{year_month}.csv")
    return Response("\ufeff" + buffer.getvalue(), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f"attachment; filename*=UTF-8''{filename}"})


@router.get("/payroll/{year_month}/{employee_id}/inputs")
def get_inputs(year_month: str, employee_id: str, _: User = Depends(require_admin),
               repo: PayrollRepository = Depends(get_repo)):
    allowances, deductions, transport = repo.monthly_inputs(employee_id, parse_year_month(year_month))
    return {
        "allowances": [{"name": a.name, "amount": str(a.amount), "taxable": a.taxable} for a in allowances],
        "deductions": [{"name": d.name, "amount": str(d.amount)} for d in deductions],
        "transport": {"method": transport.method, "unit_amount": str(transport.unit_amount),
                      "attendance_days": transport.attendance_days, "taxable": transport.taxable},
    }


@router.put("/payroll/{year_month}/{employee_id}/inputs")
def save_inputs(year_month: str, employee_id: str, body: MonthlyInputsIn, _: User = Depends(require_admin),
                repo: PayrollRepository = Depends(get_repo)):
    year_month = parse_year_month(year_month)
    if repo.employee(employee_id) is None:
        raise HTTPException(status_code=404, detail="employee not found")
    _ensure_not_finalized(repo, employee_id, year_month)
    if body.transport.attendance_days < 0:
        raise HTTPException(status_code=400, detail="出勤日数は0以上で入力してください。")
    repo.save_monthly_inputs(
        employee_id,
        year_month,
        [Allowance(a.name.strip(), _money(a.amount), a.taxable) for a in body.allowances],
        [OtherDeduction(d.name.strip(), _money(d.amount)) for d in body.deductions],
        Transportation(body.transport.method, _money(body.transport.unit_amount),
                       body.transport.attendance_days, body.transport.taxable),
    )
    return {"ok": True}


@router.post("/payroll/{year_month}/{employee_id}/calculate")
def calculate(year_month: str, employee_id: str, _: User = Depends(require_admin),
              repo: PayrollRepository = Depends(get_repo)):
    """計算して「計算済」として保存する（確定前なら何度でもやり直せる）。"""
    year_month = parse_year_month(year_month)
    _ensure_not_finalized(repo, employee_id, year_month)
    result = _calculate(repo, employee_id, year_month)
    repo.save_payroll_result(result)
    return payroll_to_dict(result, repo.employee(employee_id).name)  # type: ignore[union-attr]


@router.post("/payroll/{year_month}/{employee_id}/finalize")
def finalize(year_month: str, employee_id: str, _: User = Depends(require_admin),
             repo: PayrollRepository = Depends(get_repo)):
    year_month = parse_year_month(year_month)
    _ensure_not_finalized(repo, employee_id, year_month)
    result = _calculate(repo, employee_id, year_month)
    if result.blocking_issues:
        raise HTTPException(status_code=422, detail={"message": "確定できない項目があります。",
                                                     "blocking_issues": result.blocking_issues})
    result.finalized = True
    repo.save_payroll_result(result)
    return payroll_to_dict(result, repo.employee(employee_id).name)  # type: ignore[union-attr]


@router.post("/payroll/{year_month}/{employee_id}/unfinalize")
def unfinalize(year_month: str, employee_id: str, _: User = Depends(require_admin),
               repo: PayrollRepository = Depends(get_repo)):
    year_month = parse_year_month(year_month)
    saved = repo.payroll_result(employee_id, year_month)
    if saved is None or not saved.finalized:
        raise HTTPException(status_code=409, detail="確定されていません。")
    saved.finalized = False
    repo.save_payroll_result(saved)
    repo.audit("給与確定取消", employee_id, year_month)
    return {"ok": True}


def _saved_result_for(user: User, repo: PayrollRepository, employee_id: str, year_month: str):
    if user.role == "employee" and user.employee_id != employee_id:
        raise HTTPException(status_code=403, detail="forbidden")
    result = repo.payroll_result(employee_id, year_month)
    if result is None or (user.role == "employee" and not result.finalized):
        raise HTTPException(status_code=404, detail="給与明細がありません。")
    return result


@router.get("/payroll/{year_month}/{employee_id}")
def payroll_detail(year_month: str, employee_id: str, user: User = Depends(require_user),
                   repo: PayrollRepository = Depends(get_repo)):
    result = _saved_result_for(user, repo, employee_id, parse_year_month(year_month))
    employee = repo.employee(employee_id)
    return payroll_to_dict(result, employee.name if employee else "")


@router.get("/payroll/{year_month}/{employee_id}/payslip.pdf")
def payslip_pdf(year_month: str, employee_id: str, user: User = Depends(require_user),
                repo: PayrollRepository = Depends(get_repo)):
    year_month = parse_year_month(year_month)
    result = _saved_result_for(user, repo, employee_id, year_month)
    if not result.finalized:
        raise HTTPException(status_code=409, detail="給与を確定してから出力してください。")
    employee = repo.employee(employee_id)
    if employee is None:
        raise HTTPException(status_code=404, detail="employee not found")
    filename = quote(f"給与明細_{year_month}_{employee_id}.pdf")
    return Response(payslip_pdf_bytes(employee, result), media_type="application/pdf",
                    headers={"Content-Disposition": f"inline; filename*=UTF-8''{filename}"})


@router.get("/my/payslips")
def my_payslips(user: User = Depends(require_employee), repo: PayrollRepository = Depends(get_repo)):
    """自分の確定済み給与明細の一覧（新しい月から）。"""
    results = [r for r in repo.payroll_history(user.employee_id) if r.finalized]
    return [
        {"year_month": r.year_month, "gross_pay": str(r.gross_pay), "net_pay": str(r.net_pay)}
        for r in reversed(results)
    ]
