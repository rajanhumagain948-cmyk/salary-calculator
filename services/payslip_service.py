"""給与明細（テキスト / PDF）。"""
from __future__ import annotations

from io import BytesIO
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.pdfgen import canvas

from models.employee import Employee
from models.payroll import PayrollResult
from services.time_service import format_minutes

FONT = "HeiseiKakuGo-W5"


def render_text(employee: Employee, result: PayrollResult) -> str:
    c = result.classification
    lines = ["給与明細書", result.company_name, f"氏名: {employee.name}  社員番号: {employee.employee_id}  対象年月: {result.year_month}", "",
             "【勤怠】", f"出勤時間: {format_minutes(c.regular_minutes + c.overtime_minutes + c.holiday_minutes)}",
             f"時間外: {format_minutes(c.overtime_minutes)}  深夜: {format_minutes(c.night_minutes + c.overtime_night_minutes + c.holiday_night_minutes)}  休日: {format_minutes(c.holiday_minutes)}", "", "【支給】"]
    lines += [f"{k}: {v:,.0f}円" for k, v in result.payments.items() if v]
    lines += [f"総支給額: {result.gross_pay:,.0f}円", "", "【控除】"]
    lines += [f"{k}: {v:,.0f}円" for k, v in result.deductions.items() if v]
    lines += [f"控除合計: {result.total_deductions:,.0f}円", "", f"差引支給額: {result.net_pay:,.0f}円"]
    return "\n".join(lines)


def _draw_section(page: canvas.Canvas, x: float, y: float, width: float, title: str,
                  rows: list[tuple[str, str]], total: tuple[str, str] | None) -> float:
    page.setFillColor(colors.HexColor("#eef1ff"))
    page.rect(x, y - 20, width, 20, stroke=0, fill=1)
    page.setFillColor(colors.HexColor("#1f2a44"))
    page.setFont(FONT, 10)
    page.drawString(x + 8, y - 14, title)
    y -= 20
    page.setFont(FONT, 9)
    for label, value in rows:
        y -= 17
        page.setFillColor(colors.black)
        page.drawString(x + 8, y + 5, label)
        page.drawRightString(x + width - 8, y + 5, value)
        page.setStrokeColor(colors.HexColor("#e1e4ea"))
        page.line(x, y, x + width, y)
    if total:
        y -= 19
        page.setFont(FONT, 10)
        page.drawString(x + 8, y + 6, total[0])
        page.drawRightString(x + width - 8, y + 6, total[1])
    return y


def payslip_pdf_bytes(employee: Employee, result: PayrollResult) -> bytes:
    pdfmetrics.registerFont(UnicodeCIDFont(FONT))
    buffer = BytesIO()
    page = canvas.Canvas(buffer, pagesize=A4)
    width, height = A4
    left, right = 48, width - 48
    year, month = result.year_month.split("-")

    page.setFont(FONT, 18)
    page.drawString(left, height - 64, f"給与明細書　{year}年{int(month)}月分")
    page.setFont(FONT, 10)
    page.drawRightString(right, height - 64, result.company_name)
    page.drawString(left, height - 88, f"社員番号 {employee.employee_id}　　氏名 {employee.name} 様")
    if not result.finalized:
        page.setFillColor(colors.red)
        page.drawRightString(right, height - 88, "未確定")
        page.setFillColor(colors.black)

    c = result.classification
    column = (right - left - 16) / 2
    top = height - 110
    time_rows = [
        ("所定内", format_minutes(c.regular_minutes)),
        ("時間外", format_minutes(c.overtime_minutes)),
        ("深夜", format_minutes(c.night_minutes + c.overtime_night_minutes + c.holiday_night_minutes)),
        ("休日", format_minutes(c.holiday_minutes)),
    ]
    y_time = _draw_section(page, left, top, right - left, "勤怠", time_rows, None)

    top = y_time - 16
    payments = [(k, f"{v:,.0f}円") for k, v in result.payments.items() if v]
    deductions = [(k, f"{v:,.0f}円") for k, v in result.deductions.items() if v]
    y1 = _draw_section(page, left, top, column, "支給", payments, ("総支給額", f"{result.gross_pay:,.0f}円"))
    y2 = _draw_section(page, left + column + 16, top, column, "控除", deductions,
                       ("控除合計", f"{result.total_deductions:,.0f}円"))

    y = min(y1, y2) - 30
    page.setFillColor(colors.HexColor("#1f2a44"))
    page.rect(left, y - 8, right - left, 30, stroke=0, fill=1)
    page.setFillColor(colors.white)
    page.setFont(FONT, 13)
    page.drawString(left + 10, y + 2, "差引支給額")
    page.drawRightString(right - 10, y + 2, f"{result.net_pay:,.0f}円")
    page.save()
    return buffer.getvalue()


def export_pdf(employee: Employee, result: PayrollResult, path: Path) -> None:
    path.write_bytes(payslip_pdf_bytes(employee, result))
