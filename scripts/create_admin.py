"""最初の管理者アカウントを作成する。

使い方:
    python -m scripts.create_admin                 # 対話形式
    python -m scripts.create_admin --username admin # パスワードだけ入力
"""
from __future__ import annotations

import argparse
import getpass
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from models.user import User  # noqa: E402
from services.auth_service import hash_password  # noqa: E402
from services.storage import PayrollRepository  # noqa: E402
from webapp.config import DATABASE_PATH  # noqa: E402

MIN_LENGTH = 8


def main() -> int:
    parser = argparse.ArgumentParser(description="管理者アカウントを作成します。")
    parser.add_argument("--username", help="ユーザー名")
    parser.add_argument("--db", type=Path, default=DATABASE_PATH, help=f"DBファイル（既定: {DATABASE_PATH}）")
    args = parser.parse_args()

    username = (args.username or input("ユーザー名: ")).strip()
    if not username:
        print("ユーザー名を入力してください。")
        return 1
    repo = PayrollRepository(args.db)
    if repo.user(username) is not None:
        print(f"ユーザー「{username}」はすでに存在します。")
        return 1
    password = getpass.getpass(f"パスワード（{MIN_LENGTH}文字以上）: ")
    if len(password) < MIN_LENGTH:
        print(f"パスワードは{MIN_LENGTH}文字以上にしてください。")
        return 1
    if password != getpass.getpass("パスワード（確認）: "):
        print("パスワードが一致しません。")
        return 1
    repo.save_user(User(username, hash_password(password), "admin"))
    repo.audit("管理者作成", username, "scripts.create_admin")
    print(f"管理者「{username}」を作成しました。（DB: {args.db}）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
