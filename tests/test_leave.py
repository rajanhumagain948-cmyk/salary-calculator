from datetime import date
from decimal import Decimal

from models.employee import Employee
from models.leave_request import LeaveRequest
from services.leave_service import grants, leave_summary


def employee(**kwargs) -> Employee:
    base = dict(employee_id="E", name="A", employment_type="正社員", hire_date=date(2025, 4, 1), pay_type="月給",
                weekly_hours=Decimal("40"), weekly_days=5)
    base.update(kwargs)
    return Employee(**base)


def test_full_time_grants_after_six_months_then_yearly():
    result = grants(employee(), date(2026, 12, 18))
    assert [(g.granted_on, g.days) for g in result] == [(date(2025, 10, 1), 10), (date(2026, 10, 1), 11)]


def test_part_time_proportional_grant():
    part = employee(employment_type="パート", weekly_hours=Decimal("20"), weekly_days=3)
    assert grants(part, date(2025, 10, 1))[0].days == 5


def test_summary_counts_valid_grants_and_approved_leave():
    requests = [LeaveRequest("E", date(2026, 11, 2), status="承認"), LeaveRequest("E", date(2026, 12, 24))]
    summary = leave_summary(employee(), requests, date(2026, 12, 18))
    assert summary["granted_days"] == 21
    assert summary["used_days"] == 1 and summary["remaining_days"] == 20 and summary["pending_days"] == 1
    assert summary["next_grant_date"] == "2027-10-01"
