"""保存済みデータ（従業員・雇用条件・勤怠・月次入力）を集めて給与計算する。"""
from __future__ import annotations

from models.payroll import PayrollResult
from services.payroll_service import calculate_payroll
from services.storage import PayrollRepository


class EmployeeNotFound(LookupError):
    pass


def run_payroll(repo: PayrollRepository, employee_id: str, year_month: str) -> PayrollResult:
    employee = repo.employee(employee_id)
    if employee is None:
        raise EmployeeNotFound(employee_id)
    terms = repo.terms(employee_id)
    records = repo.work_records(employee_id, year_month)
    allowances, deductions, transport = repo.monthly_inputs(employee_id, year_month)
    result = calculate_payroll(employee, terms, records, allowances, transport, deductions, year_month)
    result.company_name = repo.company().name
    if not records:
        result.warnings.append("この月の勤怠記録がありません。")
    return result
