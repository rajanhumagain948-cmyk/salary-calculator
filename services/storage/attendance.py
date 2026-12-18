"""勤怠記録と打刻イベントの保存・取得。"""
from __future__ import annotations

import json
import sqlite3
from dataclasses import asdict
from datetime import date, datetime

from models.break_record import BreakRecord
from models.work_record import WorkRecord


class AttendanceRepositoryMixin:
    """`connection` / `_dump` / `audit` は RepositoryBase が提供する。"""

    connection: sqlite3.Connection

    def save_work_record(self, record: WorkRecord) -> WorkRecord:
        payload = self._dump(asdict(record))
        is_new = record.record_id is None

        if record.record_id is None:
            cursor = self.connection.execute(
                """
                INSERT INTO work_records(
                    employee_id,
                    work_date,
                    payload
                )
                VALUES (?, ?, ?)
                """,
                (
                    record.employee_id,
                    record.work_date.isoformat(),
                    payload,
                ),
            )
            record.record_id = cursor.lastrowid

        else:
            self.connection.execute(
                """
                UPDATE work_records
                SET work_date = ?, payload = ?
                WHERE id = ? AND employee_id = ?
                """,
                (
                    record.work_date.isoformat(),
                    payload,
                    record.record_id,
                    record.employee_id,
                ),
            )

        self.connection.commit()

        self.audit(
            "勤怠追加" if is_new else "勤怠編集",
            record.employee_id,
            record.work_date.isoformat(),
        )

        return record

    def work_records(
        self,
        employee_id: str,
        year_month: str,
    ) -> list[WorkRecord]:
        rows = self.connection.execute(
            """
            SELECT id, payload
            FROM work_records
            WHERE employee_id = ?
              AND work_date LIKE ?
            ORDER BY work_date, id
            """,
            (
                employee_id,
                f"{year_month}%",
            ),
        ).fetchall()

        result: list[WorkRecord] = []

        for record_id, payload in rows:
            data = json.loads(payload)

            result.append(
                WorkRecord(
                    employee_id=data["employee_id"],
                    work_date=date.fromisoformat(data["work_date"]),
                    start_minute=data["start_minute"],
                    end_minute=data["end_minute"],
                    is_holiday=data["is_holiday"],
                    break_total_minutes=data["break_total_minutes"],
                    breaks=[
                        BreakRecord(**item)
                        for item in data.get("breaks", [])
                    ],
                    record_id=record_id,
                )
            )

        return result

    def delete_work_record(
        self,
        employee_id: str,
        record_id: int,
    ) -> None:
        self.connection.execute(
            """
            DELETE FROM work_records
            WHERE id = ? AND employee_id = ?
            """,
            (
                record_id,
                employee_id,
            ),
        )

        self.connection.commit()

        self.audit(
            "勤怠削除",
            employee_id,
            str(record_id),
        )

    def save_attendance_event(
        self,
        employee_id: str,
        event_type: str,
        event_at: datetime | None = None,
        method: str = "web",
    ) -> int:
        if event_type not in (
            "clock_in",
            "break_start",
            "break_end",
            "clock_out",
        ):
            raise ValueError("不正な打刻種別です。")

        event_at = event_at or datetime.now()

        cursor = self.connection.execute(
            """
            INSERT INTO attendance_events(
                employee_id,
                event_at,
                event_type,
                method
            )
            VALUES (?, ?, ?, ?)
            """,
            (
                employee_id,
                event_at.isoformat(timespec="seconds"),
                event_type,
                method,
            ),
        )

        self.connection.commit()

        self.audit(
            "勤怠打刻",
            employee_id,
            f"{event_type}:{method}",
        )

        return int(cursor.lastrowid)

    def attendance_events(
        self,
        employee_id: str,
        target_date: date,
    ) -> list[dict[str, object]]:
        start = datetime.combine(target_date, datetime.min.time())
        end = datetime.combine(
            target_date,
            datetime.max.time(),
        )

        rows = self.connection.execute(
            """
            SELECT id, employee_id, event_at, event_type, method
            FROM attendance_events
            WHERE employee_id = ?
              AND event_at >= ?
              AND event_at <= ?
            ORDER BY event_at, id
            """,
            (
                employee_id,
                start.isoformat(timespec="seconds"),
                end.isoformat(timespec="seconds"),
            ),
        ).fetchall()

        return [
            {
                "event_id": row[0],
                "employee_id": row[1],
                "event_at": row[2],
                "event_type": row[3],
                "method": row[4],
            }
            for row in rows
        ]
