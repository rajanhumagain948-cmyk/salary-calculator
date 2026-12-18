"""モデル → JSON 用 dict への変換。"""
from __future__ import annotations

from models.employee import Employee
from models.employment import EmploymentTerms
from models.payroll import PayrollResult
from models.work_record import WorkRecord


def employee_to_dict(e: Employee) -> dict:
    return {
        "employee_id": e.employee_id,
        "name": e.name,
        "employment_type": e.employment_type,
        "hire_date": e.hire_date.isoformat(),
        "pay_type": e.pay_type,
        "hourly_rate": str(e.hourly_rate),
        "monthly_salary": str(e.monthly_salary),
        "weekly_hours": str(e.weekly_hours),
        "weekly_days": e.weekly_days,
        "contract_months": e.contract_months,
        "workplace_size": e.workplace_size,
        "is_student": e.is_student,
        "dependents": e.dependents,
        "tax_category": e.tax_category,
        "birth_date": e.birth_date.isoformat() if e.birth_date else None,
        "termination_date": e.termination_date.isoformat() if e.termination_date else None,
        "prefecture": e.prefecture,
        "resident_tax_monthly": str(e.resident_tax_monthly),
        "resident_tax_method": e.resident_tax_method,
        "standard_monthly_remuneration": str(e.standard_monthly_remuneration),
    }


def terms_to_dict(t: EmploymentTerms) -> dict:
    return {
        "employee_id": t.employee_id,
        "standard_daily_minutes": t.standard_daily_minutes,
        "standard_weekly_minutes": t.standard_weekly_minutes,
        "monthly_hourly_divisor": str(t.monthly_hourly_divisor),
        "overtime_method": t.overtime_method,
        "fixed_overtime_amount": str(t.fixed_overtime_amount),
        "fixed_overtime_minutes": t.fixed_overtime_minutes,
    }


def work_record_to_dict(record: WorkRecord) -> dict:
    return {
        "record_id": record.record_id,
        "employee_id": record.employee_id,
        "work_date": record.work_date.isoformat(),
        "start_minute": record.start_minute,
        "end_minute": record.end_minute,
        "is_holiday": record.is_holiday,
        "break_total_minutes": record.actual_break_minutes,
        "breaks": [{"start_minute": b.start_minute, "end_minute": b.end_minute} for b in record.breaks],
        "span_minutes": record.span_minutes,
        "work_minutes": max(0, record.span_minutes - record.actual_break_minutes),
    }


def payroll_to_dict(result: PayrollResult, employee_name: str = "") -> dict:
    c = result.classification
    return {
        "employee_id": result.employee_id,
        "employee_name": employee_name,
        "year_month": result.year_month,
        "finalized": result.finalized,
        "time": {
            "regular_minutes": c.regular_minutes,
            "overtime_minutes": c.overtime_minutes,
            "night_minutes": c.night_minutes + c.overtime_night_minutes + c.holiday_night_minutes,
            "holiday_minutes": c.holiday_minutes,
            "overtime_over_60_minutes": c.overtime_over_60_minutes,
        },
        "payments": {k: str(v) for k, v in result.payments.items() if v},
        "deductions": {k: str(v) for k, v in result.deductions.items() if v},
        "gross_pay": str(result.gross_pay),
        "total_deductions": str(result.total_deductions),
        "net_pay": str(result.net_pay),
        "warnings": result.warnings,
        "blocking_issues": result.blocking_issues,
        "notes": result.notes,
    }
