"""SQLiteの接続・テーブル作成・監査ログ・バックアップ。"""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from pathlib import Path


class RepositoryBase:
    def __init__(self, database: Path) -> None:
        # SQLiteは親ディレクトリが存在しないとDBを作成できないため、
        # 初回起動でも動作するよう自動作成する。
        database.parent.mkdir(parents=True, exist_ok=True)

        self.connection = sqlite3.connect(database, check_same_thread=False)
        self.connection.execute(
            """
            CREATE TABLE IF NOT EXISTS employees (
                employee_id TEXT PRIMARY KEY,
                payload TEXT NOT NULL
            )
            """
        )

        self.connection.execute(
            """
            CREATE TABLE IF NOT EXISTS work_records (
                id INTEGER PRIMARY KEY,
                employee_id TEXT,
                work_date TEXT,
                payload TEXT NOT NULL
            )
            """
        )

        self.connection.execute(
            """
            CREATE TABLE IF NOT EXISTS payroll_results (
                employee_id TEXT,
                year_month TEXT,
                payload TEXT NOT NULL,
                PRIMARY KEY(employee_id, year_month)
            )
            """
        )

        self.connection.execute(
            """
            CREATE TABLE IF NOT EXISTS employment_terms (
                employee_id TEXT PRIMARY KEY,
                payload TEXT NOT NULL
            )
            """
        )

        self.connection.execute(
            """
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                payload TEXT NOT NULL
            )
            """
        )

        self.connection.execute(
            """
            CREATE TABLE IF NOT EXISTS payroll_inputs (
                employee_id TEXT,
                year_month TEXT,
                payload TEXT NOT NULL,
                PRIMARY KEY(employee_id, year_month)
            )
            """
        )

        self.connection.execute(
            """
            CREATE TABLE IF NOT EXISTS audit_log (
                id INTEGER PRIMARY KEY,
                created_at TEXT NOT NULL,
                action TEXT NOT NULL,
                subject TEXT NOT NULL,
                detail TEXT NOT NULL
            )
            """
        )

        # ログインユーザー
        self.connection.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                username TEXT PRIMARY KEY,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL,
                employee_id TEXT,
                active INTEGER NOT NULL DEFAULT 1
            )
            """
        )
        self.connection.execute(
            """
            CREATE TABLE IF NOT EXISTS leave_requests (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                employee_id TEXT NOT NULL,
                leave_date TEXT NOT NULL,
                reason TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT '申請中',
                created_at TEXT NOT NULL
            )
            """
        )

        self.connection.commit()

        self.connection.execute(
            """
            CREATE TABLE IF NOT EXISTS shifts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                employee_id TEXT NOT NULL,
                shift_date TEXT NOT NULL,
                start_minute INTEGER NOT NULL,
                end_minute INTEGER NOT NULL,
                break_minutes INTEGER NOT NULL DEFAULT 0,
                note TEXT NOT NULL DEFAULT '',
                confirmed INTEGER NOT NULL DEFAULT 0
            )
            """
        )

        self.connection.execute(
            """
            CREATE TABLE IF NOT EXISTS attendance_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                employee_id TEXT NOT NULL,
                event_at TEXT NOT NULL,
                event_type TEXT NOT NULL,
                method TEXT NOT NULL DEFAULT 'web'
            )
            """
        )

        self.connection.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_attendance_events_employee_time
            ON attendance_events(employee_id, event_at)
            """
        )

        self.connection.commit()

    @staticmethod
    def _dump(value: object) -> str:
        return json.dumps(
            value,
            ensure_ascii=False,
            default=lambda o: str(o),
        )

    def audit(
        self,
        action: str,
        subject: str,
        detail: str,
    ) -> None:
        self.connection.execute(
            """
            INSERT INTO audit_log(
                created_at,
                action,
                subject,
                detail
            )
            VALUES (?, ?, ?, ?)
            """,
            (
                datetime.now().isoformat(timespec="seconds"),
                action,
                subject,
                detail,
            ),
        )

        self.connection.commit()

    def recent_audit(
        self,
        limit: int = 30,
    ) -> list[tuple[str, str, str, str]]:
        return self.connection.execute(
            """
            SELECT created_at, action, subject, detail
            FROM audit_log
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()

    # ------------------------------------------------------------------
    # Backup
    # ------------------------------------------------------------------

    def backup_to(
        self,
        destination: Path,
    ) -> None:
        target = sqlite3.connect(destination)

        try:
            self.connection.backup(target)
        finally:
            target.close()

        self.audit(
            "バックアップ",
            "database",
            str(destination),
        )
