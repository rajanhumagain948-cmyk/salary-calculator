"""従業員マスタと雇用条件の保存・取得。"""
from __future__ import annotations

import json
import sqlite3
from dataclasses import asdict
from datetime import date
from decimal import Decimal

from models.employee import Employee
from models.employment import EmploymentTerms


class EmployeeRepositoryMixin:
    """`connection` / `_dump` / `audit` は RepositoryBase が提供する。"""

    connection: sqlite3.Connection

    def save_employee(self, employee: Employee) -> None:
        self.connection.execute(
            "INSERT OR REPLACE INTO employees VALUES (?, ?)",
            (
                employee.employee_id,
                self._dump(asdict(employee)),
            ),
        )
        self.connection.commit()
        self.audit(
            "従業員保存",
            employee.employee_id,
            employee.name,
        )

    def employees(self) -> list[Employee]:
        rows = self.connection.execute(
            """
            SELECT payload
            FROM employees
            ORDER BY employee_id
            """
        ).fetchall()

        result: list[Employee] = []

        for (payload,) in rows:
            data = json.loads(payload)

            for key in (
                "hourly_rate",
                "monthly_salary",
                "weekly_hours",
                "resident_tax_monthly",
                "standard_monthly_remuneration",
            ):
                data[key] = Decimal(data.get(key, "0"))

            for key in (
                "weekly_days",
                "workplace_size",
                "dependents",
                "contract_months",
            ):
                if data.get(key) not in (None, ""):
                    data[key] = int(data[key])

            for key in (
                "hire_date",
                "termination_date",
                "birth_date",
            ):
                if data.get(key):
                    data[key] = date.fromisoformat(data[key])

            result.append(Employee(**data))

        return result

    def save_terms(
        self,
        terms: EmploymentTerms,
    ) -> None:
        self.connection.execute(
            """
            INSERT OR REPLACE INTO employment_terms
            VALUES (?, ?)
            """,
            (
                terms.employee_id,
                self._dump(asdict(terms)),
            ),
        )

        self.connection.commit()

    def terms(
        self,
        employee_id: str,
    ) -> EmploymentTerms:
        row = self.connection.execute(
            """
            SELECT payload
            FROM employment_terms
            WHERE employee_id = ?
            """,
            (employee_id,),
        ).fetchone()

        if not row:
            return EmploymentTerms(employee_id)

        data = json.loads(row[0])

        for key in (
            "fixed_overtime_amount",
            "housing_company_burden",
            "company_housing_employee_burden",
            "monthly_hourly_divisor",
        ):
            data[key] = Decimal(data[key])

        return EmploymentTerms(**data)

    def employee(self, employee_id: str) -> Employee | None:
        """社員番号で1人分を取得する。見つからなければ None。"""
        return next((e for e in self.employees() if e.employee_id == employee_id), None)
