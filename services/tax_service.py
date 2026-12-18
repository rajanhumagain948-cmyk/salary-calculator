"""源泉所得税の計算。

1. rules/<年>/monthly_tax_table.csv（国税庁の月額表を整形したもの）があれば、それを使う
2. 無い場合、甲欄は「月額表の甲欄を適用する給与等に対する税額の電算機計算の特例」で計算する
3. 乙欄は月額表が必要なので、CSVが無ければエラーにする
"""
from __future__ import annotations

import csv
from decimal import Decimal, ROUND_CEILING, ROUND_HALF_UP
from pathlib import Path


def calculate_income_tax_from_table(taxable_after_social: Decimal, dependents: int, category: str,
                                    table_path: Path) -> Decimal:
    """月額表CSV（lower,upper,category,dependents,tax）を引く。"""
    amount = int(taxable_after_social)
    with table_path.open(encoding="utf-8-sig", newline="") as file:
        for row in csv.DictReader(file):
            if (row["category"] == category and int(row["dependents"]) == dependents
                    and int(row["lower"]) <= amount < int(row["upper"])):
                return Decimal(row["tax"])
    raise ValueError("所得税表に該当する行がありません。")


def _bracket(amount: Decimal, brackets: list[dict]) -> dict:
    for item in brackets:
        if item["upper"] is None or amount <= item["upper"]:
            return item
    return brackets[-1]


def calculate_income_tax_by_computer_method(taxable_after_social: Decimal, dependents: int,
                                            method: dict) -> Decimal:
    """電算機計算の特例（甲欄のみ）。"""
    a = taxable_after_social.quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    if a <= 0:
        return Decimal("0")
    step = _bracket(a, method["employment_income_deduction"])
    income_deduction = (a * Decimal(str(step["rate"])) + step["add"]).quantize(Decimal("1"), rounding=ROUND_CEILING)
    dependent_deduction = Decimal(method["dependent_deduction_per_person"]) * dependents
    basic = Decimal(_bracket(a, method["basic_deduction"])["amount"])
    b = a - income_deduction - dependent_deduction - basic
    if b <= 0:
        return Decimal("0")
    bracket = _bracket(b, method["tax_brackets"])
    tax = b * Decimal(str(bracket["rate"])) - bracket["minus"]
    # 10円未満の端数は四捨五入
    return max(Decimal("0"), (tax / 10).quantize(Decimal("1"), rounding=ROUND_HALF_UP) * 10)


def calculate_income_tax(taxable_after_social: Decimal, dependents: int, category: str, table_path: Path,
                         computer_method: dict | None = None) -> tuple[Decimal, str]:
    """(税額, 計算方法の説明) を返す。"""
    if table_path.exists():
        return calculate_income_tax_from_table(taxable_after_social, dependents, category, table_path), "月額表"
    if category == "甲" and computer_method:
        return calculate_income_tax_by_computer_method(taxable_after_social, dependents, computer_method), "電算機計算の特例"
    raise FileNotFoundError("乙欄の計算には国税庁の源泉徴収税額表（月額表）CSVを rules/<年> に取り込んでください。")
