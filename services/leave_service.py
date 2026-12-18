"""年次有給休暇の付与日数（労働基準法39条）と残日数の目安。

- 入社6か月後に初回付与、その後1年ごと
- 週30時間以上 または 週5日以上 は通常付与、それ以外は週の所定労働日数による比例付与
- 有効期限は付与から2年。残日数は「有効な付与日数の合計 − 期間内の承認済み取得日数」の簡易計算
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from models.employee import Employee
from models.leave_request import LeaveRequest

FULL_TIME = [10, 11, 12, 14, 16, 18, 20]
PROPORTIONAL = {
    4: [7, 8, 9, 10, 12, 13, 15],
    3: [5, 6, 6, 8, 9, 10, 11],
    2: [3, 4, 4, 5, 6, 6, 7],
    1: [1, 2, 2, 2, 3, 3, 3],
}


@dataclass(slots=True)
class Grant:
    granted_on: date
    days: int
    expires_on: date


def _add_months(value: date, months: int) -> date:
    month_index = value.month - 1 + months
    year, month = value.year + month_index // 12, month_index % 12 + 1
    for day in (value.day, 30, 29, 28):
        try:
            return date(year, month, day)
        except ValueError:
            continue
    raise ValueError("invalid date")


def grant_table(employee: Employee) -> list[int]:
    if employee.weekly_hours >= Decimal("30") or employee.weekly_days >= 5:
        return FULL_TIME
    return PROPORTIONAL.get(employee.weekly_days, [])


def grants(employee: Employee, as_of: date) -> list[Grant]:
    table = grant_table(employee)
    result: list[Grant] = []
    if not table:
        return result
    index = 0
    while True:
        granted_on = _add_months(employee.hire_date, 6 + 12 * index)
        if granted_on > as_of:
            break
        result.append(Grant(granted_on, table[min(index, len(table) - 1)], _add_months(granted_on, 24)))
        index += 1
    return result


def leave_summary(employee: Employee, requests: list[LeaveRequest], as_of: date) -> dict:
    valid = [g for g in grants(employee, as_of) if g.expires_on > as_of]
    granted = sum(g.days for g in valid)
    since = min((g.granted_on for g in valid), default=as_of)
    used = sum(1 for r in requests if r.status == "承認" and since <= r.leave_date)
    pending = sum(1 for r in requests if r.status == "申請中")
    next_grant = _add_months(employee.hire_date, 6) if not grants(employee, as_of) else _add_months(
        grants(employee, as_of)[-1].granted_on, 12)
    return {
        "granted_days": granted,
        "used_days": used,
        "remaining_days": max(0, granted - used),
        "pending_days": pending,
        "next_grant_date": next_grant.isoformat() if grant_table(employee) else None,
        "note": "労働基準法の付与日数をもとにした目安です（2年の時効を考慮、古い付与分から消化した扱いではありません）。",
    }
