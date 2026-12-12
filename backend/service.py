"""จุดเข้าเดียวของการคำนวณ ใช้ร่วมกันโดย FastAPI (app.py) และหน้าเว็บที่รันใน Pyodide (pyodide_entry.py)"""
from __future__ import annotations

import math
import traceback

from . import analysis, params, selfcheck


def _clean(o):
    """แปลงเป็นชนิดที่ JSON รับได้: ชนิดของ NumPy → Python, NaN/inf → None"""
    if isinstance(o, dict):
        return {k: _clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_clean(v) for v in o]
    if hasattr(o, "item") and not isinstance(o, (str, bytes)):
        try:
            o = o.item()
        except (TypeError, ValueError):
            return str(o)
    if isinstance(o, float) and not math.isfinite(o):
        return None
    return o


def compute(values: dict, lines: list, check_nm=None) -> dict:
    P, lines, errors, warnings = params.validate(values or {}, lines or [])
    if errors:
        return dict(ok=False, errors=errors, warnings=warnings)
    check_nm = float(check_nm) if check_nm not in (None, "") else params.DEFAULT_CHECK_NM["value"]
    try:
        R = analysis.run(P, lines, check_nm)
    except Exception as e:  # noqa: BLE001 — ส่งข้อความผิดพลาดจริงกลับไป ไม่แต่งผล
        return dict(ok=False, errors=[f"การคำนวณล้มเหลว: {e}"], trace=traceback.format_exc(), warnings=warnings)
    R["selfcheck"] = selfcheck.run(R)
    R["ok"] = True
    R["warnings"] = warnings
    R["params_used"] = P
    return _clean(R)
