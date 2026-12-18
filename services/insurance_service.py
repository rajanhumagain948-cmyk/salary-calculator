"""社会保険料・雇用保険料の計算。

- 健康保険・介護保険・厚生年金・子ども・子育て支援金は「標準報酬月額」×料率
- 雇用保険はその月に実際に支払った賃金の総額（通勤手当を含む）×料率
- 本人負担分の端数は「50銭以下切り捨て、50銭超切り上げ」（給与から控除する場合の原則）
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal, ROUND_HALF_DOWN

from models.employee import Employee
from models.payroll import InsuranceResult


def deduction_yen(value: Decimal) -> Decimal:
    """給与から控除する保険料の端数処理: 50銭以下は切り捨て、50銭を超えたら切り上げ。"""
    return value.quantize(Decimal("1"), rounding=ROUND_HALF_DOWN)


def _rate(value: object) -> Decimal:
    return Decimal(str(value))


def eligible_for_social_insurance(employee: Employee, rules: dict) -> bool:
    condition = rules["social_eligibility"]
    regular_ratio = _rate(condition["weekly_hours_ratio"])
    regular_hours = _rate(condition["regular_weekly_hours"])
    short_worker = (employee.weekly_hours >= _rate(condition["short_worker_weekly_hours"])
                    and employee.workplace_size >= condition["minimum_workplace_size"]
                    and not employee.is_student)
    return employee.weekly_hours >= regular_hours * regular_ratio or short_worker


def eligible_for_employment(employee: Employee, rules: dict) -> bool:
    return (employee.weekly_hours >= _rate(rules["employment_eligibility"]["weekly_hours"])
            and (employee.contract_months is None
                 or employee.contract_months >= rules["employment_eligibility"]["contract_months"]))


def standard_monthly_from_wage(wage: Decimal, grades: list[dict]) -> Decimal:
    """報酬月額を等級表に当てはめて標準報酬月額を求める。"""
    selected = grades[0]
    for grade in grades:
        if wage >= grade["lower"]:
            selected = grade
    return Decimal(selected["monthly"])


def pension_standard_from_health(health_standard: Decimal, pension_grades: list[dict]) -> Decimal:
    """厚生年金の標準報酬月額（下限・上限で健康保険と異なる）。"""
    lowest = Decimal(pension_grades[0]["monthly"])
    highest = Decimal(pension_grades[-1]["monthly"])
    return min(max(health_standard, lowest), highest)


def employment_rate_for(rules: dict, year_month: str) -> Decimal:
    rate = Decimal("0")
    for period in rules["employment_employee_rate_periods"]:
        if year_month >= period["from"]:
            rate = _rate(period["rate"])
    return rate


def age_on(birth_date: date | None, target: date) -> int | None:
    if birth_date is None:
        return None
    return target.year - birth_date.year - ((target.month, target.day) < (birth_date.month, birth_date.day))


def calculate_insurance(employee: Employee, standard_monthly: Decimal, rules: dict,
                        as_of: date | None = None, wage_total: Decimal | None = None,
                        pension_standard: Decimal | None = None) -> InsuranceResult:
    """本人負担の保険料を計算する。

    standard_monthly: 健康保険の標準報酬月額
    wage_total: 雇用保険の計算に使うその月の賃金総額（省略時は standard_monthly）
    pension_standard: 厚生年金の標準報酬月額（省略時は standard_monthly）
    """
    target = as_of or date.today()
    year_month = target.strftime("%Y-%m")
    social = eligible_for_social_insurance(employee, rules)
    employment = eligible_for_employment(employee, rules)
    result = InsuranceResult(health_enrolled=social, pension_enrolled=social, employment_enrolled=employment)

    if social:
        rates = rules["health_rate_by_prefecture"]
        if employee.prefecture not in rates:
            raise ValueError(f"都道府県「{employee.prefecture}」の健康保険料率が登録されていません。")
        health_rate = _rate(rates[employee.prefecture])
        age = age_on(employee.birth_date, target)
        nursing = age is not None and rules["nursing_age_min"] <= age < rules["nursing_age_max"]
        nursing_rate = _rate(rules["nursing_rate"]) if nursing else Decimal("0")

        # 介護保険の対象者は「健康保険料率＋介護保険料率」でまとめて計算し、介護分を内訳として分ける
        combined = deduction_yen(standard_monthly * (health_rate + nursing_rate) / 2)
        result.nursing = deduction_yen(standard_monthly * nursing_rate / 2)
        result.health = combined - result.nursing

        if year_month >= rules.get("child_support_effective_from", "9999-99"):
            result.child_support = deduction_yen(standard_monthly * _rate(rules["child_support_rate"]) / 2)

        pension_base = pension_standard if pension_standard is not None else standard_monthly
        result.pension = deduction_yen(pension_base * _rate(rules["pension_rate"]) / 2)

    if employment:
        base = wage_total if wage_total is not None else standard_monthly
        result.employment = deduction_yen(base * employment_rate_for(rules, year_month))
    return result
