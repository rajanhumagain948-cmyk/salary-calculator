from __future__ import annotations
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from models.allowance import Allowance
from models.deduction import OtherDeduction
from models.employee import Employee
from models.employment import EmploymentTerms
from models.payroll import InsuranceResult, PayrollResult
from models.transportation import Transportation
from models.work_record import WorkRecord
from services.allowance_service import validate_allowances
from services.attendance_service import validate_work_record
from services.insurance_service import calculate_insurance, eligible_for_social_insurance, pension_standard_from_health, standard_monthly_from_wage
from services.overtime_service import classify_records
from services.rule_service import ROOT as RULES_ROOT, load_rule
from services.tax_service import calculate_income_tax

def yen(value: Decimal) -> Decimal:
    return value.quantize(Decimal("1"), rounding=ROUND_HALF_UP)

def _money_for_minutes(rate: Decimal, minutes: int, premium: Decimal) -> Decimal:
    return yen(rate * Decimal(minutes) / Decimal(60) * premium)

def calculate_payroll(employee: Employee, terms: EmploymentTerms, records: list[WorkRecord],
                      allowances: list[Allowance], transport: Transportation,
                      other_deductions: list[OtherDeduction], year_month: str) -> PayrollResult:
    if employee.hourly_rate < 0 or employee.monthly_salary < 0:
        raise ValueError("時給・月給は0円以上で入力してください。")
    if employee.resident_tax_monthly < 0:
        raise ValueError("住民税は0円以上で入力してください。")
    year = int(year_month[:4])
    labor = load_rule(year, "labor")
    insurance_rules = load_rule(year, "insurance")
    warnings = [warning for record in records for warning in validate_work_record(record)]
    warnings.extend(validate_allowances(allowances))
    classes = classify_records(records, terms.standard_daily_minutes, terms.standard_weekly_minutes)
    result = PayrollResult(employee.employee_id, year_month, classes, warnings=warnings)
    if terms.overtime_method == "固定残業代方式":
        if terms.fixed_overtime_amount <= 0 or terms.fixed_overtime_minutes <= 0:
            result.blocking_issues.append("固定残業代方式では、固定残業代と固定残業時間の両方を0より大きく設定してください。")
    rate = employee.hourly_rate
    if employee.pay_type == "時給":
        result.payments["基本給"] = _money_for_minutes(rate, classes.regular_minutes, Decimal("1"))
    else:
        result.payments["基本給"] = yen(employee.monthly_salary)
        if terms.monthly_hourly_divisor <= 0:
            result.blocking_issues.append("月給者の時間単価の基礎となる月平均所定労働時間を設定してください。")
        else:
            rate = employee.monthly_salary / terms.monthly_hourly_divisor
    ot_premium = Decimal(str(labor["premiums"]["overtime"]))
    night_extra = Decimal(str(labor["premiums"]["night_extra"]))
    holiday_premium = Decimal(str(labor["premiums"]["holiday"]))
    over_60_extra = Decimal(str(labor["premiums"].get("overtime_over_60_extra", 0)))
    normal_night = classes.regular_night_minutes
    overtime_total = classes.overtime_minutes
    overtime_night = classes.overtime_night_minutes
    if terms.overtime_method == "固定残業代方式":
        result.payments["固定残業代"] = yen(terms.fixed_overtime_amount)
        total = overtime_total
        excess = max(0, total - terms.fixed_overtime_minutes)
        # Fixed amount is assumed to cover ordinary overtime only; night premium is always added.
        fixed_remaining_after_day = max(0, terms.fixed_overtime_minutes - (overtime_total - overtime_night))
        covered_night = min(overtime_night, fixed_remaining_after_day)
        excess_night = overtime_night - covered_night
        excess_day = max(0, excess - excess_night)
        if excess_day:
            result.payments["固定残業超過分"] = _money_for_minutes(rate, excess_day, ot_premium)
        if covered_night:
            result.payments["固定残業内深夜加算"] = _money_for_minutes(rate, covered_night, night_extra)
        if excess_night:
            result.payments["固定残業超過深夜分"] = _money_for_minutes(rate, excess_night, ot_premium + night_extra)
    else:
        result.payments["時間外手当"] = _money_for_minutes(rate, overtime_total - overtime_night, ot_premium)
        result.payments["時間外＋深夜手当"] = _money_for_minutes(rate, overtime_night, ot_premium + night_extra)
    result.payments["深夜手当"] = _money_for_minutes(rate, normal_night, night_extra)
    result.payments["休日手当"] = _money_for_minutes(rate, classes.holiday_minutes, holiday_premium)
    result.payments["休日＋深夜手当"] = _money_for_minutes(rate, classes.holiday_night_minutes, night_extra)
    if classes.overtime_over_60_minutes:
        result.payments["月60時間超加算"] = _money_for_minutes(rate, classes.overtime_over_60_minutes, over_60_extra)
    for allowance in allowances:
        result.payments[allowance.name] = result.payments.get(allowance.name, Decimal("0")) + yen(allowance.amount)
    result.payments["交通費"] = yen(transport.amount)
    grade_rules = load_rule(year, "standard_remuneration")
    standard = employee.standard_monthly_remuneration
    valid_grades = {Decimal(item["monthly"]) for item in grade_rules["health"]}
    socially_insured = eligible_for_social_insurance(employee, insurance_rules)
    if standard <= 0:
        standard = standard_monthly_from_wage(result.gross_pay, grade_rules["health"])
        if socially_insured:
            result.warnings.append(
                f"標準報酬月額が未登録のため、今月の総支給額から等級表で仮に {standard:,.0f}円 としました。"
                "資格取得時・定時決定の標準報酬月額を従業員情報に登録してください。"
            )
    elif socially_insured and standard not in valid_grades:
        corrected = standard_monthly_from_wage(standard, grade_rules["health"])
        result.warnings.append(f"標準報酬月額 {standard:,.0f}円 は等級表にない金額のため、{corrected:,.0f}円 として計算しました。")
        standard = corrected
    pension_standard = pension_standard_from_health(standard, grade_rules["pension"])
    year_value, month_value = (int(part) for part in year_month.split("-"))
    if year_month < insurance_rules.get("health_rate_effective_from", "0000-00"):
        result.warnings.append(
            f"{year_month} は令和8年度の健康保険・介護保険料率の適用前（{insurance_rules['health_rate_effective_from']}分から）です。前年度の料率を確認してください。"
        )
    try:
        ins = calculate_insurance(employee, standard, insurance_rules, date(year_value, month_value, 1),
                                  wage_total=result.gross_pay, pension_standard=pension_standard)
    except ValueError as error:
        result.blocking_issues.append(str(error))
        ins = InsuranceResult()
    result.deductions.update({
        "健康保険": ins.health, "介護保険": ins.nursing, "子ども・子育て支援金": ins.child_support,
        "厚生年金": ins.pension, "雇用保険": ins.employment,
    })
    social_total = sum((ins.health, ins.nursing, ins.child_support, ins.pension, ins.employment), Decimal("0"))
    taxable = result.gross_pay - social_total
    if not transport.taxable:
        taxable -= transport.amount
    taxable -= sum((item.amount for item in allowances if not item.taxable), Decimal("0"))
    tax_rules = load_rule(year, "tax")
    try:
        table = RULES_ROOT / str(year) / tax_rules.get("monthly_table_csv", "monthly_tax_table.csv")
        tax, method = calculate_income_tax(taxable, employee.dependents, employee.tax_category, table,
                                           tax_rules.get("computer_method"))
        result.deductions["所得税"] = tax
        result.notes.append(f"所得税は{method}で計算しました（社会保険料等控除後の課税対象額 {taxable:,.0f}円）。")
    except (FileNotFoundError, ValueError) as error:
        result.deductions["所得税"] = Decimal("0")
        result.warnings.append(f"所得税は未計算: {error}")
        result.blocking_issues.append("所得税を計算できません。国税庁の月額表CSVを登録してください。")
    if employee.resident_tax_method == "特別徴収":
        result.deductions["住民税"] = yen(employee.resident_tax_monthly)
    for item in other_deductions:
        if item.amount < 0:
            raise ValueError(f"{item.name}は0円以上で入力してください。")
        result.deductions[item.name] = result.deductions.get(item.name, Decimal("0")) + yen(item.amount)
    return result
