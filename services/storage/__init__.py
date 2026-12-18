"""SQLite repository. Decimal values are stored as text to preserve exact yen.

テーブルごとの処理を Mixin に分け、PayrollRepository で1つにまとめています。
"""
from __future__ import annotations

from services.storage.attendance import AttendanceRepositoryMixin
from services.storage.base import RepositoryBase
from services.storage.company import CompanyRepositoryMixin
from services.storage.employees import EmployeeRepositoryMixin
from services.storage.leave import LeaveRepositoryMixin
from services.storage.payroll import PayrollRepositoryMixin
from services.storage.shifts import ShiftRepositoryMixin
from services.storage.users import UserRepositoryMixin


class PayrollRepository(
    EmployeeRepositoryMixin,
    AttendanceRepositoryMixin,
    PayrollRepositoryMixin,
    ShiftRepositoryMixin,
    LeaveRepositoryMixin,
    UserRepositoryMixin,
    CompanyRepositoryMixin,
    RepositoryBase,
):
    """全テーブルを扱うリポジトリ。"""


__all__ = ["PayrollRepository"]
