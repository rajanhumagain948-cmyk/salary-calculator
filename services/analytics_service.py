"""ダッシュボード用の集計：月別の残業時間・人件費の推移、36協定の上限アラート、翌月の簡易予測。"""
from __future__ import annotations

from decimal import Decimal

from services.overtime_service import classify_records
from services.storage import PayrollRepository

OVERTIME_LIMIT_MINUTES = 45 * 60      # 36協定の原則的な上限（月45時間）
OVERTIME_WARNING_MINUTES = 36 * 60    # 上限の8割で注意


def previous_months(year_month: str, count: int) -> list[str]:
    year, month = (int(part) for part in year_month.split("-"))
    months = []
    for _ in range(count):
        months.append(f"{year:04d}-{month:02d}")
        month -= 1
        if month == 0:
            year, month = year - 1, 12
    return list(reversed(months))


def next_month(year_month: str) -> str:
    year, month = (int(part) for part in year_month.split("-"))
    return f"{year + month // 12:04d}-{month % 12 + 1:02d}"


def linear_forecast(values: list[float]) -> float | None:
    """最小二乗法の直線で次の値を予測する（データが3点未満なら予測しない）。"""
    points = [(index, value) for index, value in enumerate(values) if value is not None]
    if len(points) < 3:
        return None
    n = len(points)
    mean_x = sum(x for x, _ in points) / n
    mean_y = sum(y for _, y in points) / n
    denominator = sum((x - mean_x) ** 2 for x, _ in points)
    slope = 0.0 if denominator == 0 else sum((x - mean_x) * (y - mean_y) for x, y in points) / denominator
    intercept = mean_y - slope * mean_x
    return max(0.0, intercept + slope * len(values))


def overview(repo: PayrollRepository, year_month: str, months: int = 6) -> dict:
    month_list = previous_months(year_month, months)
    employees = repo.employees()
    series = []
    employee_rows = []
    per_employee: dict[str, list[int]] = {e.employee_id: [] for e in employees}

    for month in month_list:
        overtime_total = 0
        work_total = 0
        for employee in employees:
            terms = repo.terms(employee.employee_id)
            records = repo.work_records(employee.employee_id, month)
            c = classify_records(records, terms.standard_daily_minutes, terms.standard_weekly_minutes)
            overtime_total += c.overtime_minutes
            work_total += c.regular_minutes + c.overtime_minutes + c.holiday_minutes
            per_employee[employee.employee_id].append(c.overtime_minutes)
        results = repo.payroll_results(month)
        gross = sum((r.gross_pay for r in results), Decimal("0"))
        series.append({
            "year_month": month,
            "overtime_hours": round(overtime_total / 60, 1),
            "work_hours": round(work_total / 60, 1),
            "payroll_gross": int(gross) if results else None,
            "payroll_count": len(results),
        })

    for employee in employees:
        values = per_employee[employee.employee_id]
        current = values[-1] if values else 0
        level = "over" if current >= OVERTIME_LIMIT_MINUTES else "warning" if current >= OVERTIME_WARNING_MINUTES else "ok"
        forecast = linear_forecast([v / 60 for v in values])
        employee_rows.append({
            "employee_id": employee.employee_id,
            "name": employee.name,
            "overtime_hours": round(current / 60, 1),
            "level": level,
            "forecast_next_hours": None if forecast is None else round(forecast, 1),
        })
    employee_rows.sort(key=lambda row: row["overtime_hours"], reverse=True)

    gross_forecast = linear_forecast([s["payroll_gross"] for s in series])  # type: ignore[misc]
    overtime_forecast = linear_forecast([s["overtime_hours"] for s in series])
    return {
        "year_month": year_month,
        "employee_count": len(employees),
        "series": series,
        "employees": employee_rows,
        "forecast": {
            "year_month": next_month(year_month),
            "payroll_gross": None if gross_forecast is None else int(round(gross_forecast, -3)),
            "overtime_hours": None if overtime_forecast is None else round(overtime_forecast, 1),
            "method": "直近の月の推移に直線を当てはめた簡易予測（最小二乗法）",
        },
        "limits": {"overtime_limit_hours": OVERTIME_LIMIT_MINUTES / 60,
                   "overtime_warning_hours": OVERTIME_WARNING_MINUTES / 60},
    }
