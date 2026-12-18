"""シフトの保存・取得。"""
from __future__ import annotations

import sqlite3
from datetime import date

from models.shifts import Shift


class ShiftRepositoryMixin:
    """`connection` / `_dump` / `audit` は RepositoryBase が提供する。"""

    connection: sqlite3.Connection

    def shifts(
        self,
        employee_id: str,
        year_month: str,
    ) -> list[Shift]:
        rows = self.connection.execute(
            """
            SELECT id, employee_id, shift_date, start_minute, end_minute, break_minutes, note, confirmed
            FROM shifts
            WHERE employee_id = ?
              AND shift_date LIKE ?
            ORDER BY shift_date, id
            """,
            (employee_id, f"{year_month}%"),
        ).fetchall()

        return [
            Shift(
                shift_id=row[0],
                employee_id=row[1],
                shift_date=date.fromisoformat(row[2]),
                start_minute=int(row[3]),
                end_minute=int(row[4]),
                break_minutes=int(row[5]),
                note=row[6],
                confirmed=bool(row[7]),
            )
            for row in rows
        ]

    def save_shift(self, shift: Shift) -> Shift:
        if shift.shift_id is None:
            cursor = self.connection.execute(
                """
                INSERT INTO shifts
                (employee_id, shift_date, start_minute, end_minute, break_minutes, note, confirmed)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    shift.employee_id,
                    shift.shift_date.isoformat(),
                    int(shift.start_minute),
                    int(shift.end_minute),
                    int(shift.break_minutes),
                    shift.note,
                    int(shift.confirmed),
                ),
            )
            self.connection.commit()
            shift.shift_id = cursor.lastrowid
            return shift

        self.connection.execute(
            """
            UPDATE shifts
            SET shift_date=?, start_minute=?, end_minute=?, break_minutes=?, note=?, confirmed=?
            WHERE id=? AND employee_id=?
            """,
            (
                shift.shift_date.isoformat(),
                int(shift.start_minute),
                int(shift.end_minute),
                int(shift.break_minutes),
                shift.note,
                int(shift.confirmed),
                int(shift.shift_id),
                shift.employee_id,
            ),
        )
        self.connection.commit()
        return shift

    def delete_shift(self, employee_id: str, shift_id: int) -> None:
        self.connection.execute(
            """
            DELETE FROM shifts
            WHERE id = ? AND employee_id = ?
            """,
            (int(shift_id), employee_id),
        )
        self.connection.commit()
