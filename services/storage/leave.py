"""有給休暇申請の保存・取得。"""
from __future__ import annotations

import sqlite3
from datetime import date, datetime

from models.leave_request import LeaveRequest


class LeaveRepositoryMixin:
    """`connection` / `_dump` / `audit` は RepositoryBase が提供する。"""

    connection: sqlite3.Connection

    def save_leave_request(self, request: LeaveRequest) -> LeaveRequest:
        created_at = request.created_at or datetime.now()

        cursor = self.connection.execute(
            """
            INSERT INTO leave_requests
            (employee_id, leave_date, reason, status, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                request.employee_id,
                request.leave_date.isoformat(),
                request.reason,
                request.status,
                created_at.isoformat(timespec="seconds"),
            ),
        )

        self.connection.commit()

        request.request_id = cursor.lastrowid
        request.created_at = created_at

        return request

    def leave_requests(
        self,
        employee_id: str | None = None,
    ) -> list[LeaveRequest]:
        if employee_id:
            rows = self.connection.execute(
                """
                SELECT id, employee_id, leave_date, reason, status, created_at
                FROM leave_requests
                WHERE employee_id = ?
                ORDER BY leave_date DESC, id DESC
                """,
                (employee_id,),
            ).fetchall()
        else:
            rows = self.connection.execute(
                """
                SELECT id, employee_id, leave_date, reason, status, created_at
                FROM leave_requests
                ORDER BY leave_date DESC, id DESC
                """
            ).fetchall()

        return [
            LeaveRequest(
                request_id=row[0],
                employee_id=row[1],
                leave_date=date.fromisoformat(row[2]),
                reason=row[3],
                status=row[4],
                created_at=datetime.fromisoformat(row[5]),
            )
            for row in rows
        ]

    def update_leave_status(
        self,
        request_id: int,
        status: str,
    ) -> None:
        if status not in ("承認", "却下"):
            raise ValueError("不正な承認状態です。")

        self.connection.execute(
            """
            UPDATE leave_requests
            SET status = ?
            WHERE id = ?
            """,
            (status, request_id),
        )
        self.connection.commit()
