"""環境変数から読み込む設定。値は README の「環境変数」を参照。"""
from __future__ import annotations

import os
import secrets
import warnings
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

DATABASE_PATH = Path(os.environ.get("PAYROLL_DB", str(BASE_DIR / "data" / "payroll.sqlite3")))

SESSION_SECRET = os.environ.get("SESSION_SECRET", "")
if not SESSION_SECRET:
    # 開発時は起動ごとにランダムな鍵を作る（再起動するとログインし直しになる）
    SESSION_SECRET = secrets.token_urlsafe(32)
    warnings.warn(
        "SESSION_SECRET が未設定のため一時的な鍵を使用しています。本番環境では必ず設定してください。",
        stacklevel=1,
    )

SESSION_MAX_AGE = int(os.environ.get("SESSION_MAX_AGE", str(60 * 60 * 12)))
COOKIE_SECURE = os.environ.get("COOKIE_SECURE", "0") == "1"
CORS_ORIGINS = [
    origin.strip()
    for origin in os.environ.get("CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000").split(",")
    if origin.strip()
]
