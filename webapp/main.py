"""FastAPI アプリケーションの組み立て。各機能のAPIは webapp/routers/ にあります。

起動: uvicorn webapp.main:app --reload
"""
from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from webapp import config
from webapp.routers import analytics, attendance, auth, company, employees, leave, payroll, shifts

app = FastAPI(title="Salary Calculator Web", version="2.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=config.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/", tags=["health"])
def health():
    return {"status": "ok"}


for router in (auth, company, employees, shifts, attendance, payroll, leave, analytics):
    app.include_router(router.router)
