"""従業員マスタと雇用条件。"""
from __future__ import annotations

from datetime import date
from decimal import Decimal, InvalidOperation

from typing import Annotated

from fastapi import APIRouter, Depends, Form, HTTPException
from pydantic import BaseModel

from models.employee import Employee
from models.employment import EmploymentTerms
from models.user import User
from services.storage import PayrollRepository
from webapp.deps import get_repo, require_admin
from webapp.serializers import employee_to_dict, terms_to_dict

router = APIRouter(prefix="/employees", tags=["employees"])


class EmployeeForm(BaseModel):
    """作成・更新で共通のフォーム項目（multipart/form-data）。"""

    employee_id: str = ""  # 作成時のみ使用（更新時はURLの社員番号を使う）
    name: str
    employment_type: str
    hire_date: str
    pay_type: str
    hourly_rate: str = "0"
    monthly_salary: str = "0"
    weekly_hours: str = "0"
    weekly_days: int = 0
    contract_months: str = ""
    workplace_size: int = 0
    is_student: int = 0
    dependents: int = 0
    tax_category: str = "甲"
    birth_date: str = ""
    termination_date: str = ""
    prefecture: str = "東京都"
    resident_tax_monthly: str = "0"
    resident_tax_method: str = "特別徴収"
    standard_monthly_remuneration: str = "0"

    def build(self, employee_id: str) -> Employee:
        employee_id = employee_id.strip()
        name = self.name.strip()
        if not employee_id or not name:
            raise HTTPException(status_code=400, detail="employee_id and name are required")
        if self.employment_type not in ("正社員", "契約社員", "パート", "アルバイト"):
            raise HTTPException(status_code=400, detail="invalid employment_type")
        if self.pay_type not in ("時給", "月給"):
            raise HTTPException(status_code=400, detail="invalid pay_type")
        if self.tax_category not in ("甲", "乙"):
            raise HTTPException(status_code=400, detail="invalid tax_category")
        if self.resident_tax_method not in ("特別徴収", "普通徴収"):
            raise HTTPException(status_code=400, detail="invalid resident_tax_method")
        try:
            return Employee(
                employee_id=employee_id,
                name=name,
                employment_type=self.employment_type,
                hire_date=date.fromisoformat(self.hire_date),
                pay_type=self.pay_type,
                hourly_rate=Decimal(self.hourly_rate or "0"),
                monthly_salary=Decimal(self.monthly_salary or "0"),
                weekly_hours=Decimal(self.weekly_hours or "0"),
                weekly_days=int(self.weekly_days),
                contract_months=int(self.contract_months) if self.contract_months else None,
                workplace_size=int(self.workplace_size),
                is_student=bool(int(self.is_student)),
                dependents=int(self.dependents),
                tax_category=self.tax_category,
                birth_date=date.fromisoformat(self.birth_date) if self.birth_date else None,
                termination_date=date.fromisoformat(self.termination_date) if self.termination_date else None,
                prefecture=self.prefecture.strip() or "東京都",
                resident_tax_monthly=Decimal(self.resident_tax_monthly or "0"),
                resident_tax_method=self.resident_tax_method,
                standard_monthly_remuneration=Decimal(self.standard_monthly_remuneration or "0"),
            )
        except (ValueError, TypeError, InvalidOperation) as error:
            raise HTTPException(status_code=400, detail=str(error)) from error


@router.get("")
def employees(_: User = Depends(require_admin), repo: PayrollRepository = Depends(get_repo)):
    return [{"employee_id": e.employee_id, "name": e.name} for e in repo.employees()]


@router.get("/{employee_id}")
def employee_detail(employee_id: str, _: User = Depends(require_admin), repo: PayrollRepository = Depends(get_repo)):
    employee = repo.employee(employee_id)
    if employee is None:
        raise HTTPException(status_code=404, detail="employee not found")
    return employee_to_dict(employee)


@router.post("")
def create_employee(form: Annotated[EmployeeForm, Form()],
                    _: User = Depends(require_admin), repo: PayrollRepository = Depends(get_repo)):
    employee_id = form.employee_id.strip()
    if repo.employee(employee_id) is not None:
        raise HTTPException(status_code=409, detail="employee_id already exists")
    employee = form.build(employee_id)
    repo.save_employee(employee)
    return {"ok": True, "employee": employee_to_dict(employee)}


@router.put("/{employee_id}")
def update_employee(employee_id: str, form: Annotated[EmployeeForm, Form()],
                    _: User = Depends(require_admin), repo: PayrollRepository = Depends(get_repo)):
    employee_id = employee_id.strip()
    if repo.employee(employee_id) is None:
        raise HTTPException(status_code=404, detail="employee not found")
    employee = form.build(employee_id)
    repo.save_employee(employee)
    return {"ok": True, "employee": employee_to_dict(employee)}


@router.get("/{employee_id}/terms")
def get_terms(employee_id: str, _: User = Depends(require_admin), repo: PayrollRepository = Depends(get_repo)):
    if repo.employee(employee_id) is None:
        raise HTTPException(status_code=404, detail="employee not found")
    return terms_to_dict(repo.terms(employee_id))


@router.put("/{employee_id}/terms")
def update_terms(
    employee_id: str,
    standard_daily_minutes: int = Form(480),
    standard_weekly_minutes: int = Form(2400),
    monthly_hourly_divisor: str = Form("0"),
    overtime_method: str = Form("実残業時間方式"),
    fixed_overtime_amount: str = Form("0"),
    fixed_overtime_minutes: int = Form(0),
    _: User = Depends(require_admin),
    repo: PayrollRepository = Depends(get_repo),
):
    if repo.employee(employee_id) is None:
        raise HTTPException(status_code=404, detail="employee not found")
    if overtime_method not in ("実残業時間方式", "固定残業代方式"):
        raise HTTPException(status_code=400, detail="invalid overtime_method")
    if not 0 < standard_daily_minutes <= 1440 or not 0 < standard_weekly_minutes <= 10080:
        raise HTTPException(status_code=400, detail="所定労働時間が不正です。")
    try:
        current = repo.terms(employee_id)
        terms = EmploymentTerms(
            employee_id=employee_id,
            standard_daily_minutes=standard_daily_minutes,
            standard_weekly_minutes=standard_weekly_minutes,
            monthly_hourly_divisor=Decimal(monthly_hourly_divisor or "0"),
            overtime_method=overtime_method,  # type: ignore[arg-type]
            fixed_overtime_amount=Decimal(fixed_overtime_amount or "0"),
            fixed_overtime_minutes=fixed_overtime_minutes,
            housing_company_burden=current.housing_company_burden,
            company_housing_employee_burden=current.company_housing_employee_burden,
        )
    except InvalidOperation as error:
        raise HTTPException(status_code=400, detail="金額・時間の形式が不正です。") from error
    repo.save_terms(terms)
    repo.audit("雇用条件保存", employee_id, overtime_method)
    return {"ok": True, "terms": terms_to_dict(terms)}
