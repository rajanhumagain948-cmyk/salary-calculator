"""管理ダッシュボード用の集計。"""
from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends

from models.user import User
from services.analytics_service import overview
from services.storage import PayrollRepository
from webapp.deps import get_repo, parse_year_month, require_admin

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/overview")
def analytics_overview(year_month: str | None = None, months: int = 6, _: User = Depends(require_admin),
                       repo: PayrollRepository = Depends(get_repo)):
    year_month = parse_year_month(year_month) if year_month else date.today().strftime("%Y-%m")
    leave_pending = sum(1 for r in repo.leave_requests() if r.status == "申請中")
    data = overview(repo, year_month, max(3, min(months, 12)))
    data["leave_pending"] = leave_pending
    return data
