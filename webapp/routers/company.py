"""会社情報・ログインアカウント・監査ログ（管理者向け設定）。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Form, HTTPException

from models.company import Company
from models.user import User
from services.auth_service import hash_password
from services.storage import PayrollRepository
from webapp.deps import get_repo, normalize_input, require_admin, require_user

router = APIRouter(tags=["settings"])

MIN_PASSWORD_LENGTH = 8


def company_to_dict(company: Company) -> dict:
    return {"name": company.name, "address": company.address, "representative": company.representative}


@router.get("/company")
def company_info(_: User = Depends(require_user), repo: PayrollRepository = Depends(get_repo)):
    return company_to_dict(repo.company())


@router.put("/company")
def update_company(name: str = Form(...), address: str = Form(""), representative: str = Form(""),
                   _: User = Depends(require_admin), repo: PayrollRepository = Depends(get_repo)):
    name = name.strip()
    if not name:
        raise HTTPException(status_code=400, detail="company name is required")
    company = Company(name=name, address=address.strip(), representative=representative.strip())
    repo.save_company(company)
    return {"ok": True, "company": company_to_dict(company)}


@router.get("/users")
def list_users(_: User = Depends(require_admin), repo: PayrollRepository = Depends(get_repo)):
    return [
        {"username": u.username, "role": u.role, "employee_id": u.employee_id, "active": u.active}
        for u in repo.users()
    ]


@router.post("/users")
def save_user(username: str = Form(...), password: str = Form(""), role: str = Form("employee"),
              employee_id: str = Form(""), active: int = Form(1),
              admin: User = Depends(require_admin), repo: PayrollRepository = Depends(get_repo)):
    """ログインアカウントを作成・更新する。更新時にパスワードを空にすると変更しない。"""
    username = normalize_input(username)
    employee_id = normalize_input(employee_id)
    if not username:
        raise HTTPException(status_code=400, detail="username is required")
    if role not in ("admin", "employee"):
        raise HTTPException(status_code=400, detail="invalid role")
    if role == "employee":
        if not employee_id or repo.employee(employee_id) is None:
            raise HTTPException(status_code=400, detail="従業員アカウントには登録済みの社員番号が必要です。")
    existing = repo.user(username)
    if existing is None and len(password) < MIN_PASSWORD_LENGTH:
        raise HTTPException(status_code=400, detail=f"パスワードは{MIN_PASSWORD_LENGTH}文字以上にしてください。")
    if existing is not None and password and len(password) < MIN_PASSWORD_LENGTH:
        raise HTTPException(status_code=400, detail=f"パスワードは{MIN_PASSWORD_LENGTH}文字以上にしてください。")
    if username == admin.username and (role != "admin" or not active):
        raise HTTPException(status_code=400, detail="自分自身の管理者権限は外せません。")
    password_hash = hash_password(password) if password else existing.password_hash  # type: ignore[union-attr]
    user = User(username, password_hash, role, employee_id or None, bool(active))  # type: ignore[arg-type]
    repo.save_user(user)
    repo.audit("アカウント保存", username, f"{role}:{'有効' if user.active else '無効'}")
    return {"ok": True}


@router.get("/audit")
def audit_log(limit: int = 50, _: User = Depends(require_admin), repo: PayrollRepository = Depends(get_repo)):
    limit = max(1, min(limit, 200))
    return [
        {"created_at": created_at, "action": action, "subject": subject, "detail": detail}
        for created_at, action, subject, detail in repo.recent_audit(limit)
    ]
