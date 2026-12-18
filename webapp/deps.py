"""ルーター共通の依存関係（DB・ログインユーザー・入力の正規化）。"""
from __future__ import annotations

import unicodedata
from datetime import date
from functools import lru_cache

from fastapi import Depends, HTTPException, Request
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

from models.user import User
from services.storage import PayrollRepository
from webapp import config

COOKIE_NAME = "salary_session"
serializer = URLSafeTimedSerializer(config.SESSION_SECRET, salt="session")


@lru_cache(maxsize=1)
def _repository() -> PayrollRepository:
    return PayrollRepository(config.DATABASE_PATH)


def get_repo() -> PayrollRepository:
    """テストでは app.dependency_overrides で差し替える。"""
    return _repository()


def normalize_input(value: str) -> str:
    """全角英数字・記号を半角へ寄せ、前後の空白を除去する。"""
    return unicodedata.normalize("NFKC", value).strip()


def parse_year_month(value: str) -> str:
    value = normalize_input(value)
    try:
        year, month = value.split("-")
        if len(year) != 4 or len(month) != 2:
            raise ValueError
        date(int(year), int(month), 1)
    except ValueError as error:
        raise HTTPException(status_code=400, detail="year_month must be YYYY-MM") from error
    return value


def session_token(username: str) -> str:
    return serializer.dumps({"username": username})


def current_user_or_none(request: Request, repo: PayrollRepository = Depends(get_repo)) -> User | None:
    token = request.cookies.get(COOKIE_NAME)
    if not token:
        return None
    try:
        data = serializer.loads(token, max_age=config.SESSION_MAX_AGE)
    except (BadSignature, SignatureExpired):
        return None
    user = repo.user(str(data.get("username", "")))
    if user is None or not user.active:
        return None
    return user


def require_user(user: User | None = Depends(current_user_or_none)) -> User:
    if user is None:
        raise HTTPException(status_code=401, detail="not logged in")
    return user


def require_admin(user: User = Depends(require_user)) -> User:
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="admin only")
    return user


def require_employee(user: User = Depends(require_user)) -> User:
    if user.role != "employee":
        raise HTTPException(status_code=403, detail="employee only")
    if not user.employee_id:
        raise HTTPException(status_code=400, detail="employee_id not set")
    return user


def target_employee_id(user: User, employee_id: str | None) -> str:
    """社員は自分のIDに固定、管理者は指定必須。"""
    if user.role == "employee":
        if not user.employee_id:
            raise HTTPException(status_code=400, detail="employee_id not set")
        return user.employee_id
    employee_id = normalize_input(employee_id or "")
    if not employee_id:
        raise HTTPException(status_code=400, detail="employee_id required")
    return employee_id
