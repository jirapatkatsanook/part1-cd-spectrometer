"""FastAPI server: ส่งค่า default และผลการคำนวณเป็น JSON (ข้อ 5.9) และเสิร์ฟหน้าเว็บ
รัน:  uvicorn backend.app:app --port 8000   แล้วเปิด http://localhost:8000
"""
from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import params, service

ROOT = Path(__file__).resolve().parent.parent
app = FastAPI(title="CD-grating tube spectrometer — Optiland ray trace")


class ComputeRequest(BaseModel):
    values: dict = {}
    lines: list = []
    check_nm: float | None = None


@app.get("/")
def index():
    return FileResponse(ROOT / "docs" / "index.html")


@app.get("/api/defaults")
def defaults():
    return params.defaults_payload()


@app.post("/api/compute")
def compute(req: ComputeRequest):
    return service.compute(req.values, req.lines, req.check_nm)
