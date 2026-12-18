"""デモ用のサンプルデータを作成する（架空の会社・従業員）。

使い方:
    python -m scripts.seed_demo            # data/demo.sqlite3 を作り直す
    python -m scripts.seed_demo --db data/payroll.sqlite3 --force

作成されるログイン（デモ専用。公開環境では使わないでください）:
    管理者  admin  / demo1234
    従業員  e1001  / demo1234
"""
from __future__ import annotations

import argparse
import random
import sys
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from models.allowance import Allowance  # noqa: E402
from models.break_record import BreakRecord  # noqa: E402
from models.company import Company  # noqa: E402
from models.employee import Employee  # noqa: E402
from models.employment import EmploymentTerms  # noqa: E402
from models.leave_request import LeaveRequest  # noqa: E402
from models.shifts import Shift  # noqa: E402
from models.transportation import Transportation  # noqa: E402
from models.user import User  # noqa: E402
from models.work_record import WorkRecord  # noqa: E402
from services.analytics_service import previous_months  # noqa: E402
from services.auth_service import hash_password  # noqa: E402
from services.payroll_runner import run_payroll  # noqa: E402
from services.storage import PayrollRepository  # noqa: E402
from webapp.config import BASE_DIR  # noqa: E402

DEMO_PASSWORD = "demo1234"

EMPLOYEES = [
    # 社員番号, 氏名, 雇用形態, 賃金形態, 月給/時給, 週時間, 週日数, 生年月日, 標準報酬, 残業傾向(分/日)
    ("E1001", "山田 太郎", "正社員", "月給", "280000", "40", 5, date(1985, 4, 12), "300000", 70),
    ("E1002", "佐藤 花子", "正社員", "月給", "240000", "40", 5, date(1996, 9, 3), "240000", 25),
    ("E1003", "鈴木 一郎", "契約社員", "月給", "220000", "40", 5, date(1990, 1, 20), "220000", 120),
    ("E1004", "高橋 美咲", "パート", "時給", "1300", "24", 4, date(2001, 6, 8), "0", 0),
]


def month_days(year_month: str) -> list[date]:
    year, month = (int(p) for p in year_month.split("-"))
    day = date(year, month, 1)
    days = []
    while day.month == month:
        days.append(day)
        day += timedelta(days=1)
    return days


def seed(db: Path, end_month: str, months: int) -> None:
    rng = random.Random(42)
    repo = PayrollRepository(db)
    repo.save_company(Company("サンプル株式会社", "東京都千代田区丸の内1-1-1（架空）", "代表 太郎"))
    repo.save_user(User("admin", hash_password(DEMO_PASSWORD), "admin"))

    month_list = previous_months(end_month, months)
    for emp_id, name, etype, pay_type, pay, hours, days, birth, standard, overtime in EMPLOYEES:
        is_hourly = pay_type == "時給"
        repo.save_employee(Employee(
            emp_id, name, etype, date(2022, 4, 1), pay_type,  # type: ignore[arg-type]
            hourly_rate=Decimal(pay) if is_hourly else Decimal("0"),
            monthly_salary=Decimal("0") if is_hourly else Decimal(pay),
            weekly_hours=Decimal(hours), weekly_days=days, workplace_size=30, birth_date=birth,
            standard_monthly_remuneration=Decimal(standard), dependents=1 if emp_id == "E1001" else 0,
            resident_tax_monthly=Decimal("0") if is_hourly else Decimal("12000"),
        ))
        repo.save_terms(EmploymentTerms(emp_id, monthly_hourly_divisor=Decimal("0") if is_hourly else Decimal("160")))
        repo.save_user(User(emp_id.lower(), hash_password(DEMO_PASSWORD), "employee", emp_id))

        for index, month in enumerate(month_list):
            trend = 1 + index * 0.12  # 月を追うごとに残業が少し増える
            workdays = [d for d in month_days(month) if d.weekday() < (4 if is_hourly else 5)]
            for day in workdays:
                if rng.random() < 0.05:
                    continue  # たまに休み
                start = 9 * 60 + rng.choice([0, 0, 0, 5, 10])
                length = (6 * 60 if is_hourly else 8 * 60 + 60) + int(overtime * trend * rng.uniform(0.3, 1.7))
                breaks = [BreakRecord(12 * 60, 13 * 60)] if length > 6 * 60 else []
                repo.save_work_record(WorkRecord(emp_id, day, start, (start + length) % 1440, breaks=breaks,
                                                 break_total_minutes=sum(b.minutes for b in breaks)))
                if month == end_month:
                    repo.save_shift(Shift(emp_id, day, 9 * 60, 18 * 60 if not is_hourly else 15 * 60, 60, "", True))
            allowances = [Allowance("資格手当", Decimal("10000"))] if emp_id == "E1001" else []
            transport = (Transportation("日額", Decimal("800"), len(workdays)) if is_hourly
                         else Transportation("月額固定", Decimal("14000")))
            repo.save_monthly_inputs(emp_id, month, allowances, [], transport)

    # 当月以外は確定、当月の前月は計算済、当月は未計算
    for month in month_list[:-1]:
        for employee in repo.employees():
            result = run_payroll(repo, employee.employee_id, month)
            result.finalized = month != month_list[-2]
            repo.save_payroll_result(result)

    today = date.fromisoformat(f"{end_month}-01")
    repo.save_leave_request(LeaveRequest("E1002", today + timedelta(days=20), "私用のため"))
    repo.save_leave_request(LeaveRequest("E1001", today + timedelta(days=25), "通院"))
    approved = repo.save_leave_request(LeaveRequest("E1001", today - timedelta(days=40), "家族旅行"))
    repo.update_leave_status(approved.request_id, "承認")  # type: ignore[arg-type]


def main() -> int:
    parser = argparse.ArgumentParser(description="デモデータを作成します。")
    parser.add_argument("--db", type=Path, default=BASE_DIR / "data" / "demo.sqlite3")
    parser.add_argument("--month", default=date.today().strftime("%Y-%m"), help="最新の月（YYYY-MM）")
    parser.add_argument("--months", type=int, default=6)
    parser.add_argument("--force", action="store_true", help="既存のDBファイルを削除して作り直す")
    args = parser.parse_args()

    if args.db.exists():
        if not args.force and args.db.name != "demo.sqlite3":
            print(f"{args.db} はすでにあります。上書きする場合は --force を付けてください。")
            return 1
        args.db.unlink()
    seed(args.db, args.month, args.months)
    print(f"デモデータを作成しました: {args.db}")
    print(f"  管理者: admin / {DEMO_PASSWORD}")
    print(f"  従業員: e1001 / {DEMO_PASSWORD}")
    print(f"起動例: PAYROLL_DB={args.db} uvicorn webapp.main:app --reload")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
