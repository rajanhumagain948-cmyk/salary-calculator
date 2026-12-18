"""ログインユーザーの保存・取得。"""
from __future__ import annotations

import sqlite3

from models.user import User


class UserRepositoryMixin:
    """`connection` / `_dump` / `audit` は RepositoryBase が提供する。"""

    connection: sqlite3.Connection

    def save_user(self, user: User) -> None:
        self.connection.execute(
            """
            INSERT OR REPLACE INTO users
            (username, password_hash, role, employee_id, active)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                user.username,
                user.password_hash,
                user.role,
                user.employee_id,
                int(user.active),
            ),
        )
        self.connection.commit()

    def user(self, username: str) -> User | None:
        row = self.connection.execute(
            """
            SELECT username, password_hash, role, employee_id, active
            FROM users
            WHERE username = ?
            """,
            (username,),
        ).fetchone()

        if not row:
            return None

        return User(
            username=row[0],
            password_hash=row[1],
            role=row[2],
            employee_id=row[3],
            active=bool(row[4]),
        )

    def users(self) -> list[User]:
        rows = self.connection.execute(
            """
            SELECT username, password_hash, role, employee_id, active
            FROM users
            ORDER BY username
            """
        ).fetchall()

        return [
            User(
                username=row[0],
                password_hash=row[1],
                role=row[2],
                employee_id=row[3],
                active=bool(row[4]),
            )
            for row in rows
        ]
