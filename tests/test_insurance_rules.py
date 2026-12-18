"""社会保険・雇用保険・標準報酬月額・所得税（電算機特例）のテスト。"""
from datetime import date
from decimal import Decimal

from models.employee import Employee
from services.insurance_service import (calculate_insurance, deduction_yen, pension_standard_from_health,
                                        standard_monthly_from_wage)
from services.rule_service import load_rule
from services.tax_service import calculate_income_tax_by_computer_method

RULES = load_rule(2026, "insurance")
GRADES = load_rule(2026, "standard_remuneration")


def full_time(**kwargs) -> Employee:
    return Employee("E", "A", "正社員", date(2026, 4, 1), "月給", weekly_hours=Decimal("40"), **kwargs)


def test_fifty_sen_rule_rounds_down_at_exactly_half():
    assert deduction_yen(Decimal("100.50")) == 100
    assert deduction_yen(Decimal("100.51")) == 101
    assert deduction_yen(Decimal("100.49")) == 100


def test_standard_monthly_grade_lookup():
    health = GRADES["health"]
    assert standard_monthly_from_wage(Decimal("50000"), health) == 58000
    assert standard_monthly_from_wage(Decimal("249999"), health) == 240000
    assert standard_monthly_from_wage(Decimal("250000"), health) == 260000
    assert standard_monthly_from_wage(Decimal("5000000"), health) == 1390000


def test_pension_standard_has_its_own_floor_and_ceiling():
    pension = GRADES["pension"]
    assert pension_standard_from_health(Decimal("58000"), pension) == 88000
    assert pension_standard_from_health(Decimal("260000"), pension) == 260000
    assert pension_standard_from_health(Decimal("1390000"), pension) == 650000


def test_employment_insurance_uses_actual_wages_and_fiscal_year_rate():
    employee = full_time()
    april = calculate_insurance(employee, Decimal("200000"), RULES, date(2026, 4, 1), wage_total=Decimal("231000"))
    assert april.employment == 1155  # 231,000 × 0.5%
    march = calculate_insurance(employee, Decimal("200000"), RULES, date(2026, 3, 1), wage_total=Decimal("231000"))
    assert march.employment == 1270  # 231,000 × 0.55% = 1,270.5 → 50銭以下切り捨て


def test_nursing_and_child_support():
    over_40 = full_time(birth_date=date(1980, 1, 1))
    result = calculate_insurance(over_40, Decimal("300000"), RULES, date(2026, 12, 1))
    assert result.health + result.nursing == 17205  # 300,000 × (9.85% + 1.62%) ÷ 2
    assert result.nursing == 2430
    assert result.child_support == 345             # 300,000 × 0.23% ÷ 2
    assert result.pension == 27450
    before_april = calculate_insurance(over_40, Decimal("300000"), RULES, date(2026, 3, 1))
    assert before_april.child_support == 0


def test_unknown_prefecture_is_an_error_not_a_silent_tokyo_rate():
    try:
        calculate_insurance(full_time(prefecture="架空県"), Decimal("200000"), RULES, date(2026, 5, 1))
    except ValueError as error:
        assert "架空県" in str(error)
    else:
        raise AssertionError("ValueError expected")


def test_income_tax_computer_method_2026():
    method = load_rule(2026, "tax")["computer_method"]
    assert calculate_income_tax_by_computer_method(Decimal("200000"), 0, method) == 4340
    assert calculate_income_tax_by_computer_method(Decimal("200000"), 1, method) == 2720
    assert calculate_income_tax_by_computer_method(Decimal("88000"), 0, method) == 0
