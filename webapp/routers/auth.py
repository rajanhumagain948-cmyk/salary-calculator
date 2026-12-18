"""ログイン・ログアウト・ログイン中ユーザー。"""
from __future__ import annotations

from html import escape

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response
from fastapi.templating import Jinja2Templates

from models.user import User
from services.auth_service import verify_password
from services.storage import PayrollRepository
from webapp import config
from webapp.deps import COOKIE_NAME, get_repo, require_user, session_token

router = APIRouter(tags=["auth"])
templates = Jinja2Templates(directory=str(config.BASE_DIR / "webapp" / "templates"))


def set_session_cookie(resp: Response, username: str) -> None:
    resp.set_cookie(
        COOKIE_NAME,
        session_token(username),
        httponly=True,
        samesite="lax",
        secure=config.COOKIE_SECURE,
        max_age=config.SESSION_MAX_AGE,
    )


def authenticate(repo: PayrollRepository, username: str, password: str) -> User | None:
    user = repo.user(username.strip())
    if not user or not user.active or not verify_password(password, user.password_hash):
        return None
    return user


@router.post("/login")
def login(username: str = Form(...), password: str = Form(...), repo: PayrollRepository = Depends(get_repo)):
    user = authenticate(repo, username, password)
    if user is None:
        raise HTTPException(status_code=401, detail="invalid credentials")
    resp = JSONResponse({"ok": True, "role": user.role, "employee_id": user.employee_id})
    set_session_cookie(resp, user.username)
    repo.audit("ログイン", user.username, user.role)
    return resp


@router.post("/logout")
def logout():
    resp = JSONResponse({"ok": True})
    resp.delete_cookie(COOKIE_NAME)
    return resp


@router.get("/me")
def me(user: User = Depends(require_user)):
    return {"username": user.username, "role": user.role, "employee_id": user.employee_id}


@router.get("/login-ui", response_class=HTMLResponse)
def login_ui(request: Request):
    return templates.TemplateResponse(request, "login.html", {"request": request, "error": ""})


@router.post("/login-ui", response_class=HTMLResponse)
def login_ui_post(request: Request, username: str = Form(...), password: str = Form(...),
                  repo: PayrollRepository = Depends(get_repo)):
    user = authenticate(repo, username, password)
    if user is None:
        return templates.TemplateResponse(
            request, "login.html", {"request": request, "error": "ユーザー名またはパスワードが正しくありません。"}
        )
    resp = RedirectResponse(url="/app", status_code=303)
    set_session_cookie(resp, user.username)
    return resp


@router.get("/app", response_class=HTMLResponse)
def app_home(user: User = Depends(require_user)):
    return HTMLResponse(
        f"<h1>ログイン中: {escape(user.username)} ({escape(user.role)})</h1>"
        "<p><a href='/docs'>API Docs</a></p>"
    )
