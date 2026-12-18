"""Web API のテスト（ログイン・権限・給与計算〜確定〜明細）。"""
from tests.conftest import login
from models.work_record import WorkRecord
from datetime import date


def test_login_and_me(client):
    assert client.get("/me").status_code == 401
    assert client.post("/login", data={"username": "admin", "password": "wrong"}).status_code == 401
    login(client, "admin")
    assert client.get("/me").json()["role"] == "admin"


def test_tampered_cookie_is_rejected(client):
    client.cookies.set("salary_session", "forged-token")
    assert client.get("/me").status_code == 401


def test_inactive_user_session_is_rejected(client, repo):
    login(client, "e1")
    user = repo.user("e1")
    user.active = False
    repo.save_user(user)
    assert client.get("/me").status_code == 401


def test_employee_cannot_use_admin_api(client):
    login(client, "e1")
    assert client.get("/employees").status_code == 403
    assert client.post("/payroll/2026-12/E1/calculate").status_code == 403
    assert client.get("/users").status_code == 403


def test_employee_sees_only_own_attendance(client, repo):
    repo.save_work_record(WorkRecord("E2", date(2026, 12, 1), 540, 1080, break_total_minutes=60))
    login(client, "e1")
    # employee_id=E2 を指定しても自分（E1）のデータしか返らない
    assert client.get("/attendance/2026-12", params={"employee_id": "E2"}).json() == []


def test_payroll_flow_calculate_finalize_and_payslip(client, repo):
    for day in range(1, 6):
        repo.save_work_record(WorkRecord("E1", date(2026, 12, day), 9 * 60, 19 * 60, break_total_minutes=60))
    login(client, "admin")
    saved = client.put("/payroll/2026-12/E1/inputs", json={
        "allowances": [{"name": "資格手当", "amount": "10000", "taxable": True}],
        "deductions": [],
        "transport": {"method": "月額固定", "unit_amount": "12000", "attendance_days": 0, "taxable": False},
    })
    assert saved.status_code == 200, saved.text

    result = client.post("/payroll/2026-12/E1/calculate").json()
    assert result["payments"]["時間外手当"] == "8125"  # 1,300円 × 5時間 × 1.25
    assert result["payments"]["交通費"] == "12000"
    assert result["deductions"]["雇用保険"] == "1191"  # 総支給 238,125 × 0.5% = 1,190.625
    assert result["finalized"] is False

    # 確定前は社員から見えない
    client.post("/logout")
    login(client, "e1")
    assert client.get("/payroll/2026-12/E1").status_code == 404

    client.post("/logout")
    login(client, "admin")
    assert client.post("/payroll/2026-12/E1/finalize").json()["finalized"] is True
    # 確定後は勤怠・月次入力・再計算を変更できない
    assert client.post("/attendance", data={"employee_id": "E1", "work_date": "2026-12-10",
                                            "start_minute": 540, "end_minute": 1080}).status_code == 409
    assert client.post("/payroll/2026-12/E1/calculate").status_code == 409

    client.post("/logout")
    login(client, "e1")
    assert client.get("/my/payslips").json()[0]["year_month"] == "2026-12"
    pdf = client.get("/payroll/2026-12/E1/payslip.pdf")
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")
    assert client.get("/payroll/2026-12/E2/payslip.pdf").status_code == 403


def test_finalize_is_blocked_when_there_are_issues(client, repo):
    from models.employment import EmploymentTerms
    from decimal import Decimal

    repo.save_terms(EmploymentTerms("E1", monthly_hourly_divisor=Decimal("0")))
    login(client, "admin")
    response = client.post("/payroll/2026-12/E1/finalize")
    assert response.status_code == 422
    assert response.json()["detail"]["blocking_issues"]


def test_admin_creates_employee_account(client):
    login(client, "admin")
    assert client.post("/users", data={"username": "short", "password": "123", "role": "employee",
                                       "employee_id": "E2"}).status_code == 400
    assert client.post("/users", data={"username": "nobody", "password": "password123", "role": "employee",
                                       "employee_id": "NOPE"}).status_code == 400
    assert client.post("/users", data={"username": "hanako", "password": "password123", "role": "employee",
                                       "employee_id": "E2"}).status_code == 200
    client.post("/logout")
    login(client, "hanako")
    assert client.get("/me").json()["employee_id"] == "E2"


def test_leave_request_and_approval(client):
    login(client, "e1")
    assert client.post("/leave", data={"leave_date": "2026-12-24", "reason": "私用"}).status_code == 200
    assert client.post("/leave", data={"leave_date": "2026-12-24"}).status_code == 409
    client.post("/logout")
    login(client, "admin")
    pending = client.get("/leave", params={"status": "申請中"}).json()
    assert len(pending) == 1
    assert client.post(f"/leave/{pending[0]['request_id']}/status", data={"status": "承認"}).status_code == 200
    client.post("/logout")
    login(client, "e1")
    mine = client.get("/leave/mine").json()
    assert mine["requests"][0]["status"] == "承認"
    assert mine["summary"] is not None


def test_analytics_overview(client, repo):
    repo.save_work_record(WorkRecord("E1", date(2026, 12, 1), 9 * 60, 23 * 60, break_total_minutes=60))
    login(client, "admin")
    data = client.get("/analytics/overview", params={"year_month": "2026-12"}).json()
    assert data["series"][-1]["overtime_hours"] == 5.0
    assert data["employees"][0]["employee_id"] == "E1"
