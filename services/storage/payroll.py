"""給与計算結果と月次入力（手当・控除・交通費）の保存・取得。"""
from __future__ import annotations

import json
import sqlite3
from dataclasses import asdict
from decimal import Decimal

from models.allowance import Allowance
from models.deduction import OtherDeduction
from models.payroll import PayrollResult, TimeClassification
from models.transportation import Transportation


class PayrollRepositoryMixin:
    """`connection` / `_dump` / `audit` は RepositoryBase が提供する。"""

    connection: sqlite3.Connection

    def save_payroll_result(
        self,
        result: PayrollResult,
    ) -> None:
        self.connection.execute(
            """
            INSERT OR REPLACE INTO payroll_results
            VALUES (?, ?, ?)
            """,
            (
                result.employee_id,
                result.year_month,
                self._dump(asdict(result)),
            ),
        )

        self.connection.commit()

        self.audit(
            "給与確定" if result.finalized else "給与計算",
            result.employee_id,
            result.year_month,
        )

    def payroll_results(
        self,
        year_month: str,
    ) -> list[PayrollResult]:
        rows = self.connection.execute(
            """
            SELECT payload
            FROM payroll_results
            WHERE year_month = ?
            ORDER BY employee_id
            """,
            (year_month,),
        ).fetchall()

        results: list[PayrollResult] = []

        for (payload,) in rows:
            data = json.loads(payload)

            data["classification"] = TimeClassification(
                **data["classification"]
            )

            data["payments"] = {
                key: Decimal(value)
                for key, value in data["payments"].items()
            }

            data["deductions"] = {
                key: Decimal(value)
                for key, value in data["deductions"].items()
            }

            results.append(
                PayrollResult(**data)
            )

        return results

    def payroll_result(
        self,
        employee_id: str,
        year_month: str,
    ) -> PayrollResult | None:
        results = self.payroll_results(year_month)

        return next(
            (
                result
                for result in results
                if result.employee_id == employee_id
            ),
            None,
        )

    def save_monthly_inputs(
        self,
        employee_id: str,
        year_month: str,
        allowances: list[Allowance],
        deductions: list[OtherDeduction],
        transport: Transportation,
    ) -> None:
        payload = self._dump(
            {
                "allowances": [
                    asdict(item)
                    for item in allowances
                ],
                "deductions": [
                    asdict(item)
                    for item in deductions
                ],
                "transport": asdict(transport),
            }
        )

        self.connection.execute(
            """
            INSERT OR REPLACE INTO payroll_inputs
            VALUES (?, ?, ?)
            """,
            (
                employee_id,
                year_month,
                payload,
            ),
        )

        self.connection.commit()

    def monthly_inputs(
        self,
        employee_id: str,
        year_month: str,
    ) -> tuple[
        list[Allowance],
        list[OtherDeduction],
        Transportation,
    ]:
        row = self.connection.execute(
            """
            SELECT payload
            FROM payroll_inputs
            WHERE employee_id = ?
              AND year_month = ?
            """,
            (
                employee_id,
                year_month,
            ),
        ).fetchone()

        if not row:
            return [], [], Transportation()

        data = json.loads(row[0])

        allowances = [
            Allowance(
                item["name"],
                Decimal(item["amount"]),
                item["taxable"],
            )
            for item in data["allowances"]
        ]

        deductions = [
            OtherDeduction(
                item["name"],
                Decimal(item["amount"]),
            )
            for item in data["deductions"]
        ]

        transport_data = data["transport"]
        transport_data["unit_amount"] = Decimal(
            transport_data["unit_amount"]
        )

        return (
            allowances,
            deductions,
            Transportation(**transport_data),
        )

    def payroll_history(self, employee_id: str | None = None) -> list[PayrollResult]:
        """保存済みの給与計算結果を古い月から順に返す（分析用）。"""
        months = [row[0] for row in self.connection.execute(
            "SELECT DISTINCT year_month FROM payroll_results ORDER BY year_month"
        ).fetchall()]
        results = [result for month in months for result in self.payroll_results(month)]
        if employee_id:
            results = [result for result in results if result.employee_id == employee_id]
        return results
