"""会社情報の保存・取得。"""
from __future__ import annotations

import json
import sqlite3
from dataclasses import asdict

from models.company import Company


class CompanyRepositoryMixin:
    """`connection` / `_dump` / `audit` は RepositoryBase が提供する。"""

    connection: sqlite3.Connection

    def save_company(
        self,
        company: Company,
    ) -> None:
        self.connection.execute(
            """
            INSERT OR REPLACE INTO settings
            VALUES (?, ?)
            """,
            (
                "company",
                self._dump(asdict(company)),
            ),
        )

        self.connection.commit()

        self.audit(
            "会社情報保存",
            "company",
            company.name,
        )

    def company(self) -> Company:
        row = self.connection.execute(
            """
            SELECT payload
            FROM settings
            WHERE key = 'company'
            """
        ).fetchone()

        if not row:
            return Company()

        return Company(
            **json.loads(row[0])
        )
