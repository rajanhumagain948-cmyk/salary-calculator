"""共通のテスト用フィクスチャ。"""
from __future__ import annotations

import os
import sys
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("SESSION_SECRET", "test-secret")

from models.employee import Employee  # noqa: E402
from models.employment import EmploymentTerms  # noqa: E402
from models.user import User  # noqa: E402
from services.auth_service import hash_password  # noqa: E402
from services.storage import PayrollRepository  # noqa: E402

PASSWORD = "password123"


@pytest.fixture()
def repo(tmp_path: Path) -> PayrollRepository:
    repository = PayrollRepository(tmp_path / "test.sqlite3")
    repository.save_employee(Employee(
        "E1", "山田 太郎", "正社員", date(2025, 4, 1), "月給", monthly_salary=Decimal("208000"),
        weekly_hours=Decimal("40"), weekly_days=5, birth_date=date(1995, 1, 1),
        standard_monthly_remuneration=Decimal("200000"),
    ))
    repository.save_employee(Employee("E2", "佐藤 花子", "パート", date(2025, 4, 1), "時給",
                                      hourly_rate=Decimal("1200"), weekly_hours=Decimal("20")))
    repository.save_terms(EmploymentTerms("E1", monthly_hourly_divisor=Decimal("160")))
    repository.save_user(User("admin", hash_password(PASSWORD), "admin"))
    repository.save_user(User("e1", hash_password(PASSWORD), "employee", "E1"))
    repository.save_user(User("e2", hash_password(PASSWORD), "employee", "E2"))
    return repository


@pytest.fixture()
def client(repo: PayrollRepository):
    from fastapi.testclient import TestClient

    from webapp.deps import get_repo
    from webapp.main import app

    app.dependency_overrides[get_repo] = lambda: repo
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def login(client, username: str, password: str = PASSWORD) -> None:
    response = client.post("/login", data={"username": username, "password": password})
    assert response.status_code == 200, response.text
